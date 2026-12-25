"""
Step 2: Calculate exact total price from dummy JSON data and pick 4 options:
cheapest, best_rated, fastest, and best_value.

Formula:
    Total = (price * quantity) + delivery_fee + tax - discount
"""

from search import search_food


def calculate_price(item: dict, quantity: int = 1) -> dict:
    """Return a copy of the item with exact price breakdown added."""
    if quantity < 1:
        raise ValueError("Quantity must be at least 1.")

    subtotal = round(item["price"] * quantity, 2)
    tax = round(subtotal * item["tax_percent"] / 100, 2)
    delivery_fee = round(item["delivery_fee"], 2)
    discount = round(item["discount"], 2)
    total = round(max(0.0, subtotal + delivery_fee + tax - discount), 2)

    result = dict(item)
    result.update(
        {
            "quantity": quantity,
            "subtotal": subtotal,
            "tax": tax,
            "total": total,
        }
    )
    return result


def _normalize_low_better(value: float, low: float, high: float) -> float:
    """Convert a value where smaller is better (price, time) to 0..1 score."""
    if high == low:
        return 1.0
    return (high - value) / (high - low)


def _normalize_high_better(value: float, low: float, high: float) -> float:
    """Convert a value where larger is better (rating) to 0..1 score."""
    if high == low:
        return 1.0
    return (value - low) / (high - low)


def pick_four_options(priced_items: list[dict]) -> dict:
    """
    Pick cheapest, best_rated, fastest, and best_value from a list of priced items.
    If user location matches a restaurant area (is_nearby=True), give a small
    tie-break preference in best_value without changing any real price/rating.
    """
    if not priced_items:
        return {}

    cheapest = min(
        priced_items,
        key=lambda x: (x["total"], not x.get("is_nearby", False), -x["rating"], x["delivery_time_mins"]),
    )
    best_rated = max(
        priced_items,
        key=lambda x: (x["rating"], x["num_ratings"], x.get("is_nearby", False), -x["total"]),
    )
    fastest = min(
        priced_items,
        key=lambda x: (x["delivery_time_mins"], not x.get("is_nearby", False), -x["rating"], x["total"]),
    )

    # Calculate transparent Best Value score:
    # 45% price + 35% rating + 20% delivery speed (+0.05 bonus if same area)
    totals = [x["total"] for x in priced_items]
    ratings = [x["rating"] for x in priced_items]
    times = [x["delivery_time_mins"] for x in priced_items]

    scored = []
    for item in priced_items:
        price_score = _normalize_low_better(item["total"], min(totals), max(totals))
        rating_score = _normalize_high_better(item["rating"], min(ratings), max(ratings))
        speed_score = _normalize_low_better(item["delivery_time_mins"], min(times), max(times))
        nearby_bonus = 0.05 if item.get("is_nearby", False) else 0.0
        value_score = round(
            min(1.0, (0.45 * price_score) + (0.35 * rating_score) + (0.20 * speed_score) + nearby_bonus),
            3,
        )

        item_with_score = dict(item)
        item_with_score["value_score"] = value_score
        scored.append(item_with_score)

    best_value = max(
        scored,
        key=lambda x: (x["value_score"], x["rating"], -x["total"]),
    )

    return {
        "cheapest": cheapest,
        "best_rated": best_rated,
        "fastest": fastest,
        "best_value": best_value,
    }


def _matches_location(restaurant_location: str, user_location: str | None) -> bool:
    """Return True if the restaurant area appears inside the user's location text."""
    if not user_location:
        return False
    rl = restaurant_location.strip().lower()
    ul = user_location.strip().lower()
    return bool(rl and ul and (rl in ul or ul in rl))


def compare_food_options(
    query: str,
    quantity: int = 1,
    budget: float | None = None,
    veg_only: bool = False,
    check_time: str | None = None,
    user_location: str | None = None,
) -> dict:
    """
    Search open restaurants across both Swiggy and Zomato, calculate total prices,
    tag nearby restaurants for user_location, apply optional budget, and return
    the 4 best options plus full platform counts and all compared options.
    """
    search_res = search_food(query, veg_only=veg_only, check_time=check_time)
    raw_items = search_res["results"]

    if not raw_items:
        return {
            "query": query,
            "quantity": quantity,
            "budget": budget,
            "user_location": user_location,
            "exact_match": False,
            "resolved_query": search_res.get("resolved_query", query),
            "learned_match": search_res.get("learned_match", False),
            "auto_learned": search_res.get("auto_learned", False),
            "budget_met": False,
            "skipped_closed": search_res["skipped_closed"],
            "total_matches": 0,
            "platform_counts": {"Swiggy": 0, "Zomato": 0},
            "options": {},
            "all_options": [],
            "alternatives": [],
        }

    priced_items = []
    for item in raw_items:
        priced = calculate_price(item, quantity)
        priced["is_nearby"] = _matches_location(priced.get("location", ""), user_location)
        priced_items.append(priced)

    # Sort nearby restaurants first when prices are close, overall by total
    priced_items.sort(key=lambda x: (not x["is_nearby"], x["total"]))

    if budget is not None:
        in_budget = [item for item in priced_items if item["total"] <= budget]
        if in_budget:
            candidates = in_budget
            budget_met = True
        else:
            # No option fits budget -> show closest priced alternatives
            candidates = sorted(priced_items, key=lambda x: x["total"])[:6]
            budget_met = False
    else:
        candidates = priced_items
        budget_met = True

    platform_counts = {
        "Swiggy": sum(1 for item in candidates if item["app"] == "Swiggy"),
        "Zomato": sum(1 for item in candidates if item["app"] == "Zomato"),
    }

    options = pick_four_options(candidates)

    return {
        "query": query,
        "quantity": quantity,
        "budget": budget,
        "user_location": user_location,
        "exact_match": search_res["exact_match"],
        "resolved_query": search_res.get("resolved_query", query),
        "learned_match": search_res.get("learned_match", False),
        "auto_learned": search_res.get("auto_learned", False),
        "budget_met": budget_met,
        "skipped_closed": search_res["skipped_closed"],
        "total_matches": len(candidates),
        "platform_counts": platform_counts,
        "options": options,
        "all_options": candidates,
        "alternatives": priced_items if not budget_met else [],
    }


def print_comparison(result: dict) -> None:
    """Pretty-print the 4 ranked options with full price breakdown."""
    print(f"\nDish: '{result['query']}' | Quantity: {result['quantity']} | Budget: {result['budget']}")
    print(f"Closed restaurants skipped: {result['skipped_closed']}")

    if not result["options"]:
        print("No matching items or close alternatives found right now.")
        return

    if not result["exact_match"]:
        print("NOTE: Exact dish not found. Showing close alternatives.")

    if result["budget"] is not None and not result["budget_met"]:
        print(
            f"NOTE: Nothing fits within Rs.{result['budget']}. "
            "Showing the closest available options above budget."
        )

    labels = [
        ("cheapest", "CHEAPEST"),
        ("best_rated", "BEST RATED"),
        ("fastest", "FASTEST"),
        ("best_value", "BEST VALUE"),
    ]

    for key, label in labels:
        item = result["options"][key]
        extra = f" | Value Score: {item['value_score']}" if "value_score" in item else ""
        print(
            f"\n[{label}]{extra}\n"
            f"  {item['item_name']} | {item['restaurant_name']} [{item['app']}]\n"
            f"  Price: Rs.{item['price']} x {item['quantity']} = Rs.{item['subtotal']}\n"
            f"  + Delivery Fee: Rs.{item['delivery_fee']} | + Tax ({item['tax_percent']}%): Rs.{item['tax']} "
            f"| - Discount: Rs.{item['discount']}\n"
            f"  TOTAL: Rs.{item['total']}\n"
            f"  Rating: {item['rating']} ({item['num_ratings']} ratings) | "
            f"Delivery: {item['delivery_time_mins']} mins | Hours: {item['opening_hours']}"
        )


if __name__ == "__main__":
    print("=== AI Food Order - Step 2 Price Comparison ===")
    dish = input("Enter dish name (example: chicken biryani): ").strip()
    qty_str = input("Enter quantity (default 1): ").strip()
    budget_str = input("Enter max budget in Rs (press Enter for no limit): ").strip()
    time_str = input("Enter test time HH:MM (press Enter for current time): ").strip()

    qty = int(qty_str) if qty_str else 1
    budget_val = float(budget_str) if budget_str else None
    check_time = time_str if time_str else None

    comparison = compare_food_options(dish, quantity=qty, budget=budget_val, check_time=check_time)
    print_comparison(comparison)
