"""
AI Food Digital Twin Engine.

Creates a live virtual replica ("Digital Twin") of:
  1. The customer's food profile (veg/non-veg, spice, budget, daily calorie goal,
     favorite cuisines, orders/favorites/cart history).
  2. A "What-If" Meal Simulator comparing any dish before ordering against
     real open menu alternatives ("Better Twin Swap") on cost, calories, burn
     time, and CO2e eco footprint.

Honesty rules:
  - Menu prices, discounts, ratings, and availability come 100% from the real
    dummy Swiggy & Zomato JSON files.
  - Calorie, macro, burn-time, and CO2e values are explicitly marked as
    approximate educational estimates.
"""

from __future__ import annotations

from typing import Optional

from image_search import _attach_visual_and_desc
from mealtwin import get_meal_impact
from pricing import calculate_price
from search import _build_result, is_restaurant_open, load_restaurants, search_food
from smart_features import estimate_nutrition

SPICY_KEYWORDS = ("biryani", "chilli", "masala", "spicy", "mandakki", "ghee roast", "pandi", "manchurian", "pepper", "curry", "tikka", "schezwan", "65")
SWEET_KEYWORDS = ("pak", "peda", "kunda", "holige", "obbattu", "chiroti", "karanji", "payasa", "laddu", "cake", "ice cream", "shake", "buns", "kesari", "sweet", "jamun", "brownie")


def _dish_spice(name: str, category: str = "") -> str:
    txt = f"{name} {category}".lower()
    if any(k in txt for k in SPICY_KEYWORDS):
        return "spicy"
    if any(k in txt for k in SWEET_KEYWORDS) or category.lower() in ("ice cream", "cakes & desserts", "milkshakes", "juices", "mocktails", "bakery"):
        return "mild"
    return "medium"


def _open_priced_items(check_time: Optional[str] = None, veg_only: bool = False) -> list[dict]:
    items: list[dict] = []
    for rest in load_restaurants():
        if not is_restaurant_open(rest["open_time"], rest["close_time"], check_time):
            continue
        for item in rest["menu"]:
            if veg_only and not item.get("veg", False):
                continue
            built = _build_result(rest, item)
            built["veg"] = bool(item.get("veg", False))
            built["category"] = item.get("category", "General")
            priced = _attach_visual_and_desc(calculate_price(built, 1))
            items.append(priced)
    return items


def _twin_score(item: dict, veg_pref: str, spice_pref: str, budget_max: float, daily_kcal: int, fav_cuisines: list[str]) -> tuple[float, list[str]]:
    """Score a single real open dish (0–100) against the user's Digital Twin."""
    score = 52.0
    reasons: list[str] = []

    if veg_pref == "veg":
        if item.get("veg"):
            score += 12
            reasons.append("Matches Veg Twin")
        else:
            score -= 35
    elif veg_pref == "nonveg" and not item.get("veg"):
        score += 10
        reasons.append("Matches Non-Veg Pref")

    cat = str(item.get("category", "")).lower()
    if any(c.lower() in cat or cat in c.lower() for c in fav_cuisines if c.strip()):
        score += 14
        reasons.append(f"Fav Cuisine ({item.get('category', 'Local')})")

    d_spice = _dish_spice(item["item_name"], cat)
    if d_spice == spice_pref:
        score += 10
        reasons.append(f"{spice_pref.title()} Spice Match")

    total = float(item["total"])
    if total <= budget_max:
        score += 12
        reasons.append(f"Fits ≤₹{int(budget_max)}")
    else:
        score -= min(22.0, (total - budget_max) / max(budget_max, 1) * 35.0)

    nut = estimate_nutrition(item["item_name"], category=cat)
    meal_target = max(350, daily_kcal * 0.35)
    if nut["calories_kcal"] <= meal_target:
        score += 8
        reasons.append(f"~{nut['calories_kcal']} kcal (On Target)")
    elif nut["calories_kcal"] > meal_target * 1.45:
        score -= 10

    imp = get_meal_impact(item["item_name"], quantity=1, veg=item.get("veg"), category=cat)
    if imp["eco"]["grade"].startswith("A"):
        score += 8
        reasons.append(f"Eco Grade {imp['eco']['grade']}")

    return round(max(10.0, min(99.0, score)), 1), reasons[:3]


def build_food_digital_twin(
    veg_preference: str = "any",
    spice_level: str = "medium",
    budget_max: float = 250.0,
    daily_calorie_goal: int = 2000,
    favorite_cuisines: Optional[list[str]] = None,
    history_items: Optional[list[dict]] = None,
    check_time: Optional[str] = None,
) -> dict:
    """Build the customer's AI Food Digital Twin + top 5 compatible real open dishes."""
    veg_pref = veg_preference if veg_preference in ("any", "veg", "nonveg") else "any"
    spice_pref = spice_level if spice_level in ("mild", "medium", "spicy") else "medium"
    budget_max = max(50.0, float(budget_max or 250.0))
    daily_kcal = max(1200, min(4500, int(daily_calorie_goal or 2000)))
    favs = [c.strip() for c in (favorite_cuisines or ["Karnataka", "South Indian", "Biryani"]) if c.strip()]
    hist = list(history_items or [])

    # Learn actual behavior signals from history/cart/favorites when available
    hist_kcal = 0.0
    hist_eco = 0.0
    hist_disc = 0.0
    hist_veg_count = 0
    for h in hist:
        name = h.get("item_name") or h.get("name") or ""
        if not name:
            continue
        cat = str(h.get("category", ""))
        nut = estimate_nutrition(name, category=cat)
        imp = get_meal_impact(name, quantity=int(h.get("quantity") or 1), veg=h.get("veg"), category=cat)
        hist_kcal += nut["calories_kcal"]
        hist_eco += imp["eco"]["co2e_kg"]
        hist_disc += float(h.get("discount") or 0)
        if h.get("veg"):
            hist_veg_count += 1

    n_hist = max(1, len([h for h in hist if (h.get("item_name") or h.get("name"))]))
    avg_hist_kcal = round(hist_kcal / n_hist) if hist else 420
    avg_hist_eco = round(hist_eco / n_hist, 2) if hist else 0.65
    eco_score = max(25, min(98, int(round(100 - avg_hist_eco * 28))))
    health_score = max(30, min(98, int(round(100 - max(0, avg_hist_kcal - daily_kcal * 0.32) / 10))))
    savings_score = max(40, min(98, int(round(62 + (hist_disc / n_hist) * 1.1))))

    if veg_pref == "veg" and eco_score >= 78:
        persona = "Eco-Smart Plant Twin"
        summary = "Your Digital Twin prefers clean, sustainable vegetarian meals with strong value."
    elif "karnataka" in " ".join(favs).lower() and budget_max <= 220:
        persona = "Karnataka Value Twin"
        summary = "Your Digital Twin loves authentic local Karnataka dishes at student-friendly prices."
    elif spice_pref == "spicy":
        persona = "Spice-First Foodie Twin"
        summary = "Your Digital Twin gravitates toward bold, spiced signature dishes balanced against calories."
    elif daily_kcal <= 1800:
        persona = "Calorie-Conscious Twin"
        summary = "Your Digital Twin optimizes every meal to stay comfortably inside your daily calorie target."
    else:
        persona = "Balanced AI Foodie Twin"
        summary = "Your Digital Twin balances taste, budget, calories, and eco footprint across Swiggy & Zomato."

    open_items = _open_priced_items(check_time=check_time, veg_only=(veg_pref == "veg"))
    scored = []
    seen = set()
    for it in open_items:
        sc, reasons = _twin_score(it, veg_pref, spice_pref, budget_max, daily_kcal, favs)
        key = it["item_name"].lower()
        if key in seen:
            continue
        seen.add(key)
        nut = estimate_nutrition(it["item_name"], category=it.get("category", ""))
        imp = get_meal_impact(it["item_name"], quantity=1, veg=it.get("veg"), category=it.get("category", ""))
        scored.append({
            **it,
            "twin_score": sc,
            "twin_reasons": reasons,
            "calories_kcal": nut["calories_kcal"],
            "protein_g": nut["protein_g"],
            "eco_grade": imp["eco"]["grade"],
            "co2e_kg": imp["eco"]["co2e_kg"],
        })
    scored.sort(key=lambda x: (-x["twin_score"], x["total"]))

    return {
        "persona": persona,
        "summary": summary,
        "profile": {
            "veg_preference": veg_pref,
            "spice_level": spice_pref,
            "budget_max": budget_max,
            "daily_calorie_goal": daily_kcal,
            "favorite_cuisines": favs,
        },
        "metrics": {
            "history_analyzed": len(hist),
            "avg_meal_kcal": avg_hist_kcal,
            "avg_meal_co2e_kg": avg_hist_eco,
            "health_balance_score": health_score,
            "eco_score": eco_score,
            "budget_efficiency_score": savings_score,
            "veg_share_pct": round((hist_veg_count * 100) / len(hist)) if hist else (100 if veg_pref == "veg" else 65),
        },
        "top_matches": scored[:5],
        "note": "Digital Twin prices & availability are exact dummy JSON data. Nutrition, kcal & CO₂e are approximate educational estimates.",
    }


def simulate_meal_twin(
    dish: str,
    quantity: int = 1,
    veg_preference: str = "any",
    spice_level: str = "medium",
    budget_max: float = 250.0,
    daily_calorie_goal: int = 2000,
    favorite_cuisines: Optional[list[str]] = None,
    check_time: Optional[str] = None,
) -> dict:
    """
    "What-If" Digital Twin Meal Simulator.
    Simulates ordering `quantity x dish` right now and finds a real Better Twin Swap
    that improves budget, calories, or eco CO2e footprint.
    """
    clean_dish = (dish or "Chicken Biryani").strip()
    qty = max(1, min(10, int(quantity or 1)))
    daily_kcal = max(1200, min(4500, int(daily_calorie_goal or 2000)))
    budget_max = max(50.0, float(budget_max or 250.0))
    favs = favorite_cuisines or ["Karnataka", "South Indian", "Biryani"]

    search_res = search_food(clean_dish, check_time=check_time)
    matches = search_res.get("results", [])
    if not matches:
        return {"found": False, "message": f"No open restaurant currently serves '{clean_dish}'."}

    priced_opts = [_attach_visual_and_desc(calculate_price(m, qty)) for m in matches]
    priced_opts.sort(key=lambda x: (x["total"], -x["rating"]))
    selected = priced_opts[0]

    nut = estimate_nutrition(selected["item_name"], category=selected.get("category", ""))
    total_kcal = int(nut["calories_kcal"] * qty)
    imp = get_meal_impact(selected["item_name"], quantity=qty, veg=selected.get("veg"), category=selected.get("category", ""))
    sc, reasons = _twin_score(selected, veg_preference, spice_level, budget_max, daily_kcal, favs)

    budget_delta = round(budget_max - selected["total"], 2)
    kcal_pct = round((total_kcal * 100.0) / daily_kcal, 1)

    sim_current = {
        **selected,
        "twin_score": sc,
        "twin_reasons": reasons,
        "nutrition": {
            "calories_kcal": total_kcal,
            "protein_g": round(nut["protein_g"] * qty, 1),
            "carbs_g": round(nut["carbs_g"] * qty, 1),
            "fat_g": round(nut["fat_g"] * qty, 1),
            "daily_goal_pct": kcal_pct,
        },
        "burn": imp["burn"],
        "eco": imp["eco"],
        "budget_delta": budget_delta,
        "fits_budget": budget_delta >= 0,
    }

    # Find a genuinely better real open alternative ("Better Twin Swap")
    # Avoid swapping a main dish for a drink, ice cream, or dessert.
    non_meal_cats = {
        "beverages", "drinks", "tea & coffee", "soft drinks", "mocktails", "juices",
        "milkshakes", "ice cream", "cakes & desserts", "desserts", "sweets", "bakery",
        "snacks", "sides", "accompaniments", "chutney",
    }
    sel_cat = str(selected.get("category", "")).lower()
    sel_is_meal = sel_cat not in non_meal_cats

    swap = None
    open_pool = _open_priced_items(check_time=check_time, veg_only=(veg_preference == "veg"))
    best_gain = -1.0
    for cand in open_pool:
        if cand["item_name"].lower() == selected["item_name"].lower():
            continue
        if sel_is_meal and str(cand.get("category", "")).lower() in non_meal_cats:
            continue
        c_priced = _attach_visual_and_desc(calculate_price(cand, qty))
        c_nut = estimate_nutrition(c_priced["item_name"], category=c_priced.get("category", ""))
        c_kcal = int(c_nut["calories_kcal"] * qty)
        c_imp = get_meal_impact(c_priced["item_name"], quantity=qty, veg=c_priced.get("veg"), category=c_priced.get("category", ""))
        c_sc, c_reasons = _twin_score(c_priced, veg_preference, spice_level, budget_max, daily_kcal, favs)

        save_money = round(selected["total"] - c_priced["total"], 2)
        save_kcal = total_kcal - c_kcal
        save_co2 = round(imp["eco"]["co2e_kg"] - c_imp["eco"]["co2e_kg"], 2)
        if save_money <= 0 and save_kcal <= 30 and save_co2 <= 0.2:
            continue
        gain = max(0, save_money) * 0.4 + max(0, save_kcal) * 0.08 + max(0, save_co2) * 18 + (c_sc - sc) * 0.5
        if gain > best_gain:
            best_gain = gain
            swap = {
                **c_priced,
                "twin_score": c_sc,
                "twin_reasons": c_reasons,
                "nutrition": {
                    "calories_kcal": c_kcal,
                    "protein_g": round(c_nut["protein_g"] * qty, 1),
                    "daily_goal_pct": round((c_kcal * 100.0) / daily_kcal, 1),
                },
                "burn": c_imp["burn"],
                "eco": c_imp["eco"],
                "savings": {
                    "money_saved": max(0.0, save_money),
                    "kcal_saved": max(0, save_kcal),
                    "co2e_saved_kg": max(0.0, save_co2),
                },
            }

    return {
        "found": True,
        "current": sim_current,
        "better_swap": swap,
        "note": "Exact JSON menu prices & discounts. Calories, burn minutes & CO₂e are approximate educational simulations.",
    }
