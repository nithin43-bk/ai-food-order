"""
Real Food Photo Resolver (Royalty-free Wikipedia / Wikimedia Commons public API).

- Zero API keys required, zero Swiggy/Zomato scraping.
- Caches verified photo URLs in backend/data/photo_cache.json for instant loads.
- Falls back cleanly to our crisp custom SVG dish artwork if offline or missing.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import requests

CACHE_FILE = Path(__file__).parent / "data" / "photo_cache.json"
_CACHE_LOCK = threading.Lock()
_MEM_CACHE: dict[str, str] = {}

HEADERS = {"User-Agent": "AI.ORDER-College-Project/1.0 (https://ai-food-order.onrender.com)"}

# Normalize dish names so Wikipedia finds exact real appetizing photos
WIKI_TITLE_HINTS: dict[str, str] = {
    "chicken biryani": "Biryani",
    "veg biryani": "Biryani",
    "egg biryani": "Biryani",
    "mutton biryani": "Biryani",
    "donne biryani": "Biryani",
    "masala dosa": "Masala_dosa",
    "mysore masala dosa": "Masala_dosa",
    "benne masala dosa": "Masala_dosa",
    "set dosa": "Dosa_(food)",
    "neer dosa": "Neer_dosa",
    "dosa": "Dosa_(food)",
    "idli": "Idli",
    "idli vada": "Idli",
    "rava idli": "Rava_idli",
    "thatte idli": "Idli",
    "medu vada": "Medu_vada",
    "maddur vada": "Maddur_vada",
    "vada": "Vada_(food)",
    "ragi mudde": "Ragi_mudde",
    "jolada rotti": "Jowar_roti",
    "akki rotti": "Akki_rotti",
    "ragi rotti": "Ragi_rotti",
    "bisi bele bath": "Bisi_Bele_Bath",
    "puliyogare": "Puliyogare",
    "vangi bath": "Vangi_bath",
    "khara bath": "Upma",
    "kesari bath": "Kesari_bath",
    "chow chow bath": "Upma",
    "mysore pak": "Mysore_pak",
    "dharwad peda": "Dharwad_peda",
    "holige": "Puran_poli",
    "obbattu": "Puran_poli",
    "mangalore buns": "Mangalore_buns",
    "kori rotti": "Kori_rotti",
    "coorg pandi curry": "Pandi_curry",
    "pandi curry": "Pandi_curry",
    "chakli": "Chakli",
    "pani puri": "Panipuri",
    "masala puri": "Masala_puri",
    "gobi manchurian": "Manchurian_(dish)",
    "paneer butter masala": "Paneer_butter_masala",
    "butter chicken": "Butter_chicken",
    "chole bhature": "Chole_bhature",
    "dal tadka": "Dal",
    "veg pulao": "Pilaf",
    "fried rice": "Fried_rice",
    "chicken fried rice": "Fried_rice",
    "veg fried rice": "Fried_rice",
    "noodles": "Chow_mein",
    "chicken noodles": "Chow_mein",
    "veg noodles": "Chow_mein",
    "pizza": "Pizza",
    "margherita pizza": "Pizza_Margherita",
    "pepperoni pizza": "Pepperoni",
    "farmhouse pizza": "Pizza",
    "burger": "Hamburger",
    "chicken burger": "Chicken_sandwich",
    "veg burger": "Veggie_burger",
    "cheese burger": "Cheeseburger",
    "sandwich": "Sandwich",
    "samosa": "Samosa",
    "momos": "Momo_(food)",
    "pasta": "Pasta",
    "shawarma": "Shawarma",
    "parotta": "Parotta",
    "paratha": "Paratha",
    "roti": "Roti",
    "naan": "Naan",
    "fish curry": "Fish_curry",
    "filter coffee": "Indian_filter_coffee",
    "cold coffee": "Iced_coffee",
    "masala chai": "Masala_chai",
    "ice cream": "Ice_cream",
    "brownie": "Chocolate_brownie",
    "milkshake": "Milkshake",
    "fresh lime soda": "Lemonade",
    "mango juice": "Mango_juice",
    "orange juice": "Orange_juice",
    "watermelon juice": "Watermelon_juice",
}


def _load_cache() -> dict[str, str]:
    global _MEM_CACHE
    if _MEM_CACHE:
        return _MEM_CACHE
    if CACHE_FILE.exists():
        try:
            data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                _MEM_CACHE = {str(k): str(v) for k, v in data.items() if v}
        except (OSError, json.JSONDecodeError):
            _MEM_CACHE = {}
    return _MEM_CACHE


def _save_cache(key: str, url: str) -> None:
    with _CACHE_LOCK:
        cache = _load_cache()
        cache[key] = url
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


def _wiki_thumb(title: str) -> Optional[str]:
    try:
        r = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title)}",
            headers=HEADERS,
            timeout=3.0,
        )
        if r.status_code == 200:
            data = r.json()
            thumb = (data.get("thumbnail") or {}).get("source")
            if thumb and thumb.startswith("https://"):
                return thumb
    except Exception:
        pass
    return None


def resolve_real_food_photo(dish_name: str, category: str = "") -> Optional[str]:
    """Return a cached real royalty-free food photograph URL, or None to use SVG fallback."""
    clean = (dish_name or "").strip().lower()
    if not clean:
        return None
    cache = _load_cache()
    if clean in cache:
        return cache[clean]

    # 1. Try curated Wikipedia dish hint first
    hint = WIKI_TITLE_HINTS.get(clean)
    if not hint:
        for k, v in WIKI_TITLE_HINTS.items():
            if k in clean or clean in k:
                hint = v
                break
    if hint:
        url = _wiki_thumb(hint)
        if url:
            _save_cache(clean, url)
            return url

    # 2. Direct dish title lookup on Wikipedia
    url = _wiki_thumb(dish_name.strip().replace(" ", "_"))
    if url:
        _save_cache(clean, url)
        return url

    # 3. Category-level food photo fallback
    if category:
        cat_url = _wiki_thumb(category.strip().replace(" ", "_"))
        if cat_url:
            _save_cache(clean, cat_url)
            return cat_url
    return None
