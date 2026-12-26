"""
Secure User Auth & SquadCart (Live Multi-Friend Shared Group Order Rooms).

Allows 2, 3, or 10+ friends on different phones to:
  1. Sign up / Login securely (PBKDF2-SHA256 salted hash + HMAC-SHA256 token).
  2. Host creates a SquadCart room and shares a 6-character code or invite link
     (e.g. https://ai-food-order.onrender.com/?squad=A7K9P2).
  3. Each friend joins, adds their own real menu dishes, and marks themselves Ready / OK.
  4. All friends' phones stay synced in real time via SSE (/squad/{code}/events)
     plus polling fallback.
  5. Host confirms ('Yes') and places ONE combined order — EVERY friend's phone
     instantly receives the confirmed ORD-XXXXXX receipt, exact per-friend bill
     split, and delivery partner tracking!

Uses Python standard library only (zero extra pip packages).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from order_tracking import assign_delivery_partner
from pricing import calculate_price
from search import _build_result, is_restaurant_open, load_restaurants

DATA_DIR = Path(__file__).parent / "data"
USERS_FILE = DATA_DIR / "users.json"
ROOMS_FILE = DATA_DIR / "squad_rooms.json"

_LOCK = threading.Lock()
_AUTH_SECRET = os.getenv("AUTH_SECRET") or os.getenv("SECRET_KEY") or "ai-order-squad-secret-change-in-env"

# Live SSE subscribers keyed by room_code -> list of asyncio.Queue
_ROOM_SUBSCRIBERS: dict[str, list[asyncio.Queue]] = {}
_MEMBER_COLORS = ["#f59e0b", "#10b981", "#38bdf8", "#a855f7", "#fb7185", "#14b8a6", "#f97316", "#60a5fa"]


# ─────────────────────────── SECURE AUTH ───────────────────────────
def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def _save_json(path: Path, payload) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def _hash_pw(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return digest, salt


def _make_token(user_id: str, name: str, email: str, ttl_hours: int = 168) -> str:
    exp = int(time.time()) + ttl_hours * 3600
    payload = f"{user_id}|{email}|{exp}"
    sig = hmac.new(_AUTH_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}|{sig}"


def verify_token(token: Optional[str]) -> Optional[dict]:
    if not token:
        return None
    parts = token.strip().split("|")
    if len(parts) != 4:
        return None
    uid, email, exp_s, sig = parts
    payload = f"{uid}|{email}|{exp_s}"
    expected = hmac.new(_AUTH_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        if int(exp_s) < int(time.time()):
            return None
    except ValueError:
        return None
    users = _load_json(USERS_FILE, [])
    user = next((u for u in users if u["id"] == uid), None)
    if not user:
        return None
    return {"id": user["id"], "name": user["name"], "email": user["email"], "phone": user.get("phone", "")}


def register_account(name: str, email: str, password: str, phone: str = "") -> dict:
    clean_name = (name or "").strip()[:50]
    clean_email = (email or "").strip().lower()
    if len(clean_name) < 2:
        raise ValueError("Please enter your name (min 2 letters).")
    if not clean_email or len(clean_email) < 4:
        raise ValueError("Please enter a valid email or phone ID.")
    if len(password or "") < 4:
        raise ValueError("Password must be at least 4 characters.")

    with _LOCK:
        users = _load_json(USERS_FILE, [])
        if any(u["email"] == clean_email for u in users):
            raise ValueError("Account already exists — please login instead.")
        uid = f"USR-{uuid.uuid4().hex[:6].upper()}"
        h, salt = _hash_pw(password)
        users.append({
            "id": uid,
            "name": clean_name,
            "email": clean_email,
            "phone": (phone or "").strip()[:20],
            "password_hash": h,
            "salt": salt,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })
        _save_json(USERS_FILE, users)

    return {
        "token": _make_token(uid, clean_name, clean_email),
        "user": {"id": uid, "name": clean_name, "email": clean_email, "phone": (phone or "").strip()[:20]},
    }


def login_account(email: str, password: str) -> dict:
    clean_email = (email or "").strip().lower()
    users = _load_json(USERS_FILE, [])
    user = next((u for u in users if u["email"] == clean_email), None)
    if not user:
        raise ValueError("Account not found. Please register first.")
    cand, _ = _hash_pw(password or "", user["salt"])
    if not hmac.compare_digest(cand, user["password_hash"]):
        raise ValueError("Incorrect password.")
    return {
        "token": _make_token(user["id"], user["name"], user["email"]),
        "user": {"id": user["id"], "name": user["name"], "email": user["email"], "phone": user.get("phone", "")},
    }


# ─────────────────────────── LIVE SSE BROADCAST ───────────────────────────
def subscribe_room(code: str) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=20)
    _ROOM_SUBSCRIBERS.setdefault(code.upper(), []).append(q)
    return q


def unsubscribe_room(code: str, q: asyncio.Queue) -> None:
    key = code.upper()
    if key in _ROOM_SUBSCRIBERS and q in _ROOM_SUBSCRIBERS[key]:
        _ROOM_SUBSCRIBERS[key].remove(q)
        if not _ROOM_SUBSCRIBERS[key]:
            del _ROOM_SUBSCRIBERS[key]


def _broadcast_room(room: dict) -> None:
    key = room["code"].upper()
    queues = list(_ROOM_SUBSCRIBERS.get(key, []))
    for q in queues:
        try:
            if q.full():
                q.get_nowait()
            q.put_nowait(room)
        except Exception:
            pass


# ─────────────────────────── SQUADCART ROOMS ───────────────────────────
def _new_code(existing: dict) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for _ in range(30):
        code = "".join(secrets.choice(alphabet) for _ in range(6))
        if code not in existing:
            return code
    return uuid.uuid4().hex[:6].upper()


def _recompute_totals(room: dict) -> dict:
    member_totals: dict[str, float] = {m["member_id"]: 0.0 for m in room["members"]}
    grand_total = 0.0
    for item in room["items"]:
        sub = float(item["price"]) * int(item["quantity"])
        tax = round(sub * float(item.get("tax_percent", 5)) / 100.0, 2)
        fee = float(item.get("delivery_fee", 0))
        disc = float(item.get("discount", 0))
        line_total = max(0.0, round(sub + fee + tax - disc, 2))
        item["line_total"] = line_total
        mid = item["added_by_id"]
        member_totals[mid] = round(member_totals.get(mid, 0.0) + line_total, 2)
        grand_total = round(grand_total + line_total, 2)

    for m in room["members"]:
        m["subtotal"] = member_totals.get(m["member_id"], 0.0)
        m["item_count"] = sum(int(i["quantity"]) for i in room["items"] if i["added_by_id"] == m["member_id"])

    room["grand_total"] = grand_total
    room["all_ready"] = len(room["members"]) > 0 and all(m["ready"] for m in room["members"])
    room["ready_count"] = sum(1 for m in room["members"] if m["ready"])
    room["item_count"] = sum(int(i["quantity"]) for i in room["items"])
    room.setdefault("messages", [])
    room.setdefault("poll", None)
    # Count unique restaurants for transparent group-ordering insight
    rest_set = {(i["restaurant_name"], i["app"]) for i in room["items"]}
    room["restaurant_count"] = len(rest_set)
    room["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return room


def _find_real_item(restaurant_name: str, app_name: str, item_name: str, check_time: Optional[str] = None) -> dict:
    for rest in load_restaurants():
        if rest["restaurant_name"].strip().lower() == restaurant_name.strip().lower() and rest["app"].strip().lower() == app_name.strip().lower():
            if not is_restaurant_open(rest["open_time"], rest["close_time"], check_time):
                raise ValueError(f"{rest['restaurant_name']} ({rest['app']}) is currently closed.")
            for it in rest["menu"]:
                if it["item_name"].strip().lower() == item_name.strip().lower():
                    return _build_result(rest, it)
    raise ValueError(f"Item '{item_name}' at {restaurant_name} ({app_name}) not found.")


def create_squad_room(host_name: str, host_id: str, room_name: str = "Friends Squad Order", location: str = "Bengaluru") -> dict:
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        code = _new_code(rooms)
        hid = (host_id or f"M-{uuid.uuid4().hex[:6]}").strip()
        room = {
            "code": code,
            "room_name": (room_name or "Friends Squad Order").strip()[:60],
            "host_id": hid,
            "host_name": (host_name or "Host").strip()[:40],
            "location": (location or "Bengaluru").strip()[:120],
            "status": "open",  # open | ordered
            "members": [
                {
                    "member_id": hid,
                    "name": (host_name or "Host").strip()[:40],
                    "color": _MEMBER_COLORS[0],
                    "is_host": True,
                    "ready": False,
                    "subtotal": 0.0,
                    "item_count": 0,
                    "joined_at": datetime.now().strftime("%H:%M"),
                }
            ],
            "items": [],
            "messages": [
                {
                    "id": f"MSG-{uuid.uuid4().hex[:5].upper()}",
                    "sender_id": "system",
                    "sender_name": "SquadCart",
                    "color": "#38bdf8",
                    "text": f"{(host_name or 'Host').strip()[:40]} created this room! Share the link so friends can add food.",
                    "time": datetime.now().strftime("%H:%M"),
                }
            ],
            "poll": None,
            "order_receipt": None,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        _recompute_totals(room)
        rooms[code] = room
        _save_json(ROOMS_FILE, rooms)
    return room


def get_squad_room(code: str) -> dict:
    clean = (code or "").strip().upper()
    rooms = _load_json(ROOMS_FILE, {})
    if clean not in rooms:
        raise ValueError(f"SquadCart room '{clean}' not found.")
    return _recompute_totals(rooms[clean])


def join_squad_room(code: str, member_name: str, member_id: str) -> dict:
    clean = (code or "").strip().upper()
    mid = (member_id or f"M-{uuid.uuid4().hex[:6]}").strip()
    mname = (member_name or "Friend").strip()[:40]
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        existing = next((m for m in room["members"] if m["member_id"] == mid), None)
        if existing:
            existing["name"] = mname
        else:
            room["members"].append({
                "member_id": mid,
                "name": mname,
                "color": _MEMBER_COLORS[len(room["members"]) % len(_MEMBER_COLORS)],
                "is_host": False,
                "ready": False,
                "subtotal": 0.0,
                "item_count": 0,
                "joined_at": datetime.now().strftime("%H:%M"),
            })
            room.setdefault("messages", []).append({
                "id": f"MSG-{uuid.uuid4().hex[:5].upper()}",
                "sender_id": "system",
                "sender_name": "SquadCart",
                "color": "#10b981",
                "text": f"{mname} joined the squad!",
                "time": datetime.now().strftime("%H:%M"),
            })
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def add_squad_item(
    code: str,
    member_id: str,
    member_name: str,
    restaurant_name: str,
    app_name: str,
    item_name: str,
    quantity: int = 1,
    note: str = "",
    check_time: Optional[str] = None,
) -> dict:
    clean = (code or "").strip().upper()
    raw = _find_real_item(restaurant_name, app_name, item_name, check_time=check_time)
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        if room["status"] != "open":
            raise ValueError("This SquadCart order is already placed.")

        # Auto-join member if missing
        member = next((m for m in room["members"] if m["member_id"] == member_id), None)
        if not member:
            member = {
                "member_id": member_id,
                "name": (member_name or "Friend").strip()[:40],
                "color": _MEMBER_COLORS[len(room["members"]) % len(_MEMBER_COLORS)],
                "is_host": False,
                "ready": False,
                "subtotal": 0.0,
                "item_count": 0,
                "joined_at": datetime.now().strftime("%H:%M"),
            }
            room["members"].append(member)

        # Merge if same member added same dish from same restaurant
        same = next(
            (
                i for i in room["items"]
                if i["added_by_id"] == member_id
                and i["restaurant_name"].lower() == raw["restaurant_name"].lower()
                and i["app"].lower() == raw["app"].lower()
                and i["item_name"].lower() == raw["item_name"].lower()
            ),
            None,
        )
        if same:
            same["quantity"] = min(20, int(same["quantity"]) + max(1, int(quantity)))
            if note:
                same["note"] = note.strip()[:80]
        else:
            room["items"].append({
                "entry_id": f"IT-{uuid.uuid4().hex[:6].upper()}",
                "added_by_id": member_id,
                "added_by_name": member["name"],
                "added_by_color": member["color"],
                "restaurant_name": raw["restaurant_name"],
                "app": raw["app"],
                "item_name": raw["item_name"],
                "veg": bool(raw.get("veg", True)),
                "category": raw.get("category", "General"),
                "price": float(raw["price"]),
                "delivery_fee": float(raw["delivery_fee"]),
                "tax_percent": float(raw["tax_percent"]),
                "discount": float(raw["discount"]),
                "delivery_time_mins": int(raw.get("delivery_time_mins", 25)),
                "quantity": max(1, min(20, int(quantity))),
                "note": (note or "").strip()[:80],
            })
        member["ready"] = False
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def remove_squad_item(code: str, entry_id: str, member_id: str) -> dict:
    clean = (code or "").strip().upper()
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        if room["status"] != "open":
            raise ValueError("Cannot edit items after order is placed.")
        target = next((i for i in room["items"] if i["entry_id"] == entry_id), None)
        if not target:
            raise ValueError("Item not found.")
        if target["added_by_id"] != member_id and room["host_id"] != member_id:
            raise ValueError("Only the friend who added this item or the host can remove it.")
        room["items"] = [i for i in room["items"] if i["entry_id"] != entry_id]
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def toggle_squad_ready(code: str, member_id: str, ready: bool) -> dict:
    clean = (code or "").strip().upper()
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        member = next((m for m in room["members"] if m["member_id"] == member_id), None)
        if not member:
            raise ValueError("Join the room first.")
        member["ready"] = bool(ready)
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def place_squad_order(code: str, host_id: str, location: str, confirmation: str, check_time: Optional[str] = None) -> dict:
    if (confirmation or "").strip().lower() != "yes":
        raise ValueError("Explicit 'Yes' confirmation is required before placing the Squad order.")
    clean = (code or "").strip().upper()
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        if room["status"] == "ordered":
            raise ValueError("Squad order is already placed.")
        if room["host_id"] != host_id:
            raise ValueError("Only the room host can confirm and place the final Squad order.")
        if not room["items"]:
            raise ValueError("Add at least one dish before placing the Squad order.")

        # Re-verify every single item against real Swiggy/Zomato JSON prices
        verified_items = []
        grand_total = 0.0
        for entry in room["items"]:
            raw = _find_real_item(entry["restaurant_name"], entry["app"], entry["item_name"], check_time=check_time)
            priced = calculate_price(raw, quantity=int(entry["quantity"]))
            priced["added_by_id"] = entry["added_by_id"]
            priced["added_by_name"] = entry["added_by_name"]
            priced["note"] = entry.get("note", "")
            verified_items.append(priced)
            grand_total = round(grand_total + priced["total"], 2)

        order_id = f"ORD-{uuid.uuid4().hex[:6].upper()}"
        per_friend = {}
        for m in room["members"]:
            m_sum = round(sum(it["total"] for it in verified_items if it["added_by_id"] == m["member_id"]), 2)
            per_friend[m["name"]] = m_sum

        receipt = {
            "order_id": order_id,
            "squad_code": clean,
            "room_name": room["room_name"],
            "status": "CONFIRMED",
            "is_dummy_order": True,
            "payment_status": "NO REAL PAYMENT",
            "placed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "location": (location or room["location"] or "Bengaluru").strip(),
            "placed_by": room["host_name"],
            "members": [m["name"] for m in room["members"]],
            "per_friend_split": per_friend,
            "items": verified_items,
            "item": verified_items[0],
            "grand_total": grand_total,
            "delivery_partner": assign_delivery_partner(order_id),
        }
        room["status"] = "ordered"
        room["location"] = receipt["location"]
        room["order_receipt"] = receipt
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)

    _broadcast_room(room)
    return room


def update_squad_item_qty(code: str, entry_id: str, member_id: str, delta: int) -> dict:
    clean = (code or "").strip().upper()
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        if room["status"] != "open":
            raise ValueError("Cannot edit items after order is placed.")
        target = next((i for i in room["items"] if i["entry_id"] == entry_id), None)
        if not target:
            raise ValueError("Item not found.")
        if target["added_by_id"] != member_id and room["host_id"] != member_id:
            raise ValueError("Only the friend who added this item or the host can edit quantity.")
        new_q = int(target["quantity"]) + int(delta)
        if new_q <= 0:
            room["items"] = [i for i in room["items"] if i["entry_id"] != entry_id]
        else:
            target["quantity"] = min(20, new_q)
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def update_squad_location(code: str, host_id: str, location: str) -> dict:
    clean = (code or "").strip().upper()
    loc = (location or "").strip()[:120]
    if not loc:
        raise ValueError("Location cannot be empty.")
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        if room["host_id"] != host_id:
            raise ValueError("Only the host can update delivery location.")
        room["location"] = loc
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def add_squad_chat_message(code: str, member_id: str, member_name: str, text: str) -> dict:
    clean = (code or "").strip().upper()
    msg_text = (text or "").strip()[:240]
    if not msg_text:
        raise ValueError("Message cannot be empty.")
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        member = next((m for m in room["members"] if m["member_id"] == member_id), None)
        color = member["color"] if member else "#94a3b8"
        sender = member["name"] if member else (member_name or "Friend").strip()[:40]
        msgs = room.setdefault("messages", [])
        msgs.append({
            "id": f"MSG-{uuid.uuid4().hex[:5].upper()}",
            "sender_id": member_id,
            "sender_name": sender,
            "color": color,
            "text": msg_text,
            "time": datetime.now().strftime("%H:%M"),
        })
        if len(msgs) > 50:
            room["messages"] = msgs[-50:]
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def create_squad_poll(code: str, creator_name: str, question: str, options: list[str]) -> dict:
    clean = (code or "").strip().upper()
    clean_opts = [o.strip()[:40] for o in (options or []) if o.strip()][:5]
    if len(clean_opts) < 2:
        raise ValueError("Provide at least 2 options for the poll.")
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        room["poll"] = {
            "question": (question or "Where should we order from?").strip()[:80],
            "created_by": (creator_name or "Friend").strip()[:40],
            "options": [{"label": lbl, "votes": []} for lbl in clean_opts],
        }
        room.setdefault("messages", []).append({
            "id": f"MSG-{uuid.uuid4().hex[:5].upper()}",
            "sender_id": "system",
            "sender_name": "SquadCart",
            "color": "#f59e0b",
            "text": f"🗳️ {creator_name} started a poll: {room['poll']['question']}",
            "time": datetime.now().strftime("%H:%M"),
        })
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def vote_squad_poll(code: str, member_id: str, option_index: int) -> dict:
    clean = (code or "").strip().upper()
    with _LOCK:
        rooms = _load_json(ROOMS_FILE, {})
        if clean not in rooms:
            raise ValueError(f"SquadCart room '{clean}' not found.")
        room = rooms[clean]
        poll = room.get("poll")
        if not poll:
            raise ValueError("No active poll in this room.")
        opts = poll.get("options", [])
        if option_index < 0 or option_index >= len(opts):
            raise ValueError("Invalid poll option.")
        for opt in opts:
            if member_id in opt["votes"]:
                opt["votes"].remove(member_id)
        opts[option_index]["votes"].append(member_id)
        _recompute_totals(room)
        rooms[clean] = room
        _save_json(ROOMS_FILE, rooms)
    _broadcast_room(room)
    return room


def list_user_squad_rooms(member_id: str) -> list[dict]:
    rooms = _load_json(ROOMS_FILE, {})
    out = []
    for r in rooms.values():
        if any(m["member_id"] == member_id for m in r.get("members", [])):
            _recompute_totals(r)
            out.append({
                "code": r["code"],
                "room_name": r["room_name"],
                "status": r["status"],
                "member_count": len(r["members"]),
                "item_count": r["item_count"],
                "grand_total": r["grand_total"],
                "updated_at": r["updated_at"],
            })
    out.sort(key=lambda x: x["updated_at"], reverse=True)
    return out[:15]
