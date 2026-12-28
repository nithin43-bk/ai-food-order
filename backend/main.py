"""
Step 4: FastAPI backend connecting Gemini understanding (Step 3),
exact price calculation + 4 options (Step 2), and dummy JSON search (Step 1).

Run from project root:
    py -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
Open interactive docs:
    http://127.0.0.1:8000/docs
"""

import asyncio
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Ensure sibling modules (search.py, pricing.py, ai_parser.py) import cleanly
# whether uvicorn is launched from the project root or inside backend/.
BACKEND_DIR = Path(__file__).parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai_brain import answer_any_question  # noqa: E402
from ai_parser import handle_food_query  # noqa: E402
from food_photos import resolve_real_food_photo  # noqa: E402
from digital_twin import build_food_digital_twin, simulate_meal_twin  # noqa: E402
from order_tracking import (  # noqa: E402
    assign_delivery_partner,
    build_tracking_status,
    get_ratings_summary,
    get_restaurant_info,
    list_all_restaurants_summary,
    submit_rating,
)
from image_search import _attach_visual_and_desc, analyze_food_images, build_dish_image_svg  # noqa: E402
from local_ai import add_training_example, get_ai_status  # noqa: E402
from mealtwin import compute_taste_dna, get_meal_impact, get_timing_advisor  # noqa: E402
from nita_agent import NITA  # noqa: E402
from pricing import calculate_price, compare_food_options  # noqa: E402
from recipes import get_dish_preparation  # noqa: E402
from smart_features import build_smart_combo, estimate_nutrition, get_surprise_pick  # noqa: E402
from squad_rooms import (  # noqa: E402
    add_squad_chat_message,
    add_squad_item,
    create_squad_poll,
    create_squad_room,
    get_squad_room,
    join_squad_room,
    list_user_squad_rooms,
    login_account,
    place_squad_order,
    register_account,
    remove_squad_item,
    subscribe_room,
    toggle_squad_ready,
    unsubscribe_room,
    update_squad_item_qty,
    update_squad_location,
    verify_token,
    vote_squad_poll,
)
from voice_engine import (  # noqa: E402
    LANG_TO_BCP47,
    PAYMENT_METHODS,
    normalize_payment_method,
    process_voice_command,
)
from search import (  # noqa: E402
    _build_result,
    get_all_menu_item_names,
    is_restaurant_open,
    learn_alias,
    load_learned_aliases,
    load_restaurants,
)

STATIC_DIR = BACKEND_DIR / "static"
STATIC_INDEX = STATIC_DIR / "index.html"

app = FastAPI(
    title="AI Food Ordering API (Dummy College Project)",
    description="Compares dummy Swiggy & Zomato menus using Gemini API + FastAPI. No real orders or payments.",
    version="1.0.0",
)

import logging as _logging
from fastapi.responses import JSONResponse as _JSONResponse

_app_logger = _logging.getLogger("ai_order.api")


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request, exc):
    _app_logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return _JSONResponse(
        status_code=500,
        content={
            "detail": "Something went wrong on the server. Please try again in a moment.",
            "error_type": type(exc).__name__,
        },
    )

# Allow Flutter app (web / emulator / mobile on local Wi-Fi) to call this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve app icons, manifest.json, and service worker for phone home-screen install
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Stores dummy orders in memory for this server session
DUMMY_ORDERS: list[dict] = []


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User message in any language")
    check_time: Optional[str] = Field(default=None, description="Optional HH:MM test time (e.g. '23:55')")
    user_location: Optional[str] = Field(default=None, description="Optional user area (e.g. 'BTM Layout')")
    last_ordered_dish: Optional[str] = Field(default=None, description="Optional last ordered dish for recipe follow-ups")


class DirectSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Dish name in English")
    quantity: int = Field(default=1, ge=1)
    budget: Optional[float] = Field(default=None, gt=0)
    veg_only: bool = False
    check_time: Optional[str] = Field(default=None, description="Optional HH:MM test time (e.g. '23:55')")
    user_location: Optional[str] = Field(default=None, description="Optional user area (e.g. 'BTM Layout')")


class OrderRequest(BaseModel):
    restaurant_name: str = Field(..., min_length=1)
    app: str = Field(..., description="Swiggy or Zomato")
    item_name: str = Field(..., min_length=1)
    quantity: int = Field(default=1, ge=1)
    location: str = Field(..., min_length=1, description="Delivery location or address")
    confirmation: str = Field(..., description="Must be 'Yes' to place the dummy order")
    payment_method: Optional[str] = Field(default="UPI", description="Payment method: UPI, Cash on Delivery, Card, Wallet / Net Banking")
    check_time: Optional[str] = Field(default=None, description="Optional HH:MM test time")


def _find_exact_open_item(restaurant_name: str, app_name: str, item_name: str, check_time: Optional[str]) -> dict:
    """
    Re-lookup the item directly from the dummy JSON files.
    This guarantees we never trust prices or discounts sent by the client.
    """
    for restaurant in load_restaurants():
        if (
            restaurant["restaurant_name"].strip().lower() == restaurant_name.strip().lower()
            and restaurant["app"].strip().lower() == app_name.strip().lower()
        ):
            if not is_restaurant_open(restaurant["open_time"], restaurant["close_time"], check_time):
                raise HTTPException(
                    status_code=400,
                    detail=f"{restaurant['restaurant_name']} ({restaurant['app']}) is currently closed.",
                )
            for item in restaurant["menu"]:
                if item["item_name"].strip().lower() == item_name.strip().lower():
                    return _build_result(restaurant, item)
            raise HTTPException(
                status_code=404,
                detail=f"Item '{item_name}' not found at {restaurant['restaurant_name']}.",
            )
    raise HTTPException(
        status_code=404,
        detail=f"Restaurant '{restaurant_name}' on {app_name} was not found.",
    )


class LearnRequest(BaseModel):
    alias: str = Field(..., min_length=2, description="New food name/spelling/Kanglish word to remember")
    target_dish: str = Field(..., min_length=2, description="Existing dish name from dummy Swiggy/Zomato JSON")


class TasteDnaRequest(BaseModel):
    items: list[dict] = Field(default_factory=list, description="User's ordered/cart/favorite items")


class TrainAiRequest(BaseModel):
    text: str = Field(..., min_length=2, description="Sample user message in any language")
    intent: str = Field(..., description="One of: search, recipe, combo, surprise, nutrition, casual_chat, off_topic")


class RecipeRequest(BaseModel):
    dish: str = Field(..., min_length=2, description="Ordered dish name to explain step-by-step preparation")
    language: str = Field(default="english", description="Preferred reply language")


class CartItemRequest(BaseModel):
    restaurant_name: str = Field(..., min_length=1)
    app: str = Field(..., description="Swiggy or Zomato")
    item_name: str = Field(..., min_length=1)
    quantity: int = Field(default=1, ge=1)


class CartOrderRequest(BaseModel):
    items: list[CartItemRequest] = Field(..., min_length=1)
    location: str = Field(..., min_length=1)
    confirmation: str = Field(..., description="Must be 'Yes' to place dummy order")
    payment_method: Optional[str] = Field(default="UPI", description="Payment method: UPI, Cash on Delivery, Card, Wallet / Net Banking")
    check_time: Optional[str] = Field(default=None)


@app.get("/")
def serve_mobile_ui() -> FileResponse:
    """Serve the mobile-friendly phone preview UI."""
    return FileResponse(STATIC_INDEX)


@app.get("/health")
def health_check() -> dict:
    """Simple check to confirm the backend server is running."""
    return {
        "status": "ok",
        "dummy_mode": True,
        "payment_methods": PAYMENT_METHODS,
        "message": "AI Food Ordering backend is running (Swiggy & Zomato dummy data only).",
    }


@app.get("/reverse-geocode")
def reverse_geocode_endpoint(lat: float, lon: float) -> dict:
    """
    Convert exact phone GPS coordinates (lat, lon) into a readable street/area/city address.
    Uses multiple free providers so cloud hosting (Render) never falls back to raw numbers.
    """
    def _unique_join(values: list[str]) -> str:
        seen = []
        for v in values:
            clean = (v or "").strip()
            if clean and clean.lower() not in [s.lower() for s in seen]:
                seen.append(clean)
        return ", ".join(seen[:5])

    # 1. Photon (OpenStreetMap-based, cloud-friendly)
    try:
        resp = requests.get(
            "https://photon.komoot.io/reverse",
            params={"lat": lat, "lon": lon, "lang": "en"},
            headers={"User-Agent": "AIFoodOrderApp/1.0"},
            timeout=6,
        )
        if resp.status_code == 200:
            feats = (resp.json().get("features") or [])
            if feats:
                p = feats[0].get("properties") or {}
                label = _unique_join([
                    p.get("name", ""),
                    p.get("street", ""),
                    p.get("district", ""),
                    p.get("city", ""),
                    p.get("state", ""),
                    p.get("postcode", ""),
                ])
                if label:
                    return {"success": True, "location": label, "source": "photon", "lat": lat, "lon": lon}
    except Exception:
        pass

    # 2. BigDataCloud (free, no key, allows cloud IPs reliably)
    try:
        resp = requests.get(
            "https://api.bigdatacloud.net/data/reverse-geocode-client",
            params={"latitude": lat, "longitude": lon, "localityLanguage": "en"},
            timeout=6,
        )
        if resp.status_code == 200:
            data = resp.json()
            label = _unique_join([
                data.get("locality", ""),
                data.get("city", ""),
                data.get("principalSubdivision", ""),
                data.get("postcode", ""),
            ])
            if label:
                return {"success": True, "location": label, "source": "bigdatacloud", "lat": lat, "lon": lon}
    except Exception:
        pass

    # 3. OpenStreetMap Nominatim (great for local PC)
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18, "addressdetails": 1},
            headers={"User-Agent": "AIFoodOrderCollegeProject/1.0"},
            timeout=6,
        )
        if resp.status_code == 200:
            data = resp.json()
            addr = data.get("address") or {}
            label = _unique_join([
                addr.get("road", ""),
                addr.get("neighbourhood", ""),
                addr.get("suburb", ""),
                addr.get("village", ""),
                addr.get("town", ""),
                addr.get("city", ""),
                addr.get("postcode", ""),
            ])
            if label:
                return {"success": True, "location": label, "source": "nominatim", "lat": lat, "lon": lon}
    except Exception:
        pass

    return {"success": False, "location": "", "source": "none", "lat": lat, "lon": lon}


@app.get("/detect-location")
def detect_location_endpoint() -> dict:
    """
    Approximate live location lookup via public IP (works even when the phone
    opens the app over plain http:// where Android Chrome blocks GPS).
    """
    for url in ("https://ipwho.is/", "https://ipapi.co/json/"):
        try:
            resp = requests.get(url, timeout=5)
            if resp.status_code != 200:
                continue
            data = resp.json()
            if url.endswith("ipwho.is/") and data.get("success") is False:
                continue
            city = (data.get("city") or "").strip()
            region = (data.get("region") or data.get("region_name") or "").strip()
            country = (data.get("country") or data.get("country_name") or "").strip()
            parts = [p for p in (city, region) if p]
            if not parts and country:
                parts = [country]
            if parts:
                return {
                    "success": True,
                    "location": ", ".join(parts),
                    "source": "network",
                    "lat": data.get("latitude"),
                    "lon": data.get("longitude"),
                }
        except Exception:
            continue

    raise HTTPException(
        status_code=503,
        detail="Could not auto-detect network location right now. Please tap an area chip or type your location.",
    )


@app.post("/search-direct")
def direct_search_endpoint(payload: DirectSearchRequest) -> dict:
    """Direct dish comparison without Gemini (useful for phone preview before adding API key)."""
    return compare_food_options(
        query=payload.query,
        quantity=payload.quantity,
        budget=payload.budget,
        veg_only=payload.veg_only,
        check_time=payload.check_time,
        user_location=payload.user_location,
    )


@app.post("/chat")
def chat_endpoint(payload: ChatRequest) -> dict:
    """
    Accepts a user message, understands it via Gemini, and returns:
    - parsed Gemini output (with reply_message in user's language)
    - comparison with 4 exact-priced options (or null if off-topic / confirm / cancel)
    """
    try:
        result = handle_food_query(
            payload.message,
            check_time=payload.check_time,
            user_location=payload.user_location,
            last_ordered_dish=payload.last_ordered_dish,
        )
    except RuntimeError as err:
        raise HTTPException(status_code=500, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=502, detail=f"Gemini parsing error: {err}")

    parsed = result["parsed"]
    comparison = result["comparison"]
    recipe = result.get("recipe")

    return {
        "reply_message": parsed["reply_message"],
        "parsed": parsed,
        "comparison": comparison,
        "recipe": recipe,
        "combo": result.get("combo"),
        "surprise": result.get("surprise"),
        "nutrition": result.get("nutrition"),
    }


@app.post("/order")
def place_dummy_order(payload: OrderRequest) -> dict:
    """
    Places a DUMMY order only when confirmation is explicitly 'Yes'.
    Prices and discounts are always recalculated from the dummy JSON files.
    """
    if payload.confirmation.strip().lower() != "yes":
        raise HTTPException(
            status_code=400,
            detail="Order NOT placed. Explicit 'Yes' confirmation is required.",
        )

    location = payload.location.strip()
    if not location:
        raise HTTPException(status_code=400, detail="Delivery location is required.")

    raw_item = _find_exact_open_item(
        restaurant_name=payload.restaurant_name,
        app_name=payload.app,
        item_name=payload.item_name,
        check_time=payload.check_time,
    )
    priced_item = calculate_price(raw_item, quantity=payload.quantity)

    order_id = f"ORD-{uuid.uuid4().hex[:6].upper()}"
    pm = normalize_payment_method(payload.payment_method)
    order = {
        "order_id": order_id,
        "status": "CONFIRMED",
        "is_dummy_order": True,
        "payment_method": pm,
        "payment_status": "NO REAL PAYMENT",
        "placed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "location": location,
        "item": priced_item,
        "delivery_partner": assign_delivery_partner(order_id),
    }
    DUMMY_ORDERS.append(order)
    return order


@app.get("/menu")
def browse_menu_endpoint(
    category: Optional[str] = None,
    veg: Optional[str] = None,
    q: Optional[str] = None,
    check_time: Optional[str] = None,
) -> dict:
    """
    Independent categorized menu browser inspired by public food delivery categories.
    Supports filtering by category, Vegetarian/Non-Vegetarian, search query, and open status.
    """
    raw_items = []
    category_counts: dict[str, int] = {}

    for restaurant in load_restaurants():
        open_now = is_restaurant_open(restaurant["open_time"], restaurant["close_time"], check_time)
        for item in restaurant["menu"]:
            cat = item["category"]
            category_counts[cat] = category_counts.get(cat, 0) + 1
            built = _build_result(restaurant, item)
            built["is_open"] = open_now
            priced = calculate_price(built, quantity=1)
            enriched = _attach_visual_and_desc(priced)
            raw_items.append(enriched)

    filtered = raw_items
    if category and category.strip().lower() not in ("all", ""):
        cat_l = category.strip().lower()
        if cat_l == "vegetarian":
            filtered = [it for it in filtered if it["veg"]]
        elif cat_l == "non-vegetarian":
            filtered = [it for it in filtered if not it["veg"]]
        else:
            filtered = [it for it in filtered if it["category"].lower() == cat_l]

    if veg == "true":
        filtered = [it for it in filtered if it["veg"]]
    elif veg == "false":
        filtered = [it for it in filtered if not it["veg"]]

    if q and q.strip():
        ql = q.strip().lower()
        filtered = [
            it for it in filtered
            if ql in it["item_name"].lower()
            or ql in it["category"].lower()
            or ql in it["restaurant_name"].lower()
            or ql in (it.get("description") or "").lower()
        ]

    # Show currently open items first, then sorted by price
    filtered.sort(key=lambda it: (not it["is_open"], it["total"]))

    preferred_order = [
        "Karnataka", "South Indian", "North Indian", "Chinese", "Italian", "Mexican",
        "Fast Food", "Street Food", "Biryani", "Pizza", "Burgers", "Sandwiches",
        "Rolls & Wraps", "Bakery", "Cakes & Desserts", "Ice Cream", "Juices",
        "Milkshakes", "Tea & Coffee", "Soft Drinks", "Mocktails",
    ]
    all_cats = preferred_order + sorted(c for c in category_counts if c not in preferred_order)
    ordered_cats = [
        {"name": c, "count": category_counts.get(c, 0)}
        for c in all_cats
        if category_counts.get(c, 0) > 0
    ]

    return {
        "total_items": len(raw_items),
        "filtered_count": len(filtered),
        "categories": ordered_cats,
        "items": filtered,
        "references": [
            {"name": "Swiggy", "url": "https://www.swiggy.com/"},
            {"name": "Zomato", "url": "https://www.zomato.com/"},
        ],
    }


@app.get("/menu-items")
def menu_items_endpoint() -> dict:
    """Return all unique real dish names available in the dummy Swiggy & Zomato JSON files."""
    items = get_all_menu_item_names()
    return {"count": len(items), "items": items}


@app.get("/learned")
def list_learned_endpoint() -> dict:
    """Return all persistently learned food aliases shared by every user."""
    aliases = load_learned_aliases()
    return {"count": len(aliases), "aliases": aliases}


@app.post("/learn")
def learn_alias_endpoint(payload: LearnRequest) -> dict:
    """
    Teach the backend a new food name/spelling mapped to a real JSON menu dish.
    Saved permanently in backend/data/learned_aliases.json for all users.
    """
    try:
        return learn_alias(payload.alias, payload.target_dish)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.get("/dish-image")
def dish_image_endpoint(name: str, category: str = "Karnataka", svg: bool = False):
    """Serve a real royalty-free food photograph (cached) with crisp SVG fallback."""
    if not svg:
        real_url = resolve_real_food_photo(name, category=category)
        if real_url:
            return RedirectResponse(url=real_url, status_code=302, headers={"Cache-Control": "public, max-age=86400"})
    content = build_dish_image_svg(name, category=category)
    return Response(content=content, media_type="image/svg+xml")


class AiAskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    language: str = Field(default="english")


@app.post("/ai/ask")
def ai_ask_endpoint(payload: AiAskRequest) -> dict:
    """Answer ANY question — math, live clock, CSE/AI, Wikipedia GK, or OpenAI/Gemini."""
    return answer_any_question(payload.question, language=payload.language)


@app.post("/analyze-food-image")
async def analyze_food_image_endpoint(
    files: list[UploadFile] = File(...),
    user_location: Optional[str] = Form(default=None),
    check_time: Optional[str] = Form(default=None),
) -> dict:
    """
    Accept one or multiple uploaded food photos, identify food items using AI Vision
    (OpenAI ChatGPT Vision or Gemini Vision, with honest filename fallback if no key),
    and check real availability + exact prices against the Swiggy & Zomato JSON menus.
    """
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one image.")
    if len(files) > 5:
        raise HTTPException(status_code=400, detail="Please upload up to 5 images at a time.")

    files_data = []
    for f in files:
        content = await f.read()
        files_data.append((f.filename or "image.jpg", f.content_type or "", content))

    try:
        return analyze_food_images(
            files_data=files_data,
            check_time=(check_time or "").strip() or None,
            user_location=(user_location or "").strip() or None,
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Image analysis failed: {err}")


@app.post("/cart/order")
def place_cart_dummy_order(payload: CartOrderRequest) -> dict:
    """
    Place a DUMMY order for multiple cart items only when confirmation is explicitly 'Yes'.
    Re-verifies every item and recalculates every rupee strictly from JSON files.
    """
    if payload.confirmation.strip().lower() != "yes":
        raise HTTPException(
            status_code=400,
            detail="Order NOT placed. Explicit 'Yes' confirmation is required.",
        )
    location = payload.location.strip()
    if not location:
        raise HTTPException(status_code=400, detail="Delivery location is required.")

    priced_items = []
    grand_total = 0.0
    for cart_item in payload.items:
        raw_item = _find_exact_open_item(
            restaurant_name=cart_item.restaurant_name,
            app_name=cart_item.app,
            item_name=cart_item.item_name,
            check_time=payload.check_time,
        )
        priced = calculate_price(raw_item, quantity=cart_item.quantity)
        priced_items.append(priced)
        grand_total = round(grand_total + priced["total"], 2)

    order_id = f"ORD-{uuid.uuid4().hex[:6].upper()}"
    pm = normalize_payment_method(payload.payment_method)
    order = {
        "order_id": order_id,
        "status": "CONFIRMED",
        "is_dummy_order": True,
        "payment_method": pm,
        "payment_status": "NO REAL PAYMENT",
        "placed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "location": location,
        "items": priced_items,
        "item": priced_items[0],
        "grand_total": grand_total,
        "delivery_partner": assign_delivery_partner(order_id),
    }
    DUMMY_ORDERS.append(order)
    return order


@app.post("/recipe")
def recipe_endpoint(payload: RecipeRequest) -> dict:
    """Return step-by-step preparation instructions for an ordered dish."""
    try:
        return get_dish_preparation(payload.dish, language=payload.language)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.get("/analytics")
def analytics_endpoint(check_time: Optional[str] = None) -> dict:
    """
    Live real-time dashboard analytics computed directly from dummy Swiggy & Zomato
    JSON data, shared learned aliases, and placed session dummy orders.
    """
    restaurants = load_restaurants()
    open_count = 0
    platforms = {
        "Swiggy": {"restaurants": 0, "open_now": 0, "items": 0, "avg_rating": 0.0, "avg_delivery_mins": 0.0, "_r": [], "_t": []},
        "Zomato": {"restaurants": 0, "open_now": 0, "items": 0, "avg_rating": 0.0, "avg_delivery_mins": 0.0, "_r": [], "_t": []},
    }
    unique_dishes = set()
    categories = set()
    veg_count = 0
    nonveg_count = 0
    top_deals = []

    for r in restaurants:
        is_open = is_restaurant_open(r["open_time"], r["close_time"], check_time)
        if is_open:
            open_count += 1
        app_name = r["app"]
        p = platforms.setdefault(app_name, {"restaurants": 0, "open_now": 0, "items": 0, "avg_rating": 0.0, "avg_delivery_mins": 0.0, "_r": [], "_t": []})
        p["restaurants"] += 1
        if is_open:
            p["open_now"] += 1
        p["_r"].append(float(r["rating"]))
        p["_t"].append(int(r["delivery_time_mins"]))
        p["items"] += len(r["menu"])
        for it in r["menu"]:
            unique_dishes.add(it["item_name"])
            categories.add(it["category"])
            if it["veg"]:
                veg_count += 1
            else:
                nonveg_count += 1
            if is_open and it.get("discount", 0) > 0:
                priced = calculate_price(_build_result(r, it), quantity=1)
                top_deals.append({
                    "item_name": it["item_name"],
                    "restaurant_name": r["restaurant_name"],
                    "app": app_name,
                    "discount": it["discount"],
                    "total": priced["total"],
                    "rating": r["rating"],
                })

    for p in platforms.values():
        p["avg_rating"] = round(sum(p["_r"]) / len(p["_r"]), 2) if p["_r"] else 0.0
        p["avg_delivery_mins"] = round(sum(p["_t"]) / len(p["_t"]), 1) if p["_t"] else 0.0
        del p["_r"]
        del p["_t"]

    top_deals.sort(key=lambda d: (-d["discount"], d["total"]))
    demo_spend = round(
        sum(float(o.get("grand_total", o.get("item", {}).get("total", 0))) for o in DUMMY_ORDERS),
        2,
    )

    return {
        "total_restaurants": len(restaurants),
        "open_restaurants": open_count,
        "closed_restaurants": len(restaurants) - open_count,
        "total_menu_entries": veg_count + nonveg_count,
        "unique_dishes": len(unique_dishes),
        "total_categories": len(categories),
        "veg_entries": veg_count,
        "nonveg_entries": nonveg_count,
        "learned_aliases": len(load_learned_aliases()),
        "orders_placed": len(DUMMY_ORDERS),
        "demo_spend": demo_spend,
        "platforms": platforms,
        "top_deals": top_deals[:5],
        "ai_configured": bool(
            os.getenv("OPENAI_API_KEY", "").strip()
            or (
                os.getenv("GEMINI_API_KEY", "").strip()
                and os.getenv("GEMINI_API_KEY", "").strip() != "your_gemini_api_key_here"
            )
        ),
    }


@app.get("/about")
def about_endpoint() -> dict:
    """Official project metadata, architecture overview, and reference links."""
    return {
        "project": "AI Food Order (College Project — Pro Edition)",
        "mode": "Independent Educational Dummy Demo (No real orders or payments)",
        "stack": ["Python FastAPI", "Gemini / OpenAI API (optional)", "Flutter + PWA", "HTML/CSS/JS"],
        "references": [
            {"name": "Swiggy (Official Reference)", "url": "https://www.swiggy.com/"},
            {"name": "Zomato (Official Reference)", "url": "https://www.zomato.com/"},
            {"name": "GitHub Repository", "url": "https://github.com/nithin43-bk/ai-food-order"},
            {"name": "Swagger API Docs", "url": "/docs"},
        ],
    }


@app.get("/surprise")
def surprise_endpoint(
    mood: str = "any",
    veg_only: bool = False,
    max_budget: Optional[float] = None,
    check_time: Optional[str] = None,
) -> dict:
    """Mood-aware random pick from currently open real Swiggy & Zomato dummy items."""
    try:
        return get_surprise_pick(mood=mood, veg_only=veg_only, max_budget=max_budget, check_time=check_time)
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))


@app.get("/combo")
def combo_endpoint(
    budget: float = 350.0,
    veg_only: bool = False,
    check_time: Optional[str] = None,
) -> dict:
    """Build a budget-optimized 3-item meal combo (Main + Side + Drink/Dessert)."""
    try:
        return build_smart_combo(budget=budget, veg_only=veg_only, check_time=check_time)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.get("/nutrition")
def nutrition_endpoint(dish: str, category: str = "") -> dict:
    """Return clearly labeled approximate nutrition estimates per serving."""
    if not dish.strip():
        raise HTTPException(status_code=400, detail="Dish name is required.")
    return estimate_nutrition(dish.strip(), category=category)


@app.get("/timing-advisor")
def timing_advisor_endpoint(check_time: Optional[str] = None, weather: str = "clear") -> dict:
    """Unique 'Wait-or-Order Now?' demand & weather surge advisor."""
    return get_timing_advisor(check_time=check_time, weather=weather)


@app.post("/taste-dna")
def taste_dna_endpoint(payload: TasteDnaRequest) -> dict:
    """Compute a 5-axis Taste DNA fingerprint from the user's real history/favorites."""
    return compute_taste_dna(payload.items)


@app.get("/impact")
def meal_impact_endpoint(dish: str, quantity: int = 1, veg: Optional[bool] = None, category: str = "") -> dict:
    """Approximate Earn-Your-Meal burn time (walk/jog/cycle) + CO2e eco grade."""
    if not dish.strip():
        raise HTTPException(status_code=400, detail="Dish name is required.")
    return get_meal_impact(dish.strip(), quantity=quantity, veg=veg, category=category)


@app.get("/ai-status")
def ai_status_endpoint() -> dict:
    """Return live stats & 5-fold cross-validation accuracy of the trained local AI model."""
    return get_ai_status()


@app.post("/ai-train")
def ai_train_endpoint(payload: TrainAiRequest) -> dict:
    """Add a new labeled training example and immediately retrain the local TF-IDF AI model."""
    try:
        return add_training_example(payload.text, payload.intent)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.get("/orders")
def list_dummy_orders() -> dict:
    """Return all dummy orders placed during this server session."""
    return {"count": len(DUMMY_ORDERS), "orders": DUMMY_ORDERS}


class VoiceCommandRequest(BaseModel):
    transcript: str = Field(..., min_length=1, description="Spoken text converted via speech recognition")
    language_hint: Optional[str] = Field(default=None, description="Optional BCP-47 hint (e.g. kn-IN, hi-IN, ta-IN)")
    cart_items: list[dict] = Field(default_factory=list, description="Current frontend cart items")
    last_item: Optional[dict] = Field(default=None, description="Last offered dish for follow-up 'add/yes' commands")
    awaiting_add_confirm: bool = Field(default=False, description="True if assistant just asked 'Add to cart?'")
    check_time: Optional[str] = Field(default=None, description="Optional HH:MM test time")


@app.get("/voice/languages")
def voice_languages_endpoint() -> dict:
    """List supported multilingual voice ordering locales."""
    return {
        "languages": [
            {"code": "auto", "name": "Auto Detect", "bcp47": "en-IN"},
            {"code": "english", "name": "English", "bcp47": "en-IN"},
            {"code": "kannada", "name": "ಕನ್ನಡ (Kannada)", "bcp47": "kn-IN"},
            {"code": "hindi", "name": "हिन्दी (Hindi)", "bcp47": "hi-IN"},
            {"code": "telugu", "name": "తెలుగు (Telugu)", "bcp47": "te-IN"},
            {"code": "tamil", "name": "தமிழ் (Tamil)", "bcp47": "ta-IN"},
            {"code": "malayalam", "name": "മലയാളം (Malayalam)", "bcp47": "ml-IN"},
            {"code": "marathi", "name": "मराठी (Marathi)", "bcp47": "mr-IN"},
            {"code": "bengali", "name": "বাংলা (Bengali)", "bcp47": "bn-IN"},
            {"code": "gujarati", "name": "ગુજરાતી (Gujarati)", "bcp47": "gu-IN"},
            {"code": "punjabi", "name": "ਪੰਜਾਬੀ (Punjabi)", "bcp47": "pa-IN"},
            {"code": "urdu", "name": "اردو (Urdu)", "bcp47": "ur-PK"},
        ],
        "bcp47_map": LANG_TO_BCP47,
    }


@app.post("/voice/command")
def voice_command_endpoint(payload: VoiceCommandRequest) -> dict:
    """Understand multilingual voice command and execute real DB search / cart guidance."""
    return process_voice_command(
        transcript=payload.transcript,
        language_hint=payload.language_hint,
        cart_items=payload.cart_items,
        last_item=payload.last_item,
        awaiting_add_confirm=payload.awaiting_add_confirm,
        check_time=payload.check_time,
    )


class DigitalTwinProfileRequest(BaseModel):
    veg_preference: str = Field(default="any", description="any | veg | nonveg")
    spice_level: str = Field(default="medium", description="mild | medium | spicy")
    budget_max: float = Field(default=250.0, gt=0)
    daily_calorie_goal: int = Field(default=2000, ge=1200, le=4500)
    favorite_cuisines: list[str] = Field(default_factory=lambda: ["Karnataka", "South Indian", "Biryani"])
    history_items: list[dict] = Field(default_factory=list)
    check_time: Optional[str] = Field(default=None)


class DigitalTwinSimulateRequest(BaseModel):
    dish: str = Field(..., min_length=1)
    quantity: int = Field(default=1, ge=1, le=10)
    veg_preference: str = Field(default="any")
    spice_level: str = Field(default="medium")
    budget_max: float = Field(default=250.0, gt=0)
    daily_calorie_goal: int = Field(default=2000, ge=1200, le=4500)
    favorite_cuisines: list[str] = Field(default_factory=lambda: ["Karnataka", "South Indian", "Biryani"])
    check_time: Optional[str] = Field(default=None)


@app.post("/digital-twin/profile")
def digital_twin_profile_endpoint(payload: DigitalTwinProfileRequest) -> dict:
    """Build the customer's AI Food Digital Twin and return Top 5 compatible real open dishes."""
    return build_food_digital_twin(
        veg_preference=payload.veg_preference,
        spice_level=payload.spice_level,
        budget_max=payload.budget_max,
        daily_calorie_goal=payload.daily_calorie_goal,
        favorite_cuisines=payload.favorite_cuisines,
        history_items=payload.history_items,
        check_time=payload.check_time,
    )


@app.post("/digital-twin/simulate")
def digital_twin_simulate_endpoint(payload: DigitalTwinSimulateRequest) -> dict:
    """Simulate ordering a dish before checkout + suggest a real Better Twin Swap."""
    return simulate_meal_twin(
        dish=payload.dish,
        quantity=payload.quantity,
        veg_preference=payload.veg_preference,
        spice_level=payload.spice_level,
        budget_max=payload.budget_max,
        daily_calorie_goal=payload.daily_calorie_goal,
        favorite_cuisines=payload.favorite_cuisines,
        check_time=payload.check_time,
    )


class TrackOrderRequest(BaseModel):
    order_id: str = Field(..., min_length=1)
    restaurant_name: str = Field(..., min_length=1)
    app: str = Field(default="Swiggy")
    location: str = Field(default="Bengaluru")
    placed_at: Optional[str] = Field(default=None)
    elapsed_secs: Optional[int] = Field(default=None, ge=0)
    base_eta_mins: int = Field(default=25, ge=5)
    check_time: Optional[str] = Field(default=None)


class RatingSubmitRequest(BaseModel):
    order_id: str = Field(default="DIRECT")
    restaurant_name: str = Field(..., min_length=1)
    app: str = Field(default="Swiggy")
    food_rating: int = Field(..., ge=1, le=5)
    delivery_rating: int = Field(..., ge=1, le=5)
    delivery_partner_name: str = Field(default="")
    comment: str = Field(default="")
    user_name: str = Field(default="Customer")


@app.post("/track")
def track_order_post_endpoint(payload: TrackOrderRequest) -> dict:
    """Live order tracking with demo delivery partner & restaurant info (restart-safe)."""
    return build_tracking_status(
        order_id=payload.order_id,
        restaurant_name=payload.restaurant_name,
        app_name=payload.app,
        location=payload.location,
        placed_at=payload.placed_at,
        elapsed_secs=payload.elapsed_secs,
        base_eta_mins=payload.base_eta_mins,
        check_time=payload.check_time,
    )


@app.get("/orders/{order_id}/track")
def track_order_by_id_endpoint(order_id: str, elapsed_secs: Optional[int] = None, check_time: Optional[str] = None) -> dict:
    """Track a session dummy order by its order ID."""
    found = next((o for o in DUMMY_ORDERS if o["order_id"].upper() == order_id.strip().upper()), None)
    if not found:
        raise HTTPException(status_code=404, detail=f"Order '{order_id}' not found in this session.")
    item = found.get("item") or {}
    return build_tracking_status(
        order_id=found["order_id"],
        restaurant_name=item.get("restaurant_name", "Meghana Foods"),
        app_name=item.get("app", "Swiggy"),
        location=found.get("location", "Bengaluru"),
        placed_at=found.get("placed_at"),
        elapsed_secs=elapsed_secs,
        base_eta_mins=int(item.get("delivery_time_mins") or 25),
        check_time=check_time,
    )


@app.get("/restaurants")
def list_restaurants_endpoint(check_time: Optional[str] = None) -> dict:
    """List all dummy Swiggy & Zomato restaurants with hours, ratings, and open status."""
    items = list_all_restaurants_summary(check_time=check_time)
    return {"count": len(items), "restaurants": items}


@app.get("/restaurant/info")
def restaurant_info_endpoint(name: str, app: Optional[str] = None, check_time: Optional[str] = None) -> dict:
    """Fetch complete details for a restaurant including ratings & user reviews."""
    info = get_restaurant_info(name, app_name=app, check_time=check_time)
    if not info:
        raise HTTPException(status_code=404, detail=f"Restaurant '{name}' not found.")
    return info


@app.get("/ratings")
def list_ratings_endpoint(restaurant_name: Optional[str] = None) -> dict:
    """Get customer ratings summary and reviews (optionally filtered by restaurant)."""
    return get_ratings_summary(restaurant_name=restaurant_name)


@app.post("/ratings")
def submit_rating_endpoint(payload: RatingSubmitRequest) -> dict:
    """Submit 1-5 star ratings for both food/restaurant and delivery partner."""
    return submit_rating(
        order_id=payload.order_id,
        restaurant_name=payload.restaurant_name,
        app_name=payload.app,
        food_rating=payload.food_rating,
        delivery_rating=payload.delivery_rating,
        delivery_partner_name=payload.delivery_partner_name,
        comment=payload.comment,
        user_name=payload.user_name,
    )


class NitaExecuteRequest(BaseModel):
    command: str = Field(..., min_length=1, description="Natural voice or text command for MIA")
    session_id: str = Field(default="default")
    cart_items: list[dict] = Field(default_factory=list)
    recent_orders: list[dict] = Field(default_factory=list, description="Optional client-persisted recent orders")
    user_location: Optional[str] = Field(default=None)
    language_hint: Optional[str] = Field(default=None)
    check_time: Optional[str] = Field(default=None)
    user_confirmed: bool = Field(default=False)


@app.get("/tara/status")
@app.get("/mia/status")
@app.get("/nita/status")
def nita_status_endpoint() -> dict:
    """Return TARA capabilities, dynamic tool registry & security rules."""
    tools = NITA.registry.list_metadata()
    return {
        "app_name": "AI.ORDER",
        "assistant": "TARA",
        "full_name": "Smart Voice & Task Assistant",
        "status": "online",
        "wake_phrase": "Hello Tara",
        "supported_languages": ["english", "kannada", "kanglish", "hindi", "hinglish", "telugu", "tamil", "malayalam", "marathi", "bengali", "gujarati", "punjabi", "urdu"],
        "tool_count": len(tools),
        "tools": tools,
        "security": [
            "Confirmation required before order placement",
            "Real payments safely disabled (demo mode only)",
            "Confirmation required before clearing cart or cancelling",
            "All results verified against actual Swiggy/Zomato JSON",
            "API keys remain strictly server-side",
        ],
    }


@app.post("/tara/execute")
@app.post("/mia/execute")
@app.post("/nita/execute")
def nita_execute_endpoint(payload: NitaExecuteRequest) -> dict:
    """Run TARA autonomous multi-step AI agent pipeline on any natural command."""
    merged_orders = list(DUMMY_ORDERS) if DUMMY_ORDERS else list(payload.recent_orders or [])
    return NITA.execute(
        command=payload.command,
        session_id=payload.session_id,
        cart_items=payload.cart_items,
        orders=merged_orders,
        user_location=payload.user_location,
        language_hint=payload.language_hint,
        check_time=payload.check_time,
        user_confirmed=payload.user_confirmed,
    )


@app.get("/tara/history")
@app.get("/mia/history")
@app.get("/nita/history")
def nita_history_endpoint(session_id: str = "default") -> dict:
    """Return TARA action execution history for a session."""
    ctx = NITA.context_mgr.get(session_id)
    return {"session_id": ctx.session_id, "history": list(reversed(ctx.action_history))}


@app.post("/tara/context/reset")
@app.post("/mia/context/reset")
@app.post("/nita/context/reset")
def nita_reset_endpoint(session_id: str = "default") -> dict:
    """Reset TARA conversational context for a session."""
    ctx = NITA.context_mgr.reset(session_id)
    return {"reset": True, "session_id": ctx.session_id}


# ─────────────────────── USER LOGIN & SQUADCART LIVE ROOMS ───────────────────────
class AuthRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2)
    email: str = Field(..., min_length=4)
    password: str = Field(..., min_length=4)
    phone: str = Field(default="")


class AuthLoginRequest(BaseModel):
    email: str = Field(..., min_length=4)
    password: str = Field(..., min_length=1)


class SquadCreateRequest(BaseModel):
    host_name: str = Field(..., min_length=1)
    host_id: str = Field(..., min_length=1)
    room_name: str = Field(default="Friends Squad Order")
    location: str = Field(default="Bengaluru")


class SquadJoinRequest(BaseModel):
    member_name: str = Field(..., min_length=1)
    member_id: str = Field(..., min_length=1)


class SquadAddItemRequest(BaseModel):
    member_id: str = Field(..., min_length=1)
    member_name: str = Field(..., min_length=1)
    restaurant_name: str = Field(..., min_length=1)
    app: str = Field(..., min_length=1)
    item_name: str = Field(..., min_length=1)
    quantity: int = Field(default=1, ge=1, le=20)
    note: str = Field(default="")
    check_time: Optional[str] = Field(default=None)


class SquadRemoveItemRequest(BaseModel):
    entry_id: str = Field(..., min_length=1)
    member_id: str = Field(..., min_length=1)


class SquadReadyRequest(BaseModel):
    member_id: str = Field(..., min_length=1)
    ready: bool = Field(default=True)


class SquadOrderRequest(BaseModel):
    host_id: str = Field(..., min_length=1)
    location: str = Field(default="Bengaluru")
    confirmation: str = Field(..., description="Must be 'Yes'")
    check_time: Optional[str] = Field(default=None)


@app.post("/auth/register")
def auth_register_endpoint(payload: AuthRegisterRequest) -> dict:
    try:
        return register_account(payload.name, payload.email, payload.password, payload.phone)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/auth/login")
def auth_login_endpoint(payload: AuthLoginRequest) -> dict:
    try:
        return login_account(payload.email, payload.password)
    except ValueError as err:
        raise HTTPException(status_code=401, detail=str(err))


@app.get("/auth/me")
def auth_me_endpoint(authorization: Optional[str] = Header(default=None)) -> dict:
    token = (authorization or "").replace("Bearer ", "").replace("bearer ", "").strip()
    user = verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in.")
    return {"user": user}


@app.post("/squad/create")
def squad_create_endpoint(payload: SquadCreateRequest) -> dict:
    return create_squad_room(payload.host_name, payload.host_id, payload.room_name, payload.location)


@app.get("/squad/my")
def squad_my_endpoint(member_id: str) -> dict:
    return {"rooms": list_user_squad_rooms(member_id)}


@app.get("/squad/{code}")
def squad_get_endpoint(code: str) -> dict:
    try:
        return get_squad_room(code)
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))


@app.post("/squad/{code}/join")
def squad_join_endpoint(code: str, payload: SquadJoinRequest) -> dict:
    try:
        return join_squad_room(code, payload.member_name, payload.member_id)
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))


@app.post("/squad/{code}/items")
def squad_add_item_endpoint(code: str, payload: SquadAddItemRequest) -> dict:
    try:
        return add_squad_item(
            code=code,
            member_id=payload.member_id,
            member_name=payload.member_name,
            restaurant_name=payload.restaurant_name,
            app_name=payload.app,
            item_name=payload.item_name,
            quantity=payload.quantity,
            note=payload.note,
            check_time=payload.check_time,
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/squad/{code}/items/remove")
def squad_remove_item_endpoint(code: str, payload: SquadRemoveItemRequest) -> dict:
    try:
        return remove_squad_item(code, payload.entry_id, payload.member_id)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


class SquadQtyRequest(BaseModel):
    entry_id: str = Field(..., min_length=1)
    member_id: str = Field(..., min_length=1)
    delta: int = Field(..., ge=-5, le=5)


class SquadLocationRequest(BaseModel):
    host_id: str = Field(..., min_length=1)
    location: str = Field(..., min_length=2)


class SquadChatRequest(BaseModel):
    member_id: str = Field(..., min_length=1)
    member_name: str = Field(default="Friend")
    text: str = Field(..., min_length=1, max_length=240)


class SquadPollCreateRequest(BaseModel):
    creator_name: str = Field(default="Friend")
    question: str = Field(default="Where should we order from?")
    options: list[str] = Field(..., min_length=2)


class SquadPollVoteRequest(BaseModel):
    member_id: str = Field(..., min_length=1)
    option_index: int = Field(..., ge=0)


@app.post("/squad/{code}/items/qty")
def squad_qty_endpoint(code: str, payload: SquadQtyRequest) -> dict:
    try:
        return update_squad_item_qty(code, payload.entry_id, payload.member_id, payload.delta)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/squad/{code}/location")
def squad_location_endpoint(code: str, payload: SquadLocationRequest) -> dict:
    try:
        return update_squad_location(code, payload.host_id, payload.location)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/squad/{code}/chat")
def squad_chat_endpoint(code: str, payload: SquadChatRequest) -> dict:
    try:
        return add_squad_chat_message(code, payload.member_id, payload.member_name, payload.text)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/squad/{code}/poll")
def squad_poll_create_endpoint(code: str, payload: SquadPollCreateRequest) -> dict:
    try:
        return create_squad_poll(code, payload.creator_name, payload.question, payload.options)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/squad/{code}/poll/vote")
def squad_poll_vote_endpoint(code: str, payload: SquadPollVoteRequest) -> dict:
    try:
        return vote_squad_poll(code, payload.member_id, payload.option_index)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/squad/{code}/ready")
def squad_ready_endpoint(code: str, payload: SquadReadyRequest) -> dict:
    try:
        return toggle_squad_ready(code, payload.member_id, payload.ready)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.post("/squad/{code}/order")
def squad_order_endpoint(code: str, payload: SquadOrderRequest) -> dict:
    try:
        room = place_squad_order(code, payload.host_id, payload.location, payload.confirmation, payload.check_time)
        DUMMY_ORDERS.append(room["order_receipt"])
        return room
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


@app.get("/squad/{code}/events")
async def squad_events_stream(code: str):
    """Real-time SSE stream pushing every friend join/dish/ready/order update to ALL phones."""
    try:
        initial = get_squad_room(code)
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))

    q = subscribe_room(code)

    async def gen():
        try:
            yield f"data: {json.dumps(initial)}\n\n"
            while True:
                try:
                    room = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield f"data: {json.dumps(room)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            unsubscribe_room(code, q)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
