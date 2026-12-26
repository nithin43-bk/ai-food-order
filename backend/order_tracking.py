"""
Order Tracking, Demo Delivery Partner Info, Restaurant Info & Ratings Engine.

All delivery partner profiles are clearly labeled as demo data for this
educational project. Restaurant info (ratings, hours, fees, menus) comes 100%
from the dummy Swiggy & Zomato JSON files, plus user-submitted demo ratings
persisted in backend/data/ratings.json.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Optional

from search import is_restaurant_open, load_restaurants

# Bengaluru area coordinates for realistic simulated map tracking
AREA_COORDS: dict[str, tuple[float, float]] = {
    "koramangala": (12.9352, 77.6245),
    "btm layout": (12.9166, 77.6101),
    "indiranagar": (12.9784, 77.6408),
    "jayanagar": (12.9308, 77.5838),
    "hsr layout": (12.9121, 77.6446),
    "malleshwaram": (13.0031, 77.5643),
    "whitefield": (12.9698, 77.7500),
    "marathahalli": (12.9591, 77.6974),
    "electronic city": (12.8452, 77.6602),
    "jp nagar": (12.9063, 77.5857),
    "rajajinagar": (12.9982, 77.5530),
    "yelahanka": (13.1007, 77.5963),
    "hebbal": (13.0358, 77.5970),
    "bengaluru": (12.9716, 77.5946),
}


def _coord_for(area: str, offset: tuple[float, float] = (0.0, 0.0)) -> tuple[float, float]:
    key = (area or "bengaluru").strip().lower()
    for name, coord in AREA_COORDS.items():
        if name in key or key in name:
            return (round(coord[0] + offset[0], 5), round(coord[1] + offset[1], 5))
    base = AREA_COORDS["bengaluru"]
    return (round(base[0] + offset[0], 5), round(base[1] + offset[1], 5))


def _haversine_km(c1: tuple[float, float], c2: tuple[float, float]) -> float:
    lat1, lon1 = math.radians(c1[0]), math.radians(c1[1])
    lat2, lon2 = math.radians(c2[0]), math.radians(c2[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return round(6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _compute_route_map(rest_area: str, cust_area: str, progress_pct: int, elapsed: int) -> dict:
    r_coord = _coord_for(rest_area or "Koramangala")
    c_coord = _coord_for(cust_area or "BTM Layout")
    # Ensure distinct visible route even if hotel & customer are in same named area
    if abs(r_coord[0] - c_coord[0]) < 0.005 and abs(r_coord[1] - c_coord[1]) < 0.005:
        c_coord = (round(r_coord[0] + 0.016, 5), round(r_coord[1] + 0.012, 5))

    # Build a gently curved realistic street-like 5-point path
    mid_lat = (r_coord[0] + c_coord[0]) / 2 + 0.0045
    mid_lng = (r_coord[1] + c_coord[1]) / 2 - 0.0035
    waypoints = [
        [r_coord[0], r_coord[1]],
        [round((r_coord[0] + mid_lat) / 2, 5), round((r_coord[1] + mid_lng) / 2, 5)],
        [round(mid_lat, 5), round(mid_lng, 5)],
        [round((mid_lat + c_coord[0]) / 2, 5), round((mid_lng + c_coord[1]) / 2, 5)],
        [c_coord[0], c_coord[1]],
    ]

    # Interpolate smooth live rider progress (0 -> 1)
    if progress_pct <= 20:
        t = 0.0
        speed = 0
    elif progress_pct <= 50:
        t = 0.08
        speed = 0
    elif progress_pct < 100:
        t = min(0.95, 0.15 + ((elapsed - 25) / 20.0) * 0.80) if elapsed >= 25 else 0.55
        speed = 28
    else:
        t = 1.0
        speed = 0

    seg_float = t * (len(waypoints) - 1)
    seg_i = min(len(waypoints) - 2, int(seg_float))
    seg_f = seg_float - seg_i
    p0, p1 = waypoints[seg_i], waypoints[seg_i + 1]
    rider_lat = round(p0[0] + (p1[0] - p0[0]) * seg_f, 5)
    rider_lng = round(p0[1] + (p1[1] - p0[1]) * seg_f, 5)

    total_km = max(1.2, _haversine_km(r_coord, c_coord))
    rem_km = round(max(0.0, total_km * (1.0 - t)), 2)

    return {
        "restaurant_coord": {"lat": r_coord[0], "lng": r_coord[1]},
        "customer_coord": {"lat": c_coord[0], "lng": c_coord[1]},
        "rider_coord": {"lat": rider_lat, "lng": rider_lng},
        "waypoints": waypoints,
        "total_distance_km": total_km,
        "remaining_distance_km": rem_km,
        "rider_speed_kmh": speed,
        "progress_ratio": round(t, 3),
    }

DATA_DIR = Path(__file__).parent / "data"
RATINGS_FILE = DATA_DIR / "ratings.json"

# Realistic Bengaluru demo delivery partner pool (explicitly tagged demo)
DEMO_PARTNERS = [
    {"id": "DP-101", "name": "Karthik R.", "rating": 4.9, "trips": 1420, "vehicle": "KA-01-EQ-4412 (EV Scooter)", "phone": "+91 98XXX-XX214", "languages": "Kannada, English, Hindi", "avatar": "🛵"},
    {"id": "DP-102", "name": "Suresh Gowda", "rating": 4.8, "trips": 985, "vehicle": "KA-05-JM-7821 (Bike)", "phone": "+91 97XXX-XX509", "languages": "Kannada, Telugu, English", "avatar": "🏍️"},
    {"id": "DP-103", "name": "Praveen Kumar", "rating": 4.7, "trips": 640, "vehicle": "KA-03-KT-2093 (EV Scooter)", "phone": "+91 99XXX-XX831", "languages": "Kannada, Tamil, English", "avatar": "🛵"},
    {"id": "DP-104", "name": "Manjunath B.", "rating": 4.9, "trips": 2110, "vehicle": "KA-04-HN-5534 (Bike)", "phone": "+91 96XXX-XX147", "languages": "Kannada, Hindi, English", "avatar": "🏍️"},
    {"id": "DP-105", "name": "Ramesh N.", "rating": 4.8, "trips": 1180, "vehicle": "KA-51-AB-9120 (Scooter)", "phone": "+91 94XXX-XX662", "languages": "Kannada, English", "avatar": "🛵"},
    {"id": "DP-106", "name": "Arjun S.", "rating": 4.7, "trips": 790, "vehicle": "KA-02-MV-3381 (EV Scooter)", "phone": "+91 90XXX-XX418", "languages": "English, Hindi, Kannada", "avatar": "🛵"},
]


def _load_ratings() -> list[dict]:
    if not RATINGS_FILE.exists():
        return []
    try:
        with open(RATINGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _save_ratings(records: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(RATINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def assign_delivery_partner(order_id: str) -> dict:
    """Deterministically assign a demo delivery partner to an order ID."""
    digest = int(hashlib.md5((order_id or "DUMMY").encode("utf-8")).hexdigest()[:8], 16)
    base = dict(DEMO_PARTNERS[digest % len(DEMO_PARTNERS)])
    base["is_demo_partner"] = True
    base["note"] = "Demo delivery partner profile (no real rider dispatched)."
    return base


def get_ratings_summary(restaurant_name: Optional[str] = None) -> dict:
    """Return average restaurant & delivery ratings plus recent reviews."""
    all_rows = _load_ratings()
    if restaurant_name:
        key = restaurant_name.strip().lower()
        rows = [r for r in all_rows if r.get("restaurant_name", "").strip().lower() == key]
    else:
        rows = all_rows

    if not rows:
        return {
            "count": 0,
            "avg_food_rating": None,
            "avg_delivery_rating": None,
            "reviews": [],
        }
    avg_food = round(sum(float(r.get("food_rating", 0)) for r in rows) / len(rows), 2)
    avg_del = round(sum(float(r.get("delivery_rating", 0)) for r in rows) / len(rows), 2)
    return {
        "count": len(rows),
        "avg_food_rating": avg_food,
        "avg_delivery_rating": avg_del,
        "reviews": list(reversed(rows[-20:])),
    }


def submit_rating(
    order_id: str,
    restaurant_name: str,
    app_name: str,
    food_rating: int,
    delivery_rating: int,
    delivery_partner_name: str = "",
    comment: str = "",
    user_name: str = "Customer",
) -> dict:
    """Save a 1-5 star food/restaurant + delivery partner rating."""
    food_r = max(1, min(5, int(food_rating)))
    del_r = max(1, min(5, int(delivery_rating)))
    record = {
        "order_id": (order_id or "DIRECT").strip(),
        "restaurant_name": restaurant_name.strip(),
        "app": (app_name or "Swiggy").strip(),
        "food_rating": food_r,
        "delivery_rating": del_r,
        "delivery_partner_name": delivery_partner_name.strip() or assign_delivery_partner(order_id)["name"],
        "comment": (comment or "").strip()[:300],
        "user_name": (user_name or "Customer").strip()[:40],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    rows = _load_ratings()
    rows.append(record)
    _save_ratings(rows)
    return {
        "saved": True,
        "rating": record,
        "restaurant_summary": get_ratings_summary(restaurant_name),
    }


def get_restaurant_info(
    restaurant_name: str,
    app_name: Optional[str] = None,
    check_time: Optional[str] = None,
) -> Optional[dict]:
    """Fetch complete real dummy JSON restaurant profile + live user ratings."""
    target = (restaurant_name or "").strip().lower()
    app_target = (app_name or "").strip().lower()
    matched = None
    for rest in load_restaurants():
        if rest["restaurant_name"].strip().lower() == target:
            if not app_target or rest["app"].strip().lower() == app_target:
                matched = rest
                break
    if not matched:
        for rest in load_restaurants():
            if target in rest["restaurant_name"].strip().lower():
                matched = rest
                break
    if not matched:
        return None

    menu = matched.get("menu", [])
    veg_count = sum(1 for it in menu if it.get("veg"))
    nonveg_count = len(menu) - veg_count
    is_open = is_restaurant_open(matched["open_time"], matched["close_time"], check_time)
    prices = [float(it.get("price", 0)) for it in menu if it.get("price")]
    user_ratings = get_ratings_summary(matched["restaurant_name"])

    # Combine JSON baseline rating with real submitted user reviews honestly
    base_rating = float(matched.get("rating", 4.0))
    base_count = int(matched.get("num_ratings", 0))
    combined_count = base_count + user_ratings["count"]
    combined_rating = base_rating
    if user_ratings["count"] > 0 and user_ratings["avg_food_rating"] is not None:
        combined_rating = round(
            (base_rating * base_count + user_ratings["avg_food_rating"] * user_ratings["count"]) / max(1, combined_count),
            2,
        )

    return {
        "restaurant_name": matched["restaurant_name"],
        "app": matched["app"],
        "location": matched["location"],
        "rating": base_rating,
        "num_ratings": base_count,
        "combined_rating": combined_rating,
        "combined_num_ratings": combined_count,
        "delivery_time_mins": matched["delivery_time_mins"],
        "delivery_fee": matched["delivery_fee"],
        "tax_percent": matched["tax_percent"],
        "opening_hours": matched["opening_hours"],
        "open_time": matched["open_time"],
        "close_time": matched["close_time"],
        "is_open": is_open,
        "menu_count": len(menu),
        "veg_items": veg_count,
        "nonveg_items": nonveg_count,
        "price_range": {"min": min(prices) if prices else 0, "max": max(prices) if prices else 0},
        "top_dishes": [
            {"item_name": it["item_name"], "price": it["price"], "discount": it.get("discount", 0), "veg": bool(it.get("veg"))}
            for it in menu[:6]
        ],
        "hygiene_badge": "FSSAI Demo Certified",
        "user_ratings": user_ratings,
    }


def list_all_restaurants_summary(check_time: Optional[str] = None) -> list[dict]:
    out = []
    for rest in load_restaurants():
        ur = get_ratings_summary(rest["restaurant_name"])
        out.append({
            "restaurant_name": rest["restaurant_name"],
            "app": rest["app"],
            "location": rest["location"],
            "rating": rest["rating"],
            "num_ratings": rest["num_ratings"],
            "opening_hours": rest["opening_hours"],
            "delivery_time_mins": rest["delivery_time_mins"],
            "delivery_fee": rest["delivery_fee"],
            "is_open": is_restaurant_open(rest["open_time"], rest["close_time"], check_time),
            "menu_count": len(rest.get("menu", [])),
            "user_review_count": ur["count"],
        })
    return out


def build_tracking_status(
    order_id: str,
    restaurant_name: str,
    app_name: str,
    location: str,
    placed_at: Optional[str] = None,
    elapsed_secs: Optional[int] = None,
    base_eta_mins: int = 25,
    check_time: Optional[str] = None,
) -> dict:
    """Build real-time demo tracking timeline, delivery partner & restaurant profile."""
    if elapsed_secs is None:
        elapsed = 0
        if placed_at:
            try:
                dt = datetime.strptime(placed_at, "%Y-%m-%d %H:%M:%S")
                elapsed = max(0, int((datetime.now() - dt).total_seconds()))
            except Exception:
                elapsed = 0
    else:
        elapsed = max(0, int(elapsed_secs))

    if elapsed < 10:
        stage_idx, stage_label, progress_pct = 0, "Order Confirmed", 20
        status_msg = "Restaurant has received your order."
        eta_left = base_eta_mins
    elif elapsed < 25:
        stage_idx, stage_label, progress_pct = 1, "Preparing Food", 50
        status_msg = "Chefs are freshly preparing your dish in the kitchen."
        eta_left = max(12, base_eta_mins - 7)
    elif elapsed < 45:
        stage_idx, stage_label, progress_pct = 2, "Out for Delivery", 82
        status_msg = "Delivery partner picked up your order and is on the way!"
        eta_left = max(4, base_eta_mins - 16)
    else:
        stage_idx, stage_label, progress_pct = 3, "Delivered", 100
        status_msg = "Order delivered (demo)! Enjoy your meal & please rate your experience."
        eta_left = 0

    partner = assign_delivery_partner(order_id)
    rest_info = get_restaurant_info(restaurant_name, app_name=app_name, check_time=check_time)
    rest_area = (rest_info or {}).get("location") or "Koramangala"
    map_data = _compute_route_map(rest_area, location or "BTM Layout", progress_pct, elapsed)

    return {
        "order_id": order_id,
        "location": location or "Bengaluru",
        "elapsed_secs": elapsed,
        "stage_index": stage_idx,
        "stage_label": stage_label,
        "status_message": status_msg,
        "progress_pct": progress_pct,
        "eta_mins": eta_left,
        "is_delivered": stage_idx == 3,
        "stages": [
            {"key": "confirmed", "label": "Confirmed", "done": stage_idx >= 0},
            {"key": "preparing", "label": "Preparing", "done": stage_idx >= 1},
            {"key": "on_the_way", "label": "On The Way", "done": stage_idx >= 2},
            {"key": "delivered", "label": "Delivered", "done": stage_idx >= 3},
        ],
        "delivery_partner": partner,
        "restaurant": rest_info,
        "map_data": map_data,
        "note": "Demo live tracker & simulated GPS route (advances over 45s for easy testing).",
    }
