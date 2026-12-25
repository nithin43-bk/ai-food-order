"""
MealTwin Engine — Unique, innovative features for the AI Food Ordering app:
  1. "Wait-or-Order Now?" Demand & Timing Advisor (peak hours + simulated weather).
  2. "Taste DNA" 5-Axis Personal Palate Fingerprint from real orders/favorites.
  3. "Earn-Your-Meal" Burn Time (walk/jog/cycle) + Approximate Eco CO2e & Greener Swap.

All estimates (weather simulation, kcal burn, CO2e) are explicitly labeled as
approximate / demo educational metrics. Menu prices & discounts remain 100% exact JSON.
"""

from datetime import datetime
from typing import Optional

from image_search import _attach_visual_and_desc
from pricing import calculate_price
from search import is_restaurant_open, load_restaurants
from smart_features import estimate_nutrition


def _parse_minutes(time_str: Optional[str]) -> int:
    if time_str:
        try:
            h, m = map(int, time_str.strip().split(":"))
            return h * 60 + m
        except Exception:
            pass
    now = datetime.now()
    return now.hour * 60 + now.minute


def get_timing_advisor(
    check_time: Optional[str] = None,
    weather: str = "clear",
) -> dict:
    """
    Compute a transparent 0-100 Order Pressure Index using time-of-day demand,
    live open/closing restaurant ratios, and simulated weather impact.
    """
    mins = _parse_minutes(check_time)
    hour = mins / 60.0
    weather_key = (weather or "clear").strip().lower()
    if weather_key not in ("clear", "rain", "heavy_rain"):
        weather_key = "clear"

    # Base demand curve across a 24h day
    if 12.5 <= hour <= 14.5:
        base_score, slot = 68, "Lunch Peak Rush"
    elif 19.5 <= hour <= 22.25:
        base_score, slot = 74, "Dinner Peak Rush"
    elif 16.5 <= hour <= 18.5:
        base_score, slot = 46, "Evening Snack Wave"
    elif 7.5 <= hour <= 10.0:
        base_score, slot = 42, "Breakfast Window"
    elif 22.5 <= hour or hour <= 4.0:
        base_score, slot = 38, "Late-Night Cravings"
    else:
        base_score, slot = 22, "Off-Peak Quiet Hour"

    weather_boost = {"clear": 0, "rain": 16, "heavy_rain": 26}[weather_key]
    extra_eta = {"clear": 0, "rain": 8, "heavy_rain": 15}[weather_key]

    restaurants = load_restaurants()
    open_rests = [r for r in restaurants if is_restaurant_open(r["open_time"], r["close_time"], check_time)]
    closing_soon = 0
    for r in open_rests:
        if r["open_time"] == "00:00" and r["close_time"] == "23:59":
            continue
        close_m = _parse_minutes(r["close_time"])
        diff = (close_m - mins) % (24 * 60)
        if 0 < diff <= 60:
            closing_soon += 1

    pressure = min(100, base_score + weather_boost + (5 if closing_soon >= 2 else 0))

    if closing_soon >= 2 and pressure < 80:
        verdict = "HURRY — ORDER NOW"
        color = "amber"
        advice = f"{closing_soon} open restaurant(s) close within 60 mins! Order now before daytime menus shut."
    elif pressure >= 78:
        verdict = "HIGH RUSH — EXPECT DELAY"
        color = "red"
        advice = f"{slot} + {weather_key.replace('_', ' ')} simulation: add ~{extra_eta + 5} min buffer or pick a nearby 24-hour fast kitchen."
    elif pressure >= 50:
        verdict = "MODERATE — ORDER SOON"
        color = "amber"
        advice = f"{slot}: good availability ({len(open_rests)}/{len(restaurants)} hotels open). Order now to beat the peak."
    else:
        verdict = "BEST TIME — ORDER NOW"
        color = "green"
        advice = f"{slot}: lowest demand! Fastest delivery windows available across {len(open_rests)} open restaurants."

    fastest_picks = sorted(open_rests, key=lambda r: r["delivery_time_mins"])[:3]
    fast_list = [
        {
            "restaurant_name": r["restaurant_name"],
            "app": r["app"],
            "location": r["location"],
            "est_mins": r["delivery_time_mins"] + extra_eta,
            "rating": r["rating"],
        }
        for r in fastest_picks
    ]

    return {
        "pressure_index": pressure,
        "time_slot": slot,
        "weather_sim": weather_key,
        "extra_eta_mins": extra_eta,
        "open_restaurants": len(open_rests),
        "total_restaurants": len(restaurants),
        "closing_soon_count": closing_soon,
        "verdict": verdict,
        "color": color,
        "advice": advice,
        "fastest_now": fast_list,
        "note": "Weather & demand index are simulated for college demo; restaurant hours are real dummy JSON.",
    }


def compute_taste_dna(history_items: list[dict]) -> dict:
    """
    Build a 5-axis Taste DNA fingerprint strictly from the user's real ordered /
    cart / favorited dishes. Never invents fake history — gives a starter profile
    when history is empty.
    """
    if not history_items:
        return {
            "empty": True,
            "persona": "New Explorer",
            "tagline": "Place an order or favorite dishes to unlock your personal Taste DNA!",
            "sample_size": 0,
            "axes": [
                {"label": "Spice", "score": 50},
                {"label": "Karnataka", "score": 50},
                {"label": "Veg", "score": 50},
                {"label": "Value", "score": 50},
                {"label": "Speed", "score": 50},
            ],
            "recommended": None,
        }

    n = len(history_items)
    spicy_hits = 0
    ka_hits = 0
    veg_hits = 0
    discount_scores = []
    speed_scores = []
    tried_names = set()

    for it in history_items:
        name = str(it.get("item_name", "")).lower()
        cat = str(it.get("category", "")).lower()
        tried_names.add(name)
        if any(w in name for w in ("biryani", "chilli", "ghee roast", "mandakki", "sukka", "pandi", "spicy", "tandoori", "kolhapuri", "masala", "schezwan", "pepper", "girmit")):
            spicy_hits += 1
        if "karnataka" in cat or any(w in name for w in ("ragi", "jolada", "sajje", "bassaru", "bisi bele", "dosa", "idli", "maddur", "holige", "mysore", "dharwad", "kunda", "kori rotti", "neer dosa", "pandi", "donne")):
            ka_hits += 1
        if it.get("veg"):
            veg_hits += 1
        price = max(1.0, float(it.get("price") or 100))
        disc = float(it.get("discount") or 0)
        discount_scores.append(min(100.0, (disc / price) * 400.0))
        mins = float(it.get("delivery_time_mins") or 26)
        speed_scores.append(max(10.0, min(100.0, (42.0 - mins) * 3.8)))

    spice = round(min(100, max(15, (spicy_hits / n) * 100 + 15)))
    karnataka = round(min(100, max(15, (ka_hits / n) * 100 + 10)))
    veg = round(min(100, (veg_hits / n) * 100))
    value = round(sum(discount_scores) / n)
    speed = round(sum(speed_scores) / n)

    if karnataka >= 65 and spice >= 55:
        persona = "Karnataka Spice Royal"
        tagline = "You love bold, authentic regional flavors across Karnataka!"
    elif karnataka >= 65:
        persona = "Heritage Foodie"
        tagline = "True fan of traditional Karnataka comfort classics."
    elif veg >= 80:
        persona = "Green Gourmet"
        tagline = "Clean, plant-forward vegetarian choices lead your palate."
    elif spice >= 65:
        persona = "Heat Seeker"
        tagline = "Fiery masalas, biryanis, and bold Indo-Chinese kicks!"
    elif value >= 60:
        persona = "Deal Hunter"
        tagline = "You always sniff out the sharpest discounts across Swiggy & Zomato."
    else:
        persona = "Balanced Explorer"
        tagline = "You enjoy a great mix of Indian, Karnataka, and global cuisines."

    # Pick an untried real open dish matching the dominant DNA axis
    recommended = None
    for r in load_restaurants():
        if not is_restaurant_open(r["open_time"], r["close_time"]):
            continue
        for it in r["menu"]:
            if it["item_name"].lower() in tried_names:
                continue
            if veg >= 80 and not it["veg"]:
                continue
            if karnataka >= 60 and it["category"] != "Karnataka":
                continue
            priced = calculate_price(
                {
                    "restaurant_name": r["restaurant_name"], "app": r["app"], "location": r["location"],
                    "item_name": it["item_name"], "category": it["category"], "veg": it["veg"],
                    "price": it["price"], "delivery_fee": r["delivery_fee"],
                    "tax_percent": r["tax_percent"], "discount": it["discount"],
                    "rating": r["rating"], "num_ratings": r["num_ratings"],
                    "delivery_time_mins": r["delivery_time_mins"], "opening_hours": r["opening_hours"],
                    "description": it.get("description", ""),
                },
                quantity=1,
            )
            recommended = _attach_visual_and_desc(priced)
            break
        if recommended:
            break

    return {
        "empty": False,
        "persona": persona,
        "tagline": tagline,
        "sample_size": n,
        "axes": [
            {"label": "Spice", "score": spice},
            {"label": "Karnataka", "score": karnataka},
            {"label": "Veg", "score": veg},
            {"label": "Value", "score": value},
            {"label": "Speed", "score": speed},
        ],
        "recommended": recommended,
    }


def get_meal_impact(dish: str, quantity: int = 1, veg: Optional[bool] = None, category: str = "") -> dict:
    """
    Compute approximate burn-time (walk / jog / cycle) and estimated CO2e eco footprint
    for a dish, plus a lower-CO2e real alternative swap suggestion.
    """
    qty = max(1, int(quantity or 1))
    nutr = estimate_nutrition(dish, category=category)
    total_kcal = nutr["calories_kcal"] * qty

    # Standard approximate MET burn rates for an average adult
    walk_mins = round(total_kcal / 4.2)
    jog_mins = round(total_kcal / 9.5)
    cycle_mins = round(total_kcal / 7.2)

    d_low = dish.lower()
    if any(w in d_low for w in ("mutton", "pandi", "pork", "beef")):
        co2_per = 3.8
        grade = "C"
    elif any(w in d_low for w in ("prawn", "fish", "seafood")):
        co2_per = 2.1
        grade = "B"
    elif any(w in d_low for w in ("chicken", "kori", "donne")):
        co2_per = 1.6
        grade = "B"
    elif veg is False or any(w in d_low for w in ("egg", "omelette")):
        co2_per = 1.1
        grade = "B+"
    elif any(w in d_low for w in ("cheese", "pizza", "paneer", "butter", "milkshake", "ice cream", "cake")):
        co2_per = 0.9
        grade = "A"
    elif any(w in d_low for w in ("ragi", "jolada", "sajje", "idli", "dosa", "poha", "avalakki", "juice", "mojito", "tea")):
        co2_per = 0.35
        grade = "A+"
    else:
        co2_per = 0.55
        grade = "A"

    total_co2 = round(co2_per * qty, 2)
    greener_swap = None
    if co2_per > 0.7:
        swap_target = "Jolada Rotti" if co2_per >= 1.5 else "Ragi Mudde"
        saved = round(max(0.1, (co2_per - 0.35) * qty), 2)
        greener_swap = f"Swap to {swap_target} to save ~{saved} kg CO₂e!"

    return {
        "dish": dish,
        "quantity": qty,
        "calories_kcal": total_kcal,
        "burn": {
            "walk_mins": walk_mins,
            "jog_mins": jog_mins,
            "cycle_mins": cycle_mins,
        },
        "eco": {
            "co2e_kg": total_co2,
            "grade": grade,
            "greener_swap": greener_swap,
        },
        "note": "Approximate educational estimates only (average adult burn rate & typical food footprint).",
    }
