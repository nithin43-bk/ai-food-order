"""
Step 1: Load dummy Swiggy & Zomato JSON data and search menu items accurately.

Matching priority (so typing one dish NEVER returns a random unrelated dish):
  1. Exact item_name match (or exact match via learned_aliases.json)
  2. Exact synonym/keyword match (strictly same dish in another spelling/language)
  3. All query words appear in item_name / keywords
  4. Substring match inside item_name
  5. High-precision fuzzy match for genuine spelling typos (auto-learns only >= 0.85)

Only open restaurants are returned. Real dishes at closed restaurants are NEVER
overwritten by auto-learning.
"""

import json
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
SWIGGY_FILE = DATA_DIR / "swiggy_dummy.json"
ZOMATO_FILE = DATA_DIR / "zomato_dummy.json"
LEARNED_FILE = DATA_DIR / "learned_aliases.json"

# Generic words ignored as sole word-overlap matches so "ragi mudde" doesn't match "dal tadka"
GENERIC_WORDS = {
    "fry", "rice", "bath", "curry", "masala", "spicy", "hot", "cold",
    "veg", "non", "nonveg", "special", "dish", "food", "meal", "meals",
    "combo", "plate", "bowl", "roll", "box", "mix", "plain", "fresh",
    "sweet", "gravy", "sauce", "with", "and",
}


def load_learned_aliases() -> dict[str, str]:
    """Load persistently learned food name aliases (shared by all users)."""
    if not LEARNED_FILE.exists():
        return {}
    try:
        with open(LEARNED_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, dict):
                return {
                    str(k).strip().lower(): str(v).strip().lower()
                    for k, v in data.items()
                    if k and v
                }
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_learned_aliases(aliases: dict[str, str]) -> None:
    """Safely save learned aliases to disk as clean UTF-8 JSON."""
    LEARNED_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LEARNED_FILE, "w", encoding="utf-8") as file:
        json.dump(aliases, file, indent=2, ensure_ascii=False, sort_keys=True)


def get_all_menu_item_names() -> list[str]:
    """Return sorted unique dish names available across Swiggy & Zomato JSON files."""
    names = set()
    for restaurant in load_restaurants():
        for item in restaurant["menu"]:
            names.add(item["item_name"])
    return sorted(names)


def learn_alias(alias: str, target_dish: str) -> dict:
    """
    Save a new alias -> real JSON dish mapping so future searches (by any user)
    recognize it instantly. Rejects unknown target dishes and won't overwrite real dishes.
    """
    clean_alias = alias.strip().lower()
    clean_target = target_dish.strip().lower()
    if len(clean_alias) < 2:
        raise ValueError("Food name alias must be at least 2 characters.")

    valid_items = {name.lower(): name for name in get_all_menu_item_names()}
    if clean_alias in valid_items:
        raise ValueError(f"'{alias}' is already a real menu dish and cannot be overwritten.")
    if clean_target not in valid_items:
        raise ValueError(f"Target dish '{target_dish}' is not in the dummy Swiggy/Zomato menus.")

    aliases = load_learned_aliases()
    aliases[clean_alias] = clean_target
    _save_learned_aliases(aliases)
    return {
        "alias": clean_alias,
        "target_dish": valid_items[clean_target],
        "total_learned": len(aliases),
    }


def forget_alias(alias: str) -> bool:
    """Remove a learned alias (useful for tests or cleanup)."""
    clean_alias = alias.strip().lower()
    aliases = load_learned_aliases()
    if clean_alias in aliases:
        del aliases[clean_alias]
        _save_learned_aliases(aliases)
        return True
    return False


def load_restaurants() -> list[dict]:
    """Load restaurant data from both Swiggy and Zomato JSON files."""
    restaurants = []
    for file_path in (SWIGGY_FILE, ZOMATO_FILE):
        with open(file_path, "r", encoding="utf-8") as file:
            restaurants.extend(json.load(file))
    return restaurants


def _to_minutes(time_str: str) -> int:
    """Convert 'HH:MM' 24-hour string to minutes since midnight."""
    hour, minute = map(int, time_str.strip().split(":"))
    return hour * 60 + minute


def is_restaurant_open(open_time: str, close_time: str, check_time: str | None = None) -> bool:
    """
    Return True if the restaurant is open at check_time (defaults to current time).
    Handles overnight hours like 18:00 - 04:00 and Open 24 Hours.
    """
    if check_time:
        now_mins = _to_minutes(check_time)
    else:
        now = datetime.now()
        now_mins = now.hour * 60 + now.minute

    open_mins = _to_minutes(open_time)
    close_mins = _to_minutes(close_time)

    if open_mins == 0 and close_mins == 23 * 60 + 59:
        return True
    if open_mins < close_mins:
        return open_mins <= now_mins <= close_mins
    return now_mins >= open_mins or now_mins <= close_mins


def _build_result(restaurant: dict, item: dict) -> dict:
    """Combine restaurant info and menu item into one flat dictionary."""
    return {
        "restaurant_name": restaurant["restaurant_name"],
        "app": restaurant["app"],
        "location": restaurant["location"],
        "item_name": item["item_name"],
        "category": item["category"],
        "veg": item["veg"],
        "price": item["price"],
        "delivery_fee": restaurant["delivery_fee"],
        "tax_percent": restaurant["tax_percent"],
        "discount": item["discount"],
        "rating": restaurant["rating"],
        "num_ratings": restaurant["num_ratings"],
        "delivery_time_mins": restaurant["delivery_time_mins"],
        "opening_hours": restaurant["opening_hours"],
        "description": item.get("description", ""),
    }


def _similarity(query: str, text: str) -> float:
    """Compute a similarity score between 0 and 1."""
    return SequenceMatcher(None, query, text).ratio()


def search_food(
    query: str,
    veg_only: bool = False,
    check_time: str | None = None,
    auto_learn: bool = True,
) -> dict:
    """
    Search open restaurants for a dish using strict ranked matching so exact
    dishes never get polluted by unrelated items.
    """
    raw_query = query.strip().lower()
    if not raw_query:
        return {
            "exact_match": False,
            "results": [],
            "skipped_closed": 0,
            "resolved_query": raw_query,
            "learned_match": False,
            "auto_learned": False,
        }

    aliases = load_learned_aliases()
    learned_match = False
    clean_query = raw_query
    if raw_query in aliases:
        clean_query = aliases[raw_query]
        learned_match = True

    restaurants = load_restaurants()
    all_real_dishes = {item["item_name"].lower() for r in restaurants for item in r["menu"]}
    query_words = [w for w in clean_query.split() if len(w) >= 2]
    specific_query_words = [w for w in query_words if w not in GENERIC_WORDS and len(w) >= 3]

    tier1_exact_name = []      # item_name == clean_query
    tier2_exact_kw = []        # kw == clean_query
    tier3_all_words = []       # all query words appear in item_name or a keyword
    tier4_substring = []       # clean_query is substring of item_name
    close_matches = []         # (score, result)
    skipped_closed = 0

    for restaurant in restaurants:
        if not is_restaurant_open(restaurant["open_time"], restaurant["close_time"], check_time):
            skipped_closed += 1
            continue

        for item in restaurant["menu"]:
            if veg_only and not item["veg"]:
                continue

            item_name_lower = item["item_name"].lower()
            keywords = [k.lower() for k in item.get("keywords", [])]
            searchable_text = item_name_lower + " " + " ".join(keywords)
            searchable_words = searchable_text.split()
            result = _build_result(restaurant, item)

            # Tier 1: Exact dish name match
            if clean_query == item_name_lower:
                tier1_exact_name.append(result)
                continue

            # Tier 2: Exact keyword/synonym match
            if any(clean_query == kw for kw in keywords):
                tier2_exact_kw.append(result)
                continue

            # Tier 3: Every query word appears as a word or prefix inside item name / keywords
            if len(query_words) >= 2 and all(
                any(sw == qw or (len(qw) >= 4 and sw.startswith(qw)) for sw in searchable_words)
                for qw in query_words
            ):
                tier3_all_words.append(result)
                continue

            # Tier 4: Direct substring inside item_name (e.g., "biryani" -> "Chicken Biryani")
            if len(clean_query) >= 3 and clean_query in item_name_lower:
                tier4_substring.append(result)
                continue

            # Tier 5: Direct substring inside a keyword (only when clean_query is specific)
            if len(clean_query) >= 4 and any(clean_query in kw for kw in keywords):
                close_matches.append((0.80, result))
                continue

            # Tier 6: High-precision typo similarity or specific-word match
            best_score = max(
                [_similarity(clean_query, item_name_lower)]
                + [_similarity(clean_query, kw) for kw in keywords]
            )
            if specific_query_words and any(
                qw == sw or (len(qw) >= 4 and sw.startswith(qw))
                for qw in specific_query_words
                for sw in searchable_words
            ):
                best_score = max(best_score, 0.72)

            if best_score >= 0.68:
                close_matches.append((best_score, result))

    # Return the HIGHEST precision tier available — prevents wrong foods sneaking in!
    if tier1_exact_name:
        exact_results = tier1_exact_name + tier2_exact_kw
        return {
            "exact_match": True,
            "results": exact_results,
            "skipped_closed": skipped_closed,
            "resolved_query": clean_query,
            "learned_match": learned_match,
            "auto_learned": False,
        }

    if tier2_exact_kw:
        exact_results = tier2_exact_kw + tier4_substring
        return {
            "exact_match": True,
            "results": exact_results,
            "skipped_closed": skipped_closed,
            "resolved_query": clean_query,
            "learned_match": learned_match,
            "auto_learned": False,
        }

    if tier3_all_words:
        return {
            "exact_match": True,
            "results": tier3_all_words,
            "skipped_closed": skipped_closed,
            "resolved_query": clean_query,
            "learned_match": learned_match,
            "auto_learned": False,
        }

    if tier4_substring:
        return {
            "exact_match": True,
            "results": tier4_substring,
            "skipped_closed": skipped_closed,
            "resolved_query": clean_query,
            "learned_match": learned_match,
            "auto_learned": False,
        }

    # No exact match -> return ranked close alternatives (and only auto-learn genuine typos >= 0.85)
    close_matches.sort(key=lambda pair: (pair[0], pair[1]["rating"]), reverse=True)
    # Keep only the most relevant alternatives near the top match score
    if close_matches:
        top_score = close_matches[0][0]
        filtered = [item for score, item in close_matches if score >= max(0.68, top_score - 0.12)]
    else:
        filtered = []

    # Heavy phonetic spell-fix fallback (e.g. "chkn bryni" -> "Chicken Biryani", "paner butr masla" -> "Paneer Butter Masala")
    if not filtered:
        try:
            from smart_chat import smart_spellfix_dish
            fixed_dish = smart_spellfix_dish(raw_query)
            if fixed_dish and fixed_dish.lower() != clean_query:
                retry = search_food(fixed_dish, check_time=check_time, auto_learn=False)
                if retry.get("results"):
                    retry["spell_corrected_from"] = raw_query
                    retry["resolved_query"] = fixed_dish.lower()
                    return retry
        except Exception:
            pass

    auto_learned = False
    if auto_learn and close_matches:
        top_score, top_item = close_matches[0]
        if (
            top_score >= 0.85
            and raw_query not in aliases
            and raw_query not in all_real_dishes
        ):
            aliases[raw_query] = top_item["item_name"].lower()
            _save_learned_aliases(aliases)
            auto_learned = True

    return {
        "exact_match": False,
        "results": filtered[:8],
        "skipped_closed": skipped_closed,
        "resolved_query": clean_query,
        "learned_match": learned_match,
        "auto_learned": auto_learned,
    }


def print_results(query: str, response: dict) -> None:
    """Pretty-print search results in the terminal."""
    print(f"\nSearch: '{query}'")
    print(f"Closed restaurants skipped: {response['skipped_closed']}")

    results = response["results"]
    if not results:
        print("No matching items or close alternatives found right now.")
        return

    if not response["exact_match"]:
        print("Exact item not found. Showing close alternatives:")

    for idx, item in enumerate(results, start=1):
        veg_label = "VEG" if item["veg"] else "NON-VEG"
        print(
            f"{idx}. {item['item_name']} ({veg_label}) | {item['restaurant_name']} [{item['app']}]\n"
            f"   Price: Rs.{item['price']} | Discount: Rs.{item['discount']} | "
            f"Delivery Fee: Rs.{item['delivery_fee']} | Tax: {item['tax_percent']}%\n"
            f"   Rating: {item['rating']} ({item['num_ratings']} ratings) | "
            f"Time: {item['delivery_time_mins']} mins | Hours: {item['opening_hours']}"
        )


if __name__ == "__main__":
    print("=== AI Food Order - Search Test ===")
    user_query = input("Enter dish name (example: chicken biryani): ").strip()
    time_input = input("Enter test time HH:MM or press Enter for current time: ").strip()
    check_time = time_input if time_input else None

    search_response = search_food(user_query, check_time=check_time)
    print_results(user_query, search_response)
