"""
Smart & unique food-app features:
  1. Mood / Time-aware "Surprise Me!" meal recommender (real open JSON items only).
  2. Budget-optimized 3-item Combo Builder (Main + Side/Snack + Drink/Dessert).
  3. Estimated nutrition info per serving (clearly labeled as approximate estimate).
"""

import random
from typing import Optional

from image_search import _attach_visual_and_desc
from pricing import calculate_price
from search import is_restaurant_open, load_restaurants

MAIN_CATEGORIES = {
    "Biryani", "Karnataka", "South Indian", "North Indian", "Chinese",
    "Italian", "Mexican", "Pizza", "Burgers", "Meals", "Rice", "Japanese", "Thai",
}
SIDE_CATEGORIES = {
    "Snacks", "Street Food", "Starter", "Sandwiches", "Rolls & Wraps",
    "Bakery", "Fast Food", "Seafood",
}
DRINK_DESSERT_CATEGORIES = {
    "Beverages", "Juices", "Milkshakes", "Tea & Coffee", "Soft Drinks",
    "Mocktails", "Desserts", "Cakes & Desserts", "Ice Cream",
}


def _collect_open_items(
    check_time: Optional[str] = None,
    veg_only: bool = False,
) -> list[dict]:
    items = []
    for r in load_restaurants():
        if not is_restaurant_open(r["open_time"], r["close_time"], check_time):
            continue
        for it in r["menu"]:
            if veg_only and not it["veg"]:
                continue
            built = {
                "restaurant_name": r["restaurant_name"],
                "app": r["app"],
                "location": r["location"],
                "item_name": it["item_name"],
                "category": it["category"],
                "veg": it["veg"],
                "price": it["price"],
                "delivery_fee": r["delivery_fee"],
                "tax_percent": r["tax_percent"],
                "discount": it["discount"],
                "rating": r["rating"],
                "num_ratings": r["num_ratings"],
                "delivery_time_mins": r["delivery_time_mins"],
                "opening_hours": r["opening_hours"],
                "description": it.get("description", ""),
            }
            priced = calculate_price(built, quantity=1)
            items.append(_attach_visual_and_desc(priced))
    return items


def get_surprise_pick(
    mood: str = "any",
    veg_only: bool = False,
    max_budget: Optional[float] = None,
    check_time: Optional[str] = None,
) -> dict:
    """Pick a fun, real open dish tailored to mood and optional budget."""
    all_open = _collect_open_items(check_time=check_time, veg_only=veg_only)
    if max_budget is not None:
        all_open = [it for it in all_open if it["total"] <= max_budget]

    mood_key = (mood or "any").strip().lower()
    pool = all_open
    reason = "Chef's top-rated random pick open right now!"

    if mood_key == "karnataka":
        sub = [it for it in all_open if it["category"] == "Karnataka"]
        if sub:
            pool = sub
            reason = "Authentic Karnataka specialty open right now!"
    elif mood_key == "budget":
        sub = [it for it in all_open if it["total"] <= 140]
        if sub:
            pool = sub
            reason = "Student-friendly budget pick under Rs.140!"
    elif mood_key == "spicy":
        sub = [
            it for it in all_open
            if any(w in it["item_name"].lower() for w in ("biryani", "chilli", "ghee roast", "mandakki", "sukka", "pandi", "spicy", "tandoori"))
        ]
        if sub:
            pool = sub
            reason = "Bold & spicy craving pick!"
    elif mood_key == "sweet":
        sub = [it for it in all_open if it["category"] in ("Desserts", "Cakes & Desserts", "Ice Cream")]
        if sub:
            pool = sub
            reason = "Sweet treat pick to lift your mood!"
    elif mood_key == "drink":
        sub = [it for it in all_open if it["category"] in ("Juices", "Milkshakes", "Tea & Coffee", "Mocktails", "Soft Drinks", "Beverages")]
        if sub:
            pool = sub
            reason = "Refreshing drink pick!"
    elif mood_key == "quick":
        sub = [it for it in all_open if it["delivery_time_mins"] <= 22]
        if sub:
            pool = sub
            reason = "Super-fast delivery pick (22 mins or less)!"

    if not pool:
        raise ValueError("No open items match your selected mood/budget right now.")

    pick = random.choice(pool)
    return {
        "mood": mood_key,
        "reason": reason,
        "pool_size": len(pool),
        "item": pick,
    }


def build_smart_combo(
    budget: float = 350.0,
    veg_only: bool = False,
    check_time: Optional[str] = None,
) -> dict:
    """
    Build a real 3-item meal combo (Main + Side/Snack + Drink/Dessert) from open
    Swiggy & Zomato menus strictly within budget when possible.
    """
    if budget < 50:
        raise ValueError("Combo budget must be at least Rs.50.")

    open_items = _collect_open_items(check_time=check_time, veg_only=veg_only)
    if not open_items:
        raise ValueError("No open menu items found right now.")

    # Use item price + proportional tax minus single-item bias for clean combo sorting
    def _effective_cost(it: dict) -> float:
        return float(it["total"])

    mains = sorted([it for it in open_items if it["category"] in MAIN_CATEGORIES], key=_effective_cost)
    sides = sorted([it for it in open_items if it["category"] in SIDE_CATEGORIES], key=_effective_cost)
    drinks = sorted([it for it in open_items if it["category"] in DRINK_DESSERT_CATEGORIES], key=_effective_cost)

    if not mains or not sides or not drinks:
        raise ValueError("Not enough open categories available to assemble a 3-item combo.")

    # Pick the highest-rated valid 3-item combo within budget (sample affordable slices for speed)
    best_combo = None
    best_score = -1.0
    m_slice = mains[:25]
    s_slice = sides[:20]
    d_slice = drinks[:20]

    for m in m_slice:
        for s in s_slice:
            if s["item_name"] == m["item_name"]:
                continue
            rem = budget - m["total"] - s["total"]
            if rem <= 0:
                continue
            for d in d_slice:
                if d["item_name"] in (m["item_name"], s["item_name"]):
                    continue
                total = round(m["total"] + s["total"] + d["total"], 2)
                if total <= budget:
                    # Prefer rich use of budget + high ratings + variety
                    rating_sum = m["rating"] + s["rating"] + d["rating"]
                    util = total / budget
                    score = rating_sum * 0.7 + util * 2.5
                    if score > best_score:
                        best_score = score
                        best_combo = [m, s, d]

    within_budget = True
    if not best_combo:
        # Fallback: cheapest 3-item combo so user gets honest closest option
        best_combo = [mains[0], sides[0], drinks[0]]
        within_budget = False

    combo_total = round(sum(it["total"] for it in best_combo), 2)
    combo_savings = round(sum(it["discount"] for it in best_combo), 2)

    return {
        "budget": budget,
        "veg_only": veg_only,
        "within_budget": within_budget,
        "total": combo_total,
        "total_discounts": combo_savings,
        "remaining_budget": round(max(0.0, budget - combo_total), 2),
        "roles": ["Main Course", "Side / Snack", "Drink / Dessert"],
        "items": best_combo,
    }


def estimate_nutrition(dish: str, category: str = "") -> dict:
    """
    Return clearly labeled APPROXIMATE nutritional estimates per typical serving
    for any dish (not lab-tested values).
    """
    d = (dish or "").strip().lower()
    c = (category or "").strip().lower()

    if any(w in d for w in ("ragi mudde", "ragi rotti", "jolada rotti", "sajje rotti", "akki rotti")):
        kcal, protein, carbs, fat, fiber, tag = 280, 9, 54, 4, 7, "Healthy"
    elif any(w in d for w in ("idli", "neer dosa", "appam", "puttu", "avalakki", "poha", "upma", "khara bath")):
        kcal, protein, carbs, fat, fiber, tag = 240, 7, 46, 3, 4, "Light & Balanced"
    elif any(w in d for w in ("biryani", "pulao", "pulav", "puliyogare", "vangi bath", "bisi bele bath", "fried rice")):
        is_meat = any(w in d for w in ("chicken", "mutton", "prawn", "egg", "donne"))
        kcal, protein, carbs, fat, fiber, tag = (490, 24, 58, 17, 4, "Filling") if is_meat else (410, 11, 62, 13, 6, "Balanced")
    elif any(w in d for w in ("pizza", "lasagna", "pasta", "garlic bread", "nachos", "quesadilla")):
        kcal, protein, carbs, fat, fiber, tag = 520, 18, 56, 24, 3, "Indulgent"
    elif any(w in d for w in ("burger", "sandwich", "roll", "wrap", "shawarma", "frankie", "tacos", "burrito")):
        kcal, protein, carbs, fat, fiber, tag = 390, 15, 42, 18, 4, "Filling"
    elif any(w in d for w in ("cake", "pastry", "brownie", "cheesecake", "tiramisu", "mysore pak", "holige", "peda", "kunda", "jalebi", "jamun", "kulfi", "ice cream", "donut", "waffle", "pancake")):
        kcal, protein, carbs, fat, fiber, tag = 340, 5, 46, 15, 2, "Sweet Treat"
    elif any(w in d for w in ("juice", "soda", "mojito", "cooler", "cola", "buttermilk", "tea", "chai", "coffee")):
        is_light = any(w in d for w in ("buttermilk", "lemon tea", "soda", "juice", "cooler", "mojito"))
        kcal, protein, carbs, fat, fiber, tag = (95, 2, 22, 1, 1, "Light Drink") if is_light else (160, 4, 24, 5, 0, "Refreshing")
    elif any(w in d for w in ("milkshake", "shake", "boba", "lassi", "falooda")):
        kcal, protein, carbs, fat, fiber, tag = 290, 8, 42, 10, 1, "Rich Drink"
    elif any(w in d for w in ("chicken", "mutton", "fish", "prawn", "pandi", "kori", "kabab", "tandoori", "wings", "lollipop")) or "seafood" in c:
        kcal, protein, carbs, fat, fiber, tag = 360, 29, 12, 22, 2, "High Protein"
    else:
        kcal, protein, carbs, fat, fiber, tag = 310, 10, 42, 11, 5, "Balanced"

    return {
        "dish": dish,
        "calories_kcal": kcal,
        "protein_g": protein,
        "carbs_g": carbs,
        "fat_g": fat,
        "fiber_g": fiber,
        "tag": tag,
        "note": "Approximate estimate per typical serving (not lab-measured).",
    }
