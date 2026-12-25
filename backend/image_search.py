"""
Image-Based Food Search & Availability Checker.

Workflow:
  1. Validates uploaded image(s) (type & size <= 10 MB).
  2. Identifies one or multiple food items using real AI Vision:
     - OpenAI ChatGPT Vision (if OPENAI_API_KEY is configured)
     - Gemini Vision (if GEMINI_API_KEY is configured)
     - Honest filename fallback ONLY if no AI API key is configured
       (never invents or fakes food detection!).
  3. Checks each detected item separately against the real Swiggy & Zomato
     dummy JSON menus (closed restaurants skipped; zero invented prices).
  4. Returns exact availability, real price breakdown, food description,
     matching dish artwork URL, and real available alternatives when unavailable.
"""

import base64
import json
import os
import re
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import requests
from dotenv import load_dotenv

from pricing import compare_food_options
from search import get_all_menu_item_names, load_restaurants, search_food

ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB per image

VISION_PROMPT = """
You are a food-recognition assistant for a food ordering app.
Look carefully at the uploaded image and list ALL distinct visible food or drink items.

Return ONLY valid JSON with this exact format:
{
  "is_food_image": boolean,
  "detected_items": [
    {
      "name": "simple English dish name (e.g. chicken biryani, masala dosa, pizza, ragi mudde, gulab jamun, filter coffee)",
      "confidence": "high" | "medium" | "low"
    }
  ],
  "notes": "brief one-sentence description of what is visible in the image"
}

Rules:
- List every distinct dish/drink clearly visible (up to 6 items).
- Use common Indian/Karnataka/English dish names when applicable.
- If the image does NOT contain food or drink, set "is_food_image": false and "detected_items": [].
- Do NOT invent prices, discounts, or restaurant names.
- Return raw JSON only (no markdown fences).
"""

# Honest category-based descriptions (built strictly from real JSON metadata)
CATEGORY_NOTES = {
    "Biryani": "Aromatic layered rice cooked with whole spices and masala.",
    "Karnataka": "Authentic Karnataka specialty prepared with traditional regional spices.",
    "South Indian": "Classic South Indian dish freshly prepared to order.",
    "North Indian": "Rich North Indian favorite with aromatic gravy and spices.",
    "Chinese": "Wok-tossed Indo-Chinese dish bursting with savory flavor.",
    "Fast Food": "Freshly made quick bite ideal for lunch, dinner, or late-night cravings.",
    "Italian": "Italian-style comfort dish prepared with savory herbs and cheese.",
    "Mexican": "Zesty Mexican-style bite packed with bold seasonings.",
    "Japanese": "Japanese-inspired specialty served fresh.",
    "Thai": "Fragrant Thai-inspired dish with balanced sweet and spicy notes.",
    "Middle Eastern": "Flavorful Middle Eastern favorite with herbs and savory dips.",
    "Snacks": "Crispy, tasty snack great with evening tea or coffee.",
    "Meals": "Wholesome, filling meal plate.",
    "Rice": "Comforting flavored rice dish cooked fresh.",
    "Starter": "Flavorful starter great for sharing or pairing with mains.",
    "Seafood": "Coastal-style spiced seafood specialty.",
    "Breakfast": "Freshly prepared breakfast favorite.",
    "Desserts": "Sweet dessert treat to finish your meal.",
    "Beverages": "Refreshing beverage prepared fresh.",
    "Pizza": "Oven-baked pizza with melted cheese and savory toppings.",
    "Burgers": "Freshly assembled burger served in a toasted bun.",
    "Sandwiches": "Toasted sandwich packed with flavorful fillings.",
    "Rolls & Wraps": "Soft flatbread rolled around spicy, savory fillings.",
    "Street Food": "Popular Indian street-style snack bursting with tangy chutneys.",
    "Bakery": "Freshly baked savory puff, bun, or flaky pastry.",
    "Cakes & Desserts": "Indulgent freshly baked cake, pastry, or sweet dessert.",
    "Ice Cream": "Rich, chilled ice cream or frozen treat.",
    "Juices": "Freshly pressed fruit juice served chilled.",
    "Milkshakes": "Thick, creamy milkshake blended to order.",
    "Tea & Coffee": "Freshly brewed aromatic tea or coffee.",
    "Soft Drinks": "Chilled fizzy refreshment to pair with any meal.",
    "Mocktails": "Sparkling non-alcoholic cooler muddled with fresh mint and citrus.",
}

# Category visual styles for reliable crisp SVG dish artwork (never breaks/404s)
CATEGORY_VISUALS = {
    "Biryani": ("#f59e0b", "#b45309", "🍛"),
    "Karnataka": ("#ea580c", "#9a3412", "🍲"),
    "South Indian": ("#f97316", "#c2410c", "🥞"),
    "North Indian": ("#dc2626", "#991b1b", "🥘"),
    "Chinese": ("#ef4444", "#7f1d1d", "🍜"),
    "Fast Food": ("#eab308", "#a16207", "🍟"),
    "Italian": ("#e11d48", "#881337", "🍝"),
    "Mexican": ("#65a30d", "#3f6212", "🌮"),
    "Japanese": ("#ec4899", "#9d174d", "🍣"),
    "Thai": ("#10b981", "#065f46", "🍲"),
    "Middle Eastern": ("#d97706", "#78350f", "🌯"),
    "Snacks": ("#f59e0b", "#92400e", "🥟"),
    "Meals": ("#16a34a", "#14532d", "🍱"),
    "Rice": ("#facc15", "#a16207", "🍚"),
    "Starter": ("#f97316", "#9a3412", "🍗"),
    "Seafood": ("#0284c7", "#0c4a6e", "🐟"),
    "Breakfast": ("#fb923c", "#c2410c", "🍳"),
    "Desserts": ("#ec4899", "#831843", "🍮"),
    "Beverages": ("#06b6d4", "#155e75", "🥤"),
    "Pizza": ("#dc2626", "#9a3412", "🍕"),
    "Burgers": ("#d97706", "#78350f", "🍔"),
    "Sandwiches": ("#ca8a04", "#713f12", "🥪"),
    "Rolls & Wraps": ("#ea580c", "#7c2d12", "🌯"),
    "Street Food": ("#f97316", "#9a3412", "🥙"),
    "Bakery": ("#b45309", "#78350f", "🥐"),
    "Cakes & Desserts": ("#db2777", "#831843", "🍰"),
    "Ice Cream": ("#0ea5e9", "#0369a1", "🍨"),
    "Juices": ("#22c55e", "#15803d", "🧃"),
    "Milkshakes": ("#a855f7", "#6b21a8", "🥛"),
    "Tea & Coffee": ("#92400e", "#451a03", "☕"),
    "Soft Drinks": ("#2563eb", "#1e3a8a", "🥤"),
    "Mocktails": ("#14b8a6", "#115e59", "🍹"),
}


def build_dish_image_svg(dish_name: str, category: str = "Karnataka") -> str:
    """Generate a crisp, reliable SVG thumbnail for a real menu dish."""
    c1, c2, emoji = CATEGORY_VISUALS.get(category, ("#f59e0b", "#ea580c", "🍽"))
    safe_name = (
        dish_name.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    if len(safe_name) > 22:
        safe_name = safe_name[:20] + "…"
    safe_cat = category.replace("&", "&amp;")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200" width="320" height="200">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c2}"/>
    </linearGradient>
  </defs>
  <rect width="320" height="200" rx="20" fill="url(#g)"/>
  <circle cx="270" cy="40" r="65" fill="rgba(255,255,255,0.12)"/>
  <circle cx="50" cy="175" r="70" fill="rgba(0,0,0,0.12)"/>
  <text x="160" y="96" font-size="68" text-anchor="middle" dominant-baseline="middle">{emoji}</text>
  <text x="160" y="154" font-family="Segoe UI, Arial, sans-serif" font-size="20" font-weight="700" fill="#ffffff" text-anchor="middle">{safe_name}</text>
  <text x="160" y="177" font-family="Segoe UI, Arial, sans-serif" font-size="12" font-weight="600" fill="rgba(255,255,255,0.85)" text-anchor="middle">{safe_cat}</text>
</svg>"""


def _build_description(item: dict) -> str:
    """Build an honest description using real item metadata from JSON."""
    custom_desc = (item.get("description") or "").strip()
    if custom_desc:
        return custom_desc
    veg_txt = "Vegetarian" if item.get("veg") else "Non-vegetarian"
    cat = item.get("category", "Food")
    base = CATEGORY_NOTES.get(cat, "Freshly prepared dish.")
    return f"{veg_txt} • {base} Available from {item['restaurant_name']} ({item['location']})."


def _attach_visual_and_desc(item: dict) -> dict:
    """Add honest description and dish thumbnail URL to an item dict."""
    enriched = dict(item)
    enriched["description"] = _build_description(item)
    enriched["image_url"] = (
        f"/dish-image?name={quote(item['item_name'])}&category={quote(item.get('category', 'Karnataka'))}"
    )
    return enriched


def _try_openai_vision(img_bytes: bytes, mime_type: str) -> Optional[dict]:
    """Identify food items in an image using OpenAI ChatGPT Vision."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    b64 = base64.b64encode(img_bytes).decode("ascii")
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VISION_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                        },
                    ],
                }
            ],
        },
        timeout=30,
    )
    resp.raise_for_status()
    raw = resp.json()["choices"][0]["message"]["content"]
    parsed = json.loads((raw or "").strip())
    parsed["vision_provider"] = "chatgpt_vision"
    return parsed


def _try_gemini_vision(img_bytes: bytes, mime_type: str) -> Optional[dict]:
    """Identify food items in an image using Gemini Vision."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return None
    from google import genai
    from google.genai import types

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=[
            types.Part.from_bytes(data=img_bytes, mime_type=mime_type),
            VISION_PROMPT,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )
    raw = (response.text or "").strip()
    parsed = json.loads(raw)
    parsed["vision_provider"] = "gemini_vision"
    return parsed


def _filename_fallback(filename: str) -> dict:
    """
    Honest fallback when neither OPENAI_API_KEY nor GEMINI_API_KEY is configured.
    Extracts food name ONLY if the uploaded filename explicitly names a real dish
    (e.g. 'chicken_biryani_and_pizza.jpg'). Never guesses generic names like 'IMG_1234.jpg'.
    """
    stem = Path(filename or "").stem.lower()
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", stem).strip()
    # Ignore pure camera filenames like IMG 20261225, photo 1, screenshot 123
    tokens = [
        t for t in cleaned.split()
        if len(t) >= 3 and not t.isdigit() and t not in {
            "img", "image", "photo", "pic", "picture", "screenshot", "whatsapp",
            "download", "file", "food", "dish", "copy", "final", "and", "with", "the",
            "test", "scaled", "resized", "edited", "jpg", "jpeg", "png", "webp", "gif",
            "media", "camera", "snap", "dcim", "chatgpt", "gemini", "pasted", "upload",
            "temp", "cache", "saved", "crop", "cropped", "compressed", "new", "old",
            "hd", "hq", "full", "size", "thumb", "thumbnail", "preview", "original",
        }
    ]
    if not tokens:
        return {
            "is_food_image": None,
            "detected_items": [],
            "notes": "No AI Vision API key configured on the backend yet.",
            "vision_provider": "none",
            "needs_api_key": True,
        }

    # Check longest matching real dish names inside the cleaned filename
    phrase = " ".join(tokens)
    all_dishes = sorted(get_all_menu_item_names(), key=len, reverse=True)
    found = []
    remaining = phrase
    for dish in all_dishes:
        d_low = dish.lower()
        if d_low in remaining:
            found.append({"name": dish, "confidence": "filename"})
            remaining = remaining.replace(d_low, " ")
            if len(found) >= 5:
                break

    # If no full dish name matched, check whether any token is actually a real dish/keyword
    if not found:
        candidate = " ".join(tokens[:4])
        probe = search_food(candidate, auto_learn=False)
        if probe["results"]:
            found.append({"name": candidate, "confidence": "filename"})
        else:
            return {
                "is_food_image": None,
                "detected_items": [],
                "notes": "Could not identify a food dish from filename (configure a valid AIza... GEMINI_API_KEY or OPENAI_API_KEY for real photo AI Vision).",
                "vision_provider": "none",
                "needs_api_key": True,
            }

    return {
        "is_food_image": True,
        "detected_items": found,
        "notes": "Identified from filename (add GEMINI_API_KEY or OPENAI_API_KEY for true pixel-level AI Vision).",
        "vision_provider": "filename_fallback",
        "needs_api_key": True,
    }


def identify_food_in_image(img_bytes: bytes, mime_type: str, filename: str = "") -> dict:
    """Run AI Vision on one image, falling back honestly if no API key is configured."""
    if not img_bytes:
        raise ValueError("Uploaded image file is empty.")
    if len(img_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds the 10 MB size limit.")
    norm_mime = (mime_type or "").split(";")[0].strip().lower()
    if norm_mime == "image/jpg":
        norm_mime = "image/jpeg"
    if norm_mime not in ALLOWED_MIME_TYPES:
        raise ValueError(f"Unsupported file type '{norm_mime}'. Upload JPG, PNG, WebP, or GIF.")

    # 1. Try OpenAI ChatGPT Vision if configured
    try:
        openai_res = _try_openai_vision(img_bytes, norm_mime)
        if openai_res is not None:
            return openai_res
    except Exception as err:
        vision_err = f"OpenAI Vision error: {err}"
    else:
        vision_err = None

    # 2. Try Gemini Vision if configured
    try:
        gemini_res = _try_gemini_vision(img_bytes, norm_mime)
        if gemini_res is not None:
            return gemini_res
    except Exception as err:
        vision_err = f"Gemini Vision error: {err}"

    # 3. Honest fallback when no AI key is set (or vision call failed)
    fallback = _filename_fallback(filename)
    if vision_err:
        fallback["vision_error"] = vision_err
    return fallback


def _get_popular_open_alternatives(check_time: Optional[str] = None, exclude_names: set[str] | None = None) -> list[dict]:
    """Return top-rated real available items across Swiggy & Zomato as honest alternatives."""
    exclude = {n.lower() for n in (exclude_names or set())}
    picked = []
    seen = set()
    for name in ("Chicken Biryani", "Jolada Rotti", "Ragi Mudde", "Veg Pulao", "Margherita Pizza", "Gobi Manchurian"):
        if name.lower() in exclude:
            continue
        res = compare_food_options(name, quantity=1, check_time=check_time)
        if res["exact_match"] and res["options"].get("cheapest"):
            opt = res["options"]["cheapest"]
            key = (opt["restaurant_name"], opt["item_name"])
            if key not in seen:
                seen.add(key)
                picked.append(_attach_visual_and_desc(opt))
        if len(picked) >= 4:
            break
    return picked


def check_item_availability(
    detected_name: str,
    confidence: str = "medium",
    check_time: Optional[str] = None,
    user_location: Optional[str] = None,
) -> dict:
    """
    Search the real Swiggy & Zomato JSON menus for one detected food item.
    Never invents prices, dishes, or fake availability.
    """
    clean_name = detected_name.strip()
    comparison = compare_food_options(
        query=clean_name,
        quantity=1,
        check_time=check_time,
        user_location=user_location,
    )

    # Available ONLY when we have an exact match in currently open restaurants
    if comparison["exact_match"] and comparison["all_options"]:
        enriched_all = [_attach_visual_and_desc(it) for it in comparison["all_options"]]
        enriched_best = _attach_visual_and_desc(comparison["options"]["cheapest"])
        return {
            "detected_name": clean_name,
            "confidence": confidence,
            "available": True,
            "message": f"{enriched_best['item_name']} is available!",
            "best_option": enriched_best,
            "options": enriched_all,
            "platform_counts": comparison["platform_counts"],
            "alternatives": [],
        }

    # Not available -> exact required message + honest available alternatives
    raw_alts = comparison["all_options"][:4] if comparison["all_options"] else []
    alternatives = [_attach_visual_and_desc(it) for it in raw_alts]
    if not alternatives:
        alternatives = _get_popular_open_alternatives(check_time=check_time, exclude_names={clean_name})

    return {
        "detected_name": clean_name,
        "confidence": confidence,
        "available": False,
        "message": "Sorry, this food item is currently not available.",
        "best_option": None,
        "options": [],
        "platform_counts": {"Swiggy": 0, "Zomato": 0},
        "alternatives": alternatives,
    }


def analyze_food_images(
    files_data: list[tuple[str, str, bytes]],
    check_time: Optional[str] = None,
    user_location: Optional[str] = None,
) -> dict:
    """
    Analyze one or multiple uploaded food images and check availability of every
    detected food item separately against the live dummy JSON database.
    """
    if not files_data:
        raise ValueError("Please upload at least one food image.")

    image_reports = []
    seen_items = set()
    all_checked_items = []
    needs_api_key = False
    providers_used = set()

    for filename, mime_type, content in files_data:
        vision = identify_food_in_image(content, mime_type, filename=filename)
        providers_used.add(vision.get("vision_provider", "none"))
        if vision.get("needs_api_key"):
            needs_api_key = True

        per_image_items = []
        for det in vision.get("detected_items", []):
            name = str(det.get("name") or "").strip()
            if not name:
                continue
            conf = str(det.get("confidence") or "medium")
            checked = check_item_availability(
                detected_name=name,
                confidence=conf,
                check_time=check_time,
                user_location=user_location,
            )
            checked["source_image"] = filename
            per_image_items.append(checked)
            if name.lower() not in seen_items:
                seen_items.add(name.lower())
                all_checked_items.append(checked)

        image_reports.append(
            {
                "filename": filename,
                "is_food_image": vision.get("is_food_image"),
                "vision_provider": vision.get("vision_provider"),
                "notes": vision.get("notes", ""),
                "vision_error": vision.get("vision_error"),
                "detected_count": len(per_image_items),
                "items": per_image_items,
            }
        )

    available_count = sum(1 for item in all_checked_items if item["available"])
    unavailable_count = len(all_checked_items) - available_count

    return {
        "images_analyzed": len(files_data),
        "providers_used": sorted(providers_used),
        "needs_api_key": needs_api_key,
        "vision_errors": [r["vision_error"] for r in image_reports if r.get("vision_error")],
        "total_detected": len(all_checked_items),
        "available_count": available_count,
        "unavailable_count": unavailable_count,
        "images": image_reports,
        "items": all_checked_items,
    }
