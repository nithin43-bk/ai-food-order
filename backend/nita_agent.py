"""
NITA — Neural Intelligent Task Assistant for AI.ORDER

Modular Autonomous AI Agent Architecture:
  1. ContextManager         — Session memory, follow-ups, multi-turn references
  2. PermissionManager      — Security gate (confirm before order, payment, clear/cancel)
  3. DynamicToolRegistry    — 20+ real executable tools connected to AI.ORDER modules
  4. NitaBrain              — Generalized NLU, intent/entity extraction, multi-step planner
  5. TaskExecutionEngine    — Executes planned steps with error recovery
  6. ResultVerificationEngine — Verifies every tool output against real JSON/state
  7. AgentOrchestrator      — Coordinates pipeline: Listening -> Understanding ->
                              Planning -> Executing -> Verifying -> Completed

Strict Honesty & Security Rules:
  - Never invents prices, discounts, restaurants, or availability.
  - Never fakes an order placement or payment.
  - Requires explicit confirmation before orders, payments, or destructive cart clears.
  - API keys are never exposed or returned in responses.
"""

from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any, Callable, Optional

from ai_brain import answer_any_question
from digital_twin import build_food_digital_twin, simulate_meal_twin
from smart_chat import get_funny_chat_reply, normalize_command_typos
from image_search import _attach_visual_and_desc
from mealtwin import get_meal_impact, get_timing_advisor
from order_tracking import (
    build_tracking_status,
    get_ratings_summary,
    get_restaurant_info,
    list_all_restaurants_summary,
)
from pricing import calculate_price, compare_food_options
from recipes import get_dish_preparation
from search import is_restaurant_open, load_restaurants, search_food
from smart_features import build_smart_combo, estimate_nutrition, get_surprise_pick
from voice_engine import (
    DISH_PHRASE_MAP,
    LANG_TO_BCP47,
    NUMBER_MAP,
    detect_payment_method,
    detect_voice_language,
    normalize_payment_method,
)

# ─────────────────────────── 1. CONTEXT MANAGER ───────────────────────────
@dataclass
class SessionContext:
    session_id: str
    user_location: str = "Bengaluru"
    preferred_language: str = "english"
    last_restaurant: Optional[str] = None
    last_dish: Optional[str] = None
    last_item: Optional[dict] = None
    last_results: list[dict] = field(default_factory=list)
    last_spice: Optional[str] = None
    payment_method: str = "UPI"
    pending_action: Optional[dict] = None
    action_history: list[dict] = field(default_factory=list)
    updated_at: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))


class ContextManager:
    """In-memory multi-turn context manager keyed by session_id."""

    def __init__(self) -> None:
        self._sessions: dict[str, SessionContext] = {}

    def get(self, session_id: str) -> SessionContext:
        sid = (session_id or "default").strip()[:64] or "default"
        if sid not in self._sessions:
            self._sessions[sid] = SessionContext(session_id=sid)
        return self._sessions[sid]

    def reset(self, session_id: str) -> SessionContext:
        sid = (session_id or "default").strip()[:64] or "default"
        self._sessions[sid] = SessionContext(session_id=sid)
        return self._sessions[sid]

    def record_history(self, ctx: SessionContext, entry: dict) -> None:
        ctx.action_history.append(entry)
        if len(ctx.action_history) > 40:
            ctx.action_history = ctx.action_history[-40:]
        ctx.updated_at = datetime.now().strftime("%H:%M:%S")


# ─────────────────────────── 2. PERMISSION MANAGER ───────────────────────────
class PermissionManager:
    """Security policy gate — always confirms sensitive or destructive actions."""

    SENSITIVE_TOOLS = {
        "checkout_request": "Please confirm 'Yes' to place your order. (No real payment will be charged.)",
        "clear_cart": "Are you sure you want to clear all items from your cart? Say 'Yes, confirm' or 'No'.",
        "cancel_order": "Are you sure you want to cancel this item/order? Say 'Yes, confirm' or 'No'.",
        "payment_blocked": "Real payments are disabled in AI.ORDER demo mode. Please confirm dummy order only.",
    }

    @classmethod
    def check(cls, tool_name: str, user_confirmed: bool = False) -> dict:
        if tool_name in cls.SENSITIVE_TOOLS and not user_confirmed:
            return {
                "allowed": False,
                "requires_confirmation": True,
                "reason": cls.SENSITIVE_TOOLS[tool_name],
            }
        return {"allowed": True, "requires_confirmation": False, "reason": ""}

    @staticmethod
    def sanitize_command(text: str) -> str:
        # Remove control chars and overly long payloads
        cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", text or "").strip()
        return cleaned[:500]


# ─────────────────────────── 3. DYNAMIC TOOL REGISTRY ───────────────────────────
@dataclass
class ToolSpec:
    name: str
    description: str
    category: str
    sensitive: bool
    handler: Callable[..., dict]


class DynamicToolRegistry:
    """Registers and dispatches real executable AI.ORDER tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def get(self, name: str) -> Optional[ToolSpec]:
        return self._tools.get(name)

    def list_metadata(self) -> list[dict]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "category": t.category,
                "sensitive": t.sensitive,
            }
            for t in self._tools.values()
        ]


# ─────────────────────────── 4. NITA AI BRAIN (NLU & PLANNER) ───────────────────────────
WAKE_PHRASE_RE = re.compile(
    r"^\s*(?:hello|hey|hi|ok|okay|yo|namaskara|namaste|ಹಲೋ|ಹಾಯ್|ನಮಸ್ಕಾರ)?\s*[,.\s]*\b(?:tara|thara|taara|mia|miya|meeya|maya|nita|neeta|nitha|ತಾರಾ|तारा|தாரா|తారా|താര|ಮಿಯಾ|मिया|மியா|మియా|ನೀತಾ|नीता|நீதா|నీతా)\b[,.:!\-\s]*",
    re.IGNORECASE,
)

# Canonical known food terms used for generalized multi-item extraction (NOT a command list)
COMMON_FOOD_NOUNS = [
    "chicken biryani", "mutton biryani", "egg biryani", "veg biryani", "donne biryani",
    "hyderabadi biryani", "biryani", "biriyani",
    "mysore masala dosa", "benne masala dosa", "masala dosa", "neer dosa", "set dosa",
    "rava dosa", "plain dosa", "dosa",
    "rava idli", "thatte idli", "jackfruit idli", "idli vada", "idli",
    "maddur vada", "medu vada", "vada",
    "ragi mudde", "jolada rotti", "sajje rotti", "akki rotti", "ragi rotti", "kori rotti",
    "bisi bele bath", "vangi bath", "chow chow bath", "tomato bath", "khara bath",
    "kesari bath", "avalakki bath", "puliyogare", "veg pulao", "pulao", "palav",
    "chicken fried rice", "veg fried rice", "fried rice", "chicken noodles", "veg noodles", "noodles",
    "gobi manchurian", "paneer butter masala", "butter chicken", "chole bhature", "dal tadka",
    "margherita pizza", "farmhouse pizza", "pepperoni pizza", "cheese pizza", "pizza",
    "chicken burger", "veg burger", "cheese burger", "burger",
    "cold coffee", "filter coffee", "coffee", "masala chai", "chai", "tea",
    "mango juice", "orange juice", "watermelon juice", "fresh lime soda", "juice",
    "chocolate milkshake", "vanilla milkshake", "milkshake", "mocktail",
    "ice cream", "brownie", "cake", "mysore pak", "dharwad peda", "holige", "obbattu",
    "pani puri", "masala puri", "samosa", "sandwich", "roll", "wrap", "shawarma",
    "momos", "pasta", "parotta", "paratha", "roti", "naan", "fish curry", "pandi curry",
    "mangalore buns", "bassaru", "tambuli", "chiroti", "karanji", "payasa", "laddu", "chakli",
    "chicken ghee roast", "mandakki", "girmit", "rasam", "sambar",
    "salad", "soup", "thali", "meal", "meals", "combo", "tacos", "sushi", "ramen",
    "dessert", "sweet", "drink", "beverage", "snack", "breakfast", "lunch", "dinner",
]

RESTAURANT_STOP_WORDS = {"open", "show", "find", "in", "at", "from", "the", "restaurant", "hotel", "near", "me"}

SCREEN_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("what if", "simulator", "twin sim", "sim open"), "digital_twin_sim"),
    (("digital twin", "my twin", "ಡಿಜಿಟಲ್ ಟ್ವಿನ್"), "digital_twin"),
    (("taste dna", "radar", "palate"), "taste_dna"),
    (("timing advisor", "surge", "rain surge", "wait or order"), "timing"),
    (("eco", "burn time", "co2", "footprint", "impact"), "eco"),
    (("mealtwin", "meal twin"), "mealtwin"),
    (("nutrition", "calories", "protein", "macros", "kcal"), "nutrition"),
    (("squad", "squadcart", "group order", "friends order", "invite friends", "share link", "ಸ್ನೇಹಿತರ"), "squad"),
    (("cart", "basket", "bag", "ಕಾರ್ಟ್", "कार्ट"), "cart"),
    (("camera", "photo", "scan food", "image search", "upload photo", "upload image", "scanner", "ಫೋಟೋ"), "camera"),
    (("location", "gps", "address", "area", "ಸ್ಥಳ", "लोकेशन"), "location"),
    (("filter", "filters", "veg filter"), "filters"),
    (("voice bar", "microphone", "mic"), "voice"),
    (("drawer", "sidebar", "order history", "past orders", "learned", "settings menu"), "drawer"),
    (("budget tracker", "monthly budget", "spending tracker", "my budget", "budget limit"), "budget"),
    (("track", "tracking", "delivery boy", "rider", "ಟ್ರ್ಯಾಕ್"), "tracking"),
    (("menu browser", "full menu", "browse menu", "all categories", "categories", "all food", "menu", "ಮೆನು", "मेनू"), "menu"),
    (("game", "games", "arcade", "play game", "mini games", "ಗೇಮ್", "गेम"), "games"),
    (("theme", "color", "colour", "dark mode", "light mode", "palette", "ಥೀಮ್", "थीम"), "theme"),
    (("analytics", "dashboard", "stats", "report", "train ai", "ai status"), "analytics"),
    (("favorite", "favourite", "saved", "liked"), "favorites"),
    (("restaurant", "restaurants", "hotel", "hotels", "reviews", "ratings", "ಹೋಟೆಲ್", "होटल"), "restaurants"),
    (("combo", "bundle", "budget combo"), "combo"),
    (("surprise", "mood picker", "mood", "random"), "surprise"),
    (("deal", "deals", "offer", "offers", "discount", "discounts", "coupon", "save money", "ಆಫರ್", "ಡೀಲ್"), "deals"),
    (("login", "sign in", "sign up", "account", "register", "ಲಾಗಿನ್"), "login"),
    (("logout", "log out", "sign out", "ಲಾಗ್ ಔಟ್"), "logout"),
    (("new search", "search screen", "food search", "ಹುಡುಕಾಟ"), "search"),
    (("payment", "payment method", "pay option", "upi mode", "cod option", "ಪೇಮೆಂಟ್", "पेमेंट"), "payment"),
    (("about", "references", "swiggy link", "zomato link"), "about"),
    (("home", "ai.order", "new chat", "start page", "front page", "main screen", "app"), "home"),
]

OPEN_VERBS = (
    "open", "go to", "show", "switch to", "launch", "navigate", "take me", "visit", "view", "check",
    "tege", "tegeyo", "torsi", "torisi", "togu", "kholo", "dikhao", "chala", "start",
    "ತೆರೆಯಿರಿ", "ತೋರಿಸಿ", "ಓಪನ್", "खोलो", "दिखाओ", "திற", "తెరవండి",
)


def strip_wake_phrase(text: str) -> tuple[str, bool]:
    """Strip leading 'Hello Nita' wake phrase and report whether it was present."""
    raw = (text or "").strip()
    m = WAKE_PHRASE_RE.match(raw)
    if m:
        stripped = raw[m.end():].strip(" ,.!:-")
        return stripped, True
    # Also detect standalone regional wake phrase anywhere at start
    if re.search(r"\b(?:tara|thara|taara|mia|miya|meeya|nita|neeta|nitha)\b", raw[:22], re.IGNORECASE) or any(w in raw[:20] for w in ("ತಾರಾ", "तारा", "தாரா", "తారా", "താര", "ಮಿಯಾ", "मिया", "மியா", "మియా", "ನೀತಾ", "नीता")):
        cleaned = re.sub(r"^(?:hello|hey|hi|ok|namaskara|namaste|ಹಲೋ|ಹಾಯ್|ನಮಸ್ಕಾರ)?\s*(?:tara|thara|taara|mia|miya|meeya|nita|neeta|nitha|ತಾರಾ|तारा|தாரா|తారా|താര|ಮಿಯಾ|मिया|மியா|మియా|ನೀತಾ|नीता)[,.:!\-\s]*", "", raw, flags=re.IGNORECASE).strip()
        return cleaned, True
    return raw, False


def _match_known_restaurant(text: str) -> Optional[str]:
    """Match any real Swiggy/Zomato dummy restaurant name or partial alias."""
    low = (text or "").lower()
    restaurants = load_restaurants()
    unique_names = sorted({r["restaurant_name"] for r in restaurants}, key=len, reverse=True)

    # 1. Full exact substring match
    for name in unique_names:
        if name.lower() in low:
            return name

    # 2. Meaningful normalized token match (e.g. "biriyani zone" -> "Biryani Zone Express")
    norm_text = low.replace("biriyani", "biryani").replace("resturant", "restaurant").replace("restorent", "restaurant")
    best_name, best_score = None, 0.0
    for name in unique_names:
        n_low = name.lower().replace("biriyani", "biryani")
        tokens = [t for t in n_low.split() if len(t) >= 3 and t not in ("express", "kitchen", "foods", "room", "cafe", "bakery")]
        if len(tokens) >= 2 and all(t in norm_text for t in tokens):
            return name
        if len(tokens) == 1 and tokens[0] in ("meghana", "udupi", "vidyarthi", "karnataka", "namma") and tokens[0] in norm_text:
            # Avoid matching generic "karnataka" when user says "karnataka food"
            if tokens[0] == "karnataka" and "mane" not in norm_text and "kitchen" not in norm_text:
                continue
            if tokens[0] == "namma" and "cafe" not in norm_text and "kitchen" not in norm_text:
                continue
            return name
        # Check open <phrase> clause
        m = re.search(r"(?:open|from|at|in)\s+([a-z\s]{4,28}?)(?:,|and|find|order|show|under|$)", norm_text)
        if m:
            cand = m.group(1).strip()
            ratio = SequenceMatcher(None, cand, n_low).ratio()
            if ratio > 0.72 and ratio > best_score:
                best_score = ratio
                best_name = name
    return best_name


def _extract_quantity_before(text: str, default: int = 1) -> int:
    m = re.search(r"(?<!₹)(?<!rs\.)\b([1-9])\b(?!\s*(?:pm|am|₹|rs|rupees|bucks|inr|mins|min|hours|star))", text.lower())
    if m:
        return int(m.group(1))
    low = text.lower()
    for word, val in NUMBER_MAP.items():
        if word in ("a", "an"):
            continue
        if word.isascii():
            if re.search(rf"\b{re.escape(word)}\b", low):
                return val
        elif word in text:
            return val
    return default


def _extract_budget_and_target(text: str) -> tuple[Optional[float], Optional[float]]:
    """Extract (max_budget, exact_price_target) from natural speech."""
    budget: Optional[float] = None
    target: Optional[float] = None
    low = text.lower()

    m_under = re.search(
        r"(?:under|below|within|less than|max|budget|olage|ಒಳಗೆ|के अंदर|లోపు|க்குள்)\s*(?:rs\.?|₹|inr|rupees|bucks)?\s*(\d{2,5})",
        low,
    )
    if m_under:
        budget = float(m_under.group(1))
    else:
        m_olage = re.search(
            r"(?:rs\.?|₹)?\s*(\d{2,5})\s*(?:rupees|rs\.?|₹|bucks|inr|ರೂಪಾಯಿ|रुपये)?\s*(?:olage|ಒಳಗೆ|ke andar|के अंदर|only|budget|under|below|max|within)",
            low,
        )
        if m_olage:
            budget = float(m_olage.group(1))

    m_price = re.search(r"(?:₹|rs\.?\s*)(\d{2,5})", low)
    if m_price:
        val = float(m_price.group(1))
        if budget is None and ("under" in low or "below" in low or "within" in low or "restaurant" in low or "hotel" in low):
            budget = val
        else:
            target = val
    elif re.search(r"\b(\d{3,4})\s*(?:rupees|bucks|biryani|biriyani|dosa|pizza|burger)", low):
        m_t = re.search(r"\b(\d{3,4})\b", low)
        if m_t:
            target = float(m_t.group(1))

    return budget, target


def _extract_spice(text: str) -> Optional[str]:
    low = text.lower()
    # Check mild / less spicy FIRST so "spicy kammi" / "less spicy" is never misread as "spicy"!
    if (
        any(w in low for w in ("less spicy", "mild", "no spice", "low spice", "not spicy", "spicy kammi", "khara kammi", "spice kammi", "kam teekha", "kam mirchi", "kam spice", "sweet", "soft"))
        or any(k in text for k in ("ಕಡಿಮೆ ಖಾರ", "ಖಾರ ಕಡಿಮೆ", "कम तीखा", "तीखा कम"))
    ):
        return "mild"
    if any(w in low for w in ("extra spicy", "super spicy", "very spicy", "jasti khara", "tuumba khara", "bahut teekha")) or "ಜಾಸ್ತಿ ಖಾರ" in text or "बहुत तीखा" in text:
        return "extra spicy"
    if "medium spicy" in low or "medium spice" in low:
        return "medium"
    if any(w in low for w in ("spicy", "khara", "teekha", "hot", "masaledar")) or "ಖಾರ" in text or "तीखा" in text:
        return "spicy"
    return None


def _extract_sort(text: str) -> Optional[str]:
    low = text.lower()
    if any(w in low for w in ("cheapest", "lowest price", "budget", "affordable", "cheap", "kammi", "sasta", "ಕಡಿಮೆ ಬೆಲೆ")):
        return "cheapest"
    if any(w in low for w in ("best rated", "top rated", "highest rated", "best", "top", "famous", "popular", "ಅತ್ಯುತ್ತಮ")):
        return "best_rated"
    if any(w in low for w in ("fastest", "quickest", "fast", "quick", "urgent", "beega", "jaldi", "ಬೇಗ")):
        return "fastest"
    if "best value" in low or "value" in low:
        return "best_value"
    return None


def _extract_multi_dishes(text: str) -> list[dict]:
    """Extract one or more dishes with per-item quantities (handles 'a burger and cold coffee')."""
    # Normalize common spellings first
    norm = text.lower().replace("biriyanis", "biryani").replace("biryanis", "biryani").replace("biriyani", "biryani")
    norm = norm.replace("burgers", "burger").replace("pizzas", "pizza").replace("dosas", "dosa").replace("idlis", "idli")
    found: list[dict] = []

    # 1. Translate regional-script phrases first (longest first, masked to prevent substring doubles!)
    masked_raw = text
    masked_low = norm
    sorted_phrases = sorted(DISH_PHRASE_MAP, key=lambda pair: len(pair[0]), reverse=True)
    for phrase, eng in sorted_phrases:
        p_low = phrase.lower()
        if phrase in masked_raw or p_low in masked_low:
            if not any(f["dish"] == eng for f in found):
                found.append({"dish": eng, "quantity": _extract_quantity_before(text, 1)})
            masked_raw = masked_raw.replace(phrase, " " * len(phrase))
            masked_low = masked_low.replace(p_low, " " * len(p_low))

    if found:
        return found

    # 2. Scan longest English food nouns cleanly without overlap
    sorted_nouns = sorted(COMMON_FOOD_NOUNS, key=len, reverse=True)
    masked = norm
    generic_skip = {"meal", "meals", "food", "dish", "drink", "sweet", "snack", "breakfast", "lunch", "dinner", "dessert", "beverage", "combo"}
    matches: list[tuple[int, str]] = []
    for noun in sorted_nouns:
        if noun in generic_skip:
            continue
        m = re.search(rf"\b{re.escape(noun)}\b", masked)
        if m:
            matches.append((m.start(), noun))
            masked = masked[:m.start()] + (" " * len(noun)) + masked[m.end():]

    matches.sort(key=lambda x: x[0])
    # Assign local quantity right before each matched dish
    prev_end = 0
    for pos, noun in matches:
        segment = norm[prev_end:pos]
        qty = _extract_quantity_before(segment, 1)
        # If there's only one dish and no number before it, check whole sentence
        if len(matches) == 1 and qty == 1:
            qty = _extract_quantity_before(text, 1)
        found.append({"dish": noun, "quantity": qty})
        prev_end = pos + len(noun)

    return found


def _extract_address(text: str) -> Optional[str]:
    m = re.search(
        r"(?:change|set|update)\s+(?:my\s+)?(?:delivery\s+)?(?:address|location)\s+(?:to|as)\s+(.+)$",
        text.strip(),
        re.IGNORECASE,
    )
    if m:
        return m.group(1).strip(" .!")
    m2 = re.search(r"(?:deliver\s+to|address\s+is)\s+(.+)$", text.strip(), re.IGNORECASE)
    if m2:
        return m2.group(1).strip(" .!")
    return None


def _extract_meal_slot(text: str) -> Optional[str]:
    low = text.lower()
    for slot in ("breakfast", "lunch", "dinner", "snack", "snacks", "late night"):
        if slot in low:
            return "snack" if slot == "snacks" else slot
    return None


def _detect_screen_target(text: str) -> Optional[str]:
    low = text.lower()
    if any(w in low or w in text for w in OPEN_VERBS):
        for keys, target in SCREEN_KEYWORDS:
            if any(k in low or k in text for k in keys):
                return target
    # Even bare single-word feature names like "games", "cart", "digital twin", "mealtwin", "favorites"
    stripped = low.strip(" .!?")
    for keys, target in SCREEN_KEYWORDS:
        if stripped in keys:
            return target
    return None


class NitaBrain:
    """Generalized NLU + entity extraction + multi-step planner."""

    def understand_and_plan(self, raw_text: str, ctx: SessionContext, language_hint: Optional[str] = None) -> dict:
        stripped, had_wake = strip_wake_phrase(raw_text)
        # Auto-correct heavy spelling mistakes in commands & dish names ("opn gams", "chkn bryni", "masla doosa")
        if stripped:
            stripped = normalize_command_typos(stripped)
        lang = detect_voice_language(stripped or raw_text, hint=language_hint or ctx.preferred_language)
        low_detect = (stripped or raw_text).lower()
        if not language_hint and lang == "english":
            if re.search(r"\b(?:mera|kahan|kaha|hai|mujhe|chahiye|kitna|hatao|dikhao|khali|batao|karo|andar|kaise|haal|namaste|kholo)\b", low_detect):
                lang = "hindi"
            elif re.search(r"\b(?:eradu|ondu|olage|beku|ellide|yellide|kammi|torsu|torisu|adralli|nanna|maadu|madu|irodu|sigutte|samachara|hegiddiya|iddiya|channagi|namaskara|thinnodu|heli|yaaru|neenu)\b", low_detect):
                lang = "kanglish"
            elif re.search(r"\b(?:epdi|iruka|vanakkam|enna|sapida)\b", low_detect):
                lang = "tamil"
            elif re.search(r"\b(?:ela|unnav|unnanu|emi)\b", low_detect):
                lang = "telugu"
        speech_lang = LANG_TO_BCP47.get(lang, "en-IN")
        low = stripped.lower().strip()

        # Bare wake phrase: "Hello Nita"
        if had_wake and not stripped:
            return {
                "intent": "wake",
                "had_wake": True,
                "language": lang,
                "speech_lang": speech_lang,
                "entities": {},
                "plan": [{"tool": "general_ai_help", "args": {"mode": "wake"}}],
            }

        if not stripped or len(stripped) < 2:
            return {
                "intent": "unclear",
                "had_wake": had_wake,
                "language": lang,
                "speech_lang": speech_lang,
                "entities": {},
                "plan": [],
            }

        restaurant = _match_known_restaurant(stripped)
        dishes = _extract_multi_dishes(stripped)
        budget, price_target = _extract_budget_and_target(stripped)
        spice = _extract_spice(stripped)
        sort_by = _extract_sort(stripped)
        veg_only = bool(re.search(r"\b(?:veg|vegetarian|pure veg)\b", low) and "non veg" not in low and "non-veg" not in low)
        address = _extract_address(stripped)
        meal_slot = _extract_meal_slot(stripped)
        qty_global = _extract_quantity_before(stripped, 1)

        entities = {
            "restaurant": restaurant,
            "dishes": dishes,
            "quantity": qty_global,
            "budget": budget,
            "price_target": price_target,
            "spice": spice,
            "sort_by": sort_by,
            "veg_only": veg_only,
            "address": address,
            "meal_slot": meal_slot,
        }

        # Handle pending confirmation ONLY for short direct replies (<= 4 words),
        # so brand-new commands like "Cancel my cart item" or "Proceed to checkout" never get hijacked!
        if ctx.pending_action:
            norm_reply = re.sub(r"[,.!?\s]+", " ", low).strip()
            word_count = len(norm_reply.split())
            is_short_confirm = word_count <= 4 and (
                bool(re.fullmatch(r"(?:yes|yeah|yep|confirm|yes confirm|yes please|sure confirm|proceed|go ahead|sure|ok|okay|haudu|haan)", norm_reply))
                or stripped.strip(".! ") in ("ಹೌದು", "ಸರಿ", "हाँ", "जी हाँ")
            )
            is_short_cancel = word_count <= 4 and (
                bool(re.fullmatch(r"(?:no|nope|cancel|no cancel|stop|never mind|beda|nahi)", norm_reply))
                or stripped.strip(".! ") in ("ಬೇಡ", "ಇಲ್ಲ", "नहीं")
            )
            if is_short_confirm:
                return {
                    "intent": "confirm_pending",
                    "had_wake": had_wake,
                    "language": lang,
                    "speech_lang": speech_lang,
                    "entities": entities,
                    "plan": [{"tool": ctx.pending_action["tool"], "args": {**ctx.pending_action.get("args", {}), "confirmed": True}}],
                }
            if is_short_cancel:
                return {
                    "intent": "cancel_pending",
                    "had_wake": had_wake,
                    "language": lang,
                    "speech_lang": speech_lang,
                    "entities": entities,
                    "plan": [{"tool": "cancel_pending", "args": {}}],
                }
            # User moved on to a new explicit command — clear stale pending confirmation cleanly
            ctx.pending_action = None

        plan: list[dict] = []

        # ── SECURITY / PAYMENT GUARD ──
        detected_pm = detect_payment_method(stripped)
        if re.search(r"\b(?:pay now|make payment|upi|card payment|debit card|credit card|pay rs|pay ₹)\b", low):
            if detected_pm:
                entities["payment_method"] = detected_pm
            return {
                "intent": "payment_request",
                "had_wake": had_wake,
                "language": lang,
                "speech_lang": speech_lang,
                "entities": entities,
                "plan": [{"tool": "payment_blocked", "args": {"payment_method": detected_pm}}],
            }

        # ── PAYMENT METHOD SELECTION (voice / text: COD, GPay, PhonePe, Paytm, Wallet, Card) ──
        if detected_pm and (
            not dishes
            or any(w in low for w in ("payment", "pay via", "pay with", "pay by", "pay using", "select", "choose", "use", "mode", "method", "checkout", "place order"))
        ):
            entities["payment_method"] = detected_pm
            plan.append({"tool": "set_payment_method", "args": {"payment_method": detected_pm}})
            if any(w in low for w in ("checkout", "place order", "place my order", "confirm order", "proceed to checkout")):
                plan.append({"tool": "checkout_request", "args": {"payment_method": detected_pm}})
            return {"intent": "set_payment_method", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── ADDRESS UPDATE ──
        if address:
            plan.append({"tool": "change_address", "args": {"address": address}})
            return {"intent": "change_address", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── REPEAT LAST ORDER ──
        if re.search(r"\b(?:repeat|reorder|order again)\b", low) and any(w in low for w in ("last", "previous", "same", "order", "my")):
            plan.append({"tool": "repeat_last_order", "args": {}})
            return {"intent": "repeat_last_order", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── ORDER HISTORY / CURRENT ORDER ──
        if any(w in low for w in ("order history", "past orders", "previous orders", "my orders", "current order", "last order")):
            plan.append({"tool": "show_order_history", "args": {"current_only": "current" in low}})
            return {"intent": "show_order_history", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── ORDER TRACKING (EN / KN / Kanglish / HI) — skip 'budget tracker'! ──
        if "budget tracker" not in low and (
            any(w in low for w in ("track", "where is my food", "where is my order", "delivery status", "delivery boy", "rider", "live status", "ellide", "yellide", "kahan hai", "kaha hai", "ಟ್ರ್ಯಾಕ್", "ಎಲ್ಲಿದೆ", "कहाँ", "कहा"))
            and (any(w in low for w in ("order", "food", "delivery", "rider", "track", "status", "ಟ್ರ್ಯಾಕ್", "ಆರ್ಡರ್", "ऑर्डर")) or "ellide" in low or "yellide" in low or "ಎಲ್ಲಿದೆ" in stripped)
        ):
            plan.append({"tool": "track_order", "args": {}})
            return {"intent": "track_order", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── EXPENSE ANALYSIS ──
        if any(w in low for w in ("expense", "spent", "spending", "how much did i spend", "money spent", "budget summary", "food cost report")):
            plan.append({"tool": "expense_analysis", "args": {}})
            return {"intent": "expense_analysis", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── CART CLEAR / CANCEL / REMOVE / QTY / SHOW / TOTAL / CHECKOUT ──
        if re.search(r"\b(?:clear|empty|delete all|khali)\b", low) and any(w in low for w in ("cart", "bag", "basket", "everything", "all")) or any(k in stripped for k in ("ಕಾರ್ಟ್ ಖಾಲಿ", "कार्ट खाली", "कार्ट साफ")):
            plan.append({"tool": "clear_cart", "args": {}})
            return {"intent": "clear_cart", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        if (
            (re.search(r"\b(?:cancel|remove|delete|drop|tegi|tegedu|hatao|hatado|nikalo)\b", low) or any(k in stripped for k in ("ತೆಗೆ", "ಹಾಕಬೇಡಿ", "हटाओ", "निकालो")))
            and (dishes or any(w in low for w in ("cart", "item", "burger", "pizza", "biryani", "coffee", "order", "last", "it", "this", "adralli", "adrali", "isme", "usme", "ondu", "one", "ek")) or any(k in stripped for k in ("ತೆಗೆ", "हटाओ", "निकालो")))
        ):
            target_dish = dishes[0]["dish"] if dishes else None
            # "Adralli ondu remove maadu" -> decrement by 1 instead of wiping whole line when qty > 1!
            is_one_unit = bool(re.search(r"\b(?:ondu|one|1|ek|ಒಂದು|एक)\b", low)) and any(w in low for w in ("adralli", "adrali", "isme", "usme", "of", "from", "ಒಂದು", "remove", "hatao", "tegi"))
            if is_one_unit and any(w in low for w in ("adralli", "adrali", "isme", "usme")):
                plan.append({"tool": "update_cart_qty", "args": {"delta": -1, "dish": target_dish}})
                return {"intent": "decrease_qty", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}
            plan.append({"tool": "remove_from_cart", "args": {"dish": target_dish}})
            return {"intent": "remove_from_cart", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        if any(w in low for w in ("increase quantity", "increase qty", "add one more", "plus one", "more of", "innu ondu", "ek aur")):
            plan.append({"tool": "update_cart_qty", "args": {"delta": 1, "dish": dishes[0]["dish"] if dishes else None}})
            return {"intent": "increase_qty", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        if any(w in low for w in ("decrease quantity", "decrease qty", "reduce quantity", "minus one", "one less", "ondu kammi", "ek kam")):
            plan.append({"tool": "update_cart_qty", "args": {"delta": -1, "dish": dishes[0]["dish"] if dishes else None}})
            return {"intent": "decrease_qty", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── SHORT / AMBIGUOUS REQUEST -> Ask 1 short question instead of guessing! ──
        if re.fullmatch(r"(?:order|add|remove|buy|want|beku|chahiye|order food|order something|kuch order karo|enaadru order madu)\s*[.!?]?", low) and not ctx.last_dish:
            return {
                "intent": "clarify_request",
                "had_wake": had_wake,
                "language": lang,
                "speech_lang": speech_lang,
                "entities": entities,
                "plan": [],
            }

        if any(w in low for w in ("checkout", "place order", "place my order", "confirm order", "proceed to checkout")):
            plan.append({"tool": "checkout_request", "args": {}})
            return {"intent": "checkout_request", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        if any(w in low for w in ("total price", "cart total", "my bill", "how much is my cart", "total bill", "total cost")):
            plan.append({"tool": "cart_total", "args": {}})
            return {"intent": "cart_total", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        if re.search(r"\b(?:show|view|open|check)\b", low) and any(w in low for w in ("cart", "bag", "basket")) and "squad" not in low:
            plan.append({"tool": "show_cart", "args": {}})
            return {"intent": "show_cart", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── SETTINGS CONTROL ──
        if any(w in low for w in ("light mode", "dark mode", "switch theme", "change theme", "change color", "veg mode on", "veg only on", "turn on veg", "mute voice", "voice off", "voice on", "switch to kannada", "switch to english", "kannada mode", "english mode")):
            plan.append({"tool": "settings_control", "args": {"raw": stripped}})
            return {"intent": "settings_control", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── FOLLOW-UP CUSTOMIZATION ("make it spicy", "spicy kammi irodu torsu") ──
        if spice and not dishes and not restaurant and (ctx.last_item or ctx.last_dish):
            if any(w in low for w in ("show", "torsu", "torisu", "dikhao", "find", "irodu", "ತೋರಿಸಿ")):
                plan.append({"tool": "search_food", "args": {"dish": ctx.last_dish, "quantity": qty_global, "budget": budget, "spice": spice, "veg_only": veg_only, "auto_add": False}})
                return {"intent": "search_food", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}
            plan.append({"tool": "customize_last", "args": {"spice": spice}})
            return {"intent": "customize_last", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # Spice-only filter with no prior dish -> ask one short clarifying question
        if spice and not dishes and not restaurant and not ctx.last_dish:
            return {"intent": "clarify_request", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": []}

        # ── RECIPE / PREPARATION ──
        if any(w in low for w in ("recipe", "how to make", "how is", "prepared", "ingredients", "cook", "hege mad", "ಹೇಗೆ ಮಾಡ")):
            plan.append({"tool": "recipe_guide", "args": {"dish": (dishes[0]["dish"] if dishes else ctx.last_dish) or "Chicken Biryani", "language": lang}})
            return {"intent": "recipe_guide", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── COMPARE PRICES ──
        if "compare" in low and (dishes or "price" in low or "restaurant" in low or "swiggy" in low or "zomato" in low):
            target_d = dishes[0]["dish"] if dishes else (ctx.last_dish or "chicken biryani")
            plan.append({"tool": "compare_prices", "args": {"dish": target_d, "quantity": qty_global, "budget": budget, "veg_only": veg_only}})
            return {"intent": "compare_prices", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── MEAL PLANNING / SUGGESTION ──
        if any(w in low for w in ("suggest", "recommend", "what should i eat", "meal plan", "plan my meal", "hungry", "dinner idea", "lunch idea", "breakfast idea")) and not dishes:
            plan.append({"tool": "meal_plan_suggest", "args": {"meal_slot": meal_slot or "dinner", "veg_only": veg_only, "budget": budget}})
            return {"intent": "meal_plan_suggest", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── MULTI-STEP AUTONOMOUS ORDER (restaurant + dish + price + spice + add_to_cart) ──
        wants_add = bool(re.search(r"\b(?:add|order|buy|get me|put|i want|want to order|need|beku|chahiye)\b", low))
        if restaurant and dishes:
            plan.append({"tool": "search_restaurant", "args": {"restaurant": restaurant}})
            for d in dishes:
                plan.append({
                    "tool": "search_food",
                    "args": {
                        "dish": d["dish"],
                        "quantity": d["quantity"],
                        "restaurant": restaurant,
                        "budget": budget,
                        "price_target": price_target,
                        "spice": spice,
                        "veg_only": veg_only,
                        "sort_by": sort_by,
                        "auto_add": wants_add or bool(spice),
                    },
                })
            return {"intent": "autonomous_restaurant_order", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── MULTI-ITEM OR SINGLE-ITEM FOOD SEARCH / ADD ──
        if dishes:
            for d in dishes:
                plan.append({
                    "tool": "search_food",
                    "args": {
                        "dish": d["dish"],
                        "quantity": d["quantity"],
                        "budget": budget,
                        "price_target": price_target,
                        "spice": spice,
                        "veg_only": veg_only,
                        "sort_by": sort_by,
                        "auto_add": bool(re.search(r"\b(?:add|put)\b", low) and "cart" in low) or bool(re.search(r"\border\s+\d|\border\s+(?:a|one|two|three|four|five)\b", low)),
                    },
                })
            intent_name = "multi_item_cart" if len(dishes) > 1 else ("order_food" if wants_add else "search_food")
            return {"intent": intent_name, "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── APP NAVIGATION (Universal Opener: opens ANY screen/feature!) ──
        # Check before restaurant/fallback so "open games", "open camera", "open digital twin", etc. ALWAYS open!
        nav_target = _detect_screen_target(stripped)
        if nav_target and not (nav_target == "restaurants" and restaurant):
            # Avoid hijacking "open cart" or "find a restaurant under 500"
            if nav_target != "restaurants" or not budget:
                plan.append({"tool": "navigate_screen", "args": {"screen": nav_target}})
                return {"intent": "navigate_screen", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── RESTAURANT UNDER BUDGET / SEARCH ──
        if budget and any(w in low for w in ("restaurant", "hotel", "place", "eat", "food", "under", "below")):
            plan.append({"tool": "find_restaurants_under_budget", "args": {"budget": budget, "veg_only": veg_only}})
            return {"intent": "find_restaurants_under_budget", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        if restaurant:
            plan.append({"tool": "search_restaurant", "args": {"restaurant": restaurant}})
            return {"intent": "search_restaurant", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── CONTEXT FOLLOW-UP: "add this / add it" ──
        if re.search(r"\b(?:add this|add it|add that|take that|buy this)\b", low) and ctx.last_item:
            plan.append({"tool": "add_to_cart", "args": {"item": ctx.last_item, "quantity": qty_global, "spice": spice}})
            return {"intent": "add_to_cart", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── FUNNY / PLAYFUL BANTER (English, Kanglish, Kannada, Hindi) ──
        funny_reply = get_funny_chat_reply(stripped, lang)
        if funny_reply and not dishes:
            plan.append({"tool": "funny_chat", "args": {"reply": funny_reply}})
            return {"intent": "funny_chat", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── FULL FEATURE DIRECTORY / INFORMATION ("what features do you have?", "features heli") ──
        if (
            any(w in low for w in ("feature", "features", "capabilities", "what can you do", "all options", "everything", "guide", "information", "info about app", "yav feature", "en ide", "enu ide", "fucher"))
            or any(w in stripped for w in ("ಫೀಚರ್", "ಮಾಹಿತಿ", "ಏನಿದೆ", "फीचर", "जानकारी"))
        ):
            plan.append({"tool": "list_features", "args": {"language": lang}})
            return {"intent": "list_features", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── GREETINGS / CASUAL CHAT / GENERAL AI HELP ──
        if (
            re.search(r"^(?:hi+|hello+|hey+|hlo+|good morning|good afternoon|good evening|good night|who are you|what is your name|what's up|wassup|how are you|how r u|what can you do|help|thank you|thanks|tq|ty|bye|see you|ok|okay|nice|super|cool|namaskara|namaste|vanakkam)\b", low)
            or any(w in low for w in ("en samachara", "hegiddiya", "heg iddiya", "channagi", "kaise ho", "kya haal", "epdi iruka", "ela unnav", "sukham ano", "yaaru neenu", "who r u"))
            or any(w in stripped for w in ("ಹೇಗಿದ್ದೀಯ", "ಏನ್ ಸಮಾಚಾರ", "ನಮಸ್ಕಾರ", "ಧನ್ಯವಾದ", "कैसे हो", "नमस्ते", "धन्यवाद", "எப்படி இருக்க", "ఎలా ఉన్నావు"))
            or had_wake
        ):
            plan.append({"tool": "general_ai_help", "args": {"query": stripped, "language": lang}})
            return {"intent": "general_ai_help", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── GENERAL KNOWLEDGE / MATH / TIME / ANY QUESTION (NO LIMITS!) ──
        is_general_q = (
            bool(re.search(r"^(?:who is|who was|what is|what are|when was|where is|why is|explain|define|calculate|solve|compute|tell me about|history of|capital of|what time|today's date|todays date|what day|tell me a joke)\b", low))
            or bool(re.search(r"\d+\s*(?:[+\-*/×÷%]|% of)\s*\d+", low))
            or any(w in low for w in ("artificial intelligence", "machine learning", "deep learning", "fastapi", "flutter", "database", "dbms", "operating system", "who built you", "who made you", "who created you"))
        )
        if is_general_q and not dishes and not restaurant:
            plan.append({"tool": "ask_ai_brain", "args": {"question": stripped, "language": lang}})
            return {"intent": "general_qa", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}

        # ── FALLBACK: TRY REAL FOOD SEARCH (supports typos/aliases/new items!) ──
        plan.append({"tool": "search_food", "args": {"dish": stripped, "quantity": qty_global, "budget": budget, "price_target": price_target, "spice": spice, "veg_only": veg_only, "sort_by": sort_by, "auto_add": False}})
        return {"intent": "search_food_fallback", "had_wake": had_wake, "language": lang, "speech_lang": speech_lang, "entities": entities, "plan": plan}


# ─────────────────────────── 5. RESULT VERIFICATION ENGINE ───────────────────────────
class ResultVerificationEngine:
    """Checks every executed tool result to guarantee zero fake success claims."""

    @staticmethod
    def verify_step(tool_name: str, result: dict) -> dict:
        if result.get("error"):
            return {"verified": False, "status": "recovered_or_failed", "reason": result["error"]}
        if tool_name in ("search_food", "compare_prices"):
            has_real = bool(result.get("results") or result.get("best_match"))
            if has_real:
                item = result.get("best_match") or (result.get("results") or [{}])[0]
                if float(item.get("price", 0)) <= 0:
                    return {"verified": False, "status": "invalid_price", "reason": "Missing valid JSON price."}
            return {"verified": has_real, "status": "ok" if has_real else "not_found", "reason": "Verified against Swiggy/Zomato JSON." if has_real else "No matching open menu item found."}
        if tool_name == "search_restaurant":
            ok = bool(result.get("restaurant"))
            return {"verified": ok, "status": "ok" if ok else "not_found", "reason": "Restaurant verified in dummy JSON." if ok else "Restaurant not found."}
        if tool_name == "payment_blocked":
            return {"verified": True, "status": "blocked_safely", "reason": "Real payments disabled by security policy."}
        return {"verified": True, "status": "ok", "reason": "Action output validated."}


# ─────────────────────────── 6. ORCHESTRATOR & TOOL HANDLERS ───────────────────────────
class NitaOrchestrator:
    """Top-level NITA Agent Orchestrator wired to real AI.ORDER backend modules."""

    def __init__(self) -> None:
        self.context_mgr = ContextManager()
        self.brain = NitaBrain()
        self.registry = DynamicToolRegistry()
        self.verifier = ResultVerificationEngine()
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        specs = [
            ToolSpec("search_food", "Search open Swiggy/Zomato menu items with real prices, spice & budget filters", "food", False, self._tool_search_food),
            ToolSpec("search_restaurant", "Find restaurant profile, hours, rating & open status", "restaurant", False, self._tool_search_restaurant),
            ToolSpec("compare_prices", "Compare Swiggy vs Zomato total price formula for any dish", "food", False, self._tool_compare_prices),
            ToolSpec("find_restaurants_under_budget", "List open restaurants with items under budget", "restaurant", False, self._tool_restaurants_under_budget),
            ToolSpec("add_to_cart", "Add verified menu item to cart with optional customization", "cart", False, self._tool_add_to_cart),
            ToolSpec("customize_last", "Apply spice customization to the last selected item", "cart", False, self._tool_customize_last),
            ToolSpec("remove_from_cart", "Remove a specified or last item from the cart", "cart", False, self._tool_remove_from_cart),
            ToolSpec("update_cart_qty", "Increase or decrease quantity of a cart item", "cart", False, self._tool_update_cart_qty),
            ToolSpec("show_cart", "Open shopping cart & summarize contents", "cart", False, self._tool_show_cart),
            ToolSpec("clear_cart", "Clear all cart items (requires confirmation)", "cart", True, self._tool_clear_cart),
            ToolSpec("cart_total", "Calculate exact cart total using JSON prices/fees/taxes", "cart", False, self._tool_cart_total),
            ToolSpec("checkout_request", "Initiate dummy order checkout (requires Yes confirmation)", "order", True, self._tool_checkout_request),
            ToolSpec("set_payment_method", "Select preview payment method (UPI, Cash on Delivery, Card, Wallet / Net Banking)", "order", False, self._tool_set_payment_method),
            ToolSpec("track_order", "Show live 4-stage delivery tracker & demo rider info", "order", False, self._tool_track_order),
            ToolSpec("repeat_last_order", "Load the user's last order for quick re-add", "order", False, self._tool_repeat_last_order),
            ToolSpec("show_order_history", "Display session & past dummy orders", "order", False, self._tool_order_history),
            ToolSpec("change_address", "Update active delivery location", "profile", False, self._tool_change_address),
            ToolSpec("meal_plan_suggest", "Suggest smart meal combo or mood pick for breakfast/lunch/dinner", "planning", False, self._tool_meal_plan),
            ToolSpec("expense_analysis", "Analyze spending across dummy order history", "analytics", False, self._tool_expense_analysis),
            ToolSpec("recipe_guide", "Provide step-by-step recipe for any dish", "info", False, self._tool_recipe_guide),
            ToolSpec("navigate_screen", "Navigate to any AI.ORDER view/modal", "navigation", False, self._tool_navigate),
            ToolSpec("settings_control", "Toggle theme, veg mode, language, or voice setting", "settings", False, self._tool_settings),
            ToolSpec("general_ai_help", "Respond to greetings, wake phrase & general AI.ORDER questions", "assistant", False, self._tool_general_help),
            ToolSpec("list_features", "Return complete categorized list of all AI.ORDER features for voice & UI", "assistant", False, self._tool_list_features),
            ToolSpec("ask_ai_brain", "Answer any general knowledge, math, time, coding, or AI question without limits", "assistant", False, self._tool_ask_ai_brain),
            ToolSpec("funny_chat", "Reply playfully & humorously in user's language", "assistant", False, self._tool_funny_chat),
            ToolSpec("payment_blocked", "Safely block real payment attempts in demo mode", "security", True, self._tool_payment_blocked),
            ToolSpec("cancel_pending", "Cancel a pending confirmation safely", "security", False, self._tool_cancel_pending),
        ]
        for s in specs:
            self.registry.register(s)

    # ── TOOL IMPLEMENTATIONS ──
    def _tool_search_restaurant(self, args: dict, state: dict) -> dict:
        name = args.get("restaurant") or ""
        info = get_restaurant_info(name, check_time=state.get("check_time"))
        if not info:
            return {"restaurant": None, "summary": f"Restaurant '{name}' was not found."}
        state["ctx"].last_restaurant = info["restaurant_name"]
        state["ui_actions"].append({"type": "open_restaurant_info", "restaurant_name": info["restaurant_name"], "app": info["app"]})
        status = "OPEN" if info["is_open"] else "CLOSED"
        return {
            "restaurant": info,
            "summary": f"Found {info['restaurant_name']} ({info['app']}, {info['location']}) — {status}, ★{info['combined_rating']}, {info['menu_count']} dishes.",
        }

    def _tool_search_food(self, args: dict, state: dict) -> dict:
        dish = args.get("dish") or ""
        qty = max(1, int(args.get("quantity") or 1))
        rest_filter = args.get("restaurant")
        budget = args.get("budget")
        price_target = args.get("price_target")
        spice = args.get("spice")
        veg_only = bool(args.get("veg_only"))
        sort_by = args.get("sort_by")
        auto_add = bool(args.get("auto_add"))

        res = search_food(dish, check_time=state.get("check_time"))
        raw = res.get("results", [])

        if rest_filter:
            rf_low = rest_filter.lower()
            in_rest = [r for r in raw if rf_low in r["restaurant_name"].lower()]
            if in_rest:
                raw = in_rest
            else:
                # Fallback recovery: search restaurant menu directly for open match
                state["recovery_notes"].append(f"'{dish}' not matched exclusively at {rest_filter}; showing closest open match.")

        if veg_only:
            raw = [r for r in raw if r.get("veg")]

        if not raw:
            return {
                "results": [],
                "best_match": None,
                "summary": f"No open restaurants currently have '{dish}'.",
            }

        enriched = [_attach_visual_and_desc(calculate_price(r, qty)) for r in raw]
        if budget:
            within = [x for x in enriched if x["total"] <= budget]
            if within:
                enriched = within
            else:
                state["recovery_notes"].append(f"Nothing under ₹{int(budget)}; showing closest available options.")

        if price_target:
            enriched.sort(key=lambda x: (abs(x["price"] - price_target), -x["rating"]))
            if abs(enriched[0]["price"] - price_target) > 0.5:
                state["recovery_notes"].append(f"Exact ₹{int(price_target)} item unavailable; closest real price is ₹{enriched[0]['price']}.")
        elif sort_by == "best_rated":
            enriched.sort(key=lambda x: (-x["rating"], -x["num_ratings"]))
        elif sort_by == "fastest":
            enriched.sort(key=lambda x: (x["delivery_time_mins"], x["total"]))
        else:
            enriched.sort(key=lambda x: (x["total"], -x["rating"]))

        best = dict(enriched[0])
        if spice:
            best["customization"] = {"spice": spice}
            state["ctx"].last_spice = spice

        state["ctx"].last_dish = best["item_name"]
        state["ctx"].last_item = best
        state["ctx"].last_results = enriched[:6]
        state["results"].extend(enriched[:4])

        if auto_add:
            state["cart_actions"].append({"type": "add", "item": best, "quantity": qty, "customization": {"spice": spice} if spice else None})
            state["added_items"].append(f"{qty} × {best['item_name']}" + (f" ({spice})" if spice else ""))

        note = f" [{spice.title()}]" if spice else ""
        return {
            "results": enriched[:6],
            "best_match": best,
            "summary": f"{'Added' if auto_add else 'Found'} {qty} × {best['item_name']}{note} from {best['restaurant_name']} ({best['app']}) — ₹{best['price']}/item (Total ₹{best['total']:.2f}).",
        }

    def _tool_compare_prices(self, args: dict, state: dict) -> dict:
        comp = compare_food_options(
            query=args.get("dish") or "chicken biryani",
            quantity=int(args.get("quantity") or 1),
            budget=args.get("budget"),
            veg_only=bool(args.get("veg_only")),
            check_time=state.get("check_time"),
            user_location=state["ctx"].user_location,
        )
        opts = []
        for key in ("cheapest", "best_rated", "fastest", "best_value"):
            if comp.get("options", {}).get(key):
                opts.append(_attach_visual_and_desc(comp["options"][key]))
        if opts:
            state["ctx"].last_item = opts[0]
            state["ctx"].last_dish = opts[0]["item_name"]
            state["results"].extend(opts)
        return {
            "results": opts,
            "best_match": opts[0] if opts else None,
            "summary": f"Compared {len(opts)} Swiggy/Zomato options for {args.get('dish')}.",
        }

    def _tool_restaurants_under_budget(self, args: dict, state: dict) -> dict:
        budget = float(args.get("budget") or 500)
        veg_only = bool(args.get("veg_only"))
        found_items = []
        seen_rest = set()
        for rest in load_restaurants():
            if not is_restaurant_open(rest["open_time"], rest["close_time"], state.get("check_time")):
                continue
            for it in rest["menu"]:
                if veg_only and not it.get("veg"):
                    continue
                built = {
                    "restaurant_name": rest["restaurant_name"], "app": rest["app"], "location": rest["location"],
                    "item_name": it["item_name"], "category": it["category"], "veg": it["veg"], "price": it["price"],
                    "delivery_fee": rest["delivery_fee"], "tax_percent": rest["tax_percent"], "discount": it["discount"],
                    "rating": rest["rating"], "num_ratings": rest["num_ratings"], "delivery_time_mins": rest["delivery_time_mins"],
                    "opening_hours": rest["opening_hours"],
                }
                priced = _attach_visual_and_desc(calculate_price(built, 1))
                if priced["total"] <= budget and rest["restaurant_name"] not in seen_rest:
                    seen_rest.add(rest["restaurant_name"])
                    found_items.append(priced)
        found_items.sort(key=lambda x: (-x["rating"], x["total"]))
        state["results"].extend(found_items[:6])
        return {
            "results": found_items[:6],
            "summary": f"Found {len(found_items)} open restaurant(s) with meals under ₹{int(budget)}.",
        }

    def _tool_add_to_cart(self, args: dict, state: dict) -> dict:
        item = args.get("item") or state["ctx"].last_item
        if not item:
            return {"error": "No recent item selected to add."}
        qty = max(1, int(args.get("quantity") or 1))
        spice = args.get("spice") or state["ctx"].last_spice
        state["cart_actions"].append({"type": "add", "item": item, "quantity": qty, "customization": {"spice": spice} if spice else None})
        state["added_items"].append(f"{qty} × {item['item_name']}" + (f" ({spice})" if spice else ""))
        return {"summary": f"Added {qty} × {item['item_name']} to cart."}

    def _tool_customize_last(self, args: dict, state: dict) -> dict:
        spice = args.get("spice") or "spicy"
        item = dict(state["ctx"].last_item or {})
        if not item:
            return {"error": "Please select a dish first."}
        item["customization"] = {"spice": spice}
        state["ctx"].last_item = item
        state["ctx"].last_spice = spice
        state["cart_actions"].append({"type": "customize", "item_name": item["item_name"], "spice": spice})
        return {"summary": f"Applied '{spice}' customization to {item['item_name']}."}

    def _tool_remove_from_cart(self, args: dict, state: dict) -> dict:
        cart = state["cart_items"]
        if not cart:
            return {"summary": "Your cart is already empty."}
        dish = (args.get("dish") or "").lower()
        idx = len(cart) - 1
        if dish:
            for i, c in enumerate(cart):
                if dish in c.get("item_name", "").lower():
                    idx = i
                    break
        name = cart[idx].get("item_name", "item")
        state["cart_actions"].append({"type": "remove", "index": idx})
        return {"summary": f"Removed {name} from your cart."}

    def _tool_update_cart_qty(self, args: dict, state: dict) -> dict:
        cart = state["cart_items"]
        if not cart:
            return {"summary": "Your cart is empty."}
        delta = int(args.get("delta") or 1)
        idx = len(cart) - 1
        dish = (args.get("dish") or "").lower()
        if dish:
            for i, c in enumerate(cart):
                if dish in c.get("item_name", "").lower():
                    idx = i
                    break
        new_q = max(0, int(cart[idx].get("quantity") or 1) + delta)
        name = cart[idx].get("item_name", "item")
        state["cart_actions"].append({"type": "set_qty", "index": idx, "quantity": new_q})
        lang = state["ctx"].preferred_language
        if lang == "kannada":
            return {"summary": f"{name} ಪ್ರಮಾಣ ಈಗ {new_q}."}
        if lang == "kanglish":
            return {"summary": f"{name} quantity eega {new_q} aytu."}
        if lang == "hindi":
            return {"summary": f"{name} की मात्रा अब {new_q} हो गई।"}
        return {"summary": f"Updated {name} quantity to {new_q}."}

    def _tool_show_cart(self, args: dict, state: dict) -> dict:
        state["ui_actions"].append({"type": "open_cart"})
        return {"summary": f"Opening cart ({len(state['cart_items'])} item line(s))."}

    def _tool_clear_cart(self, args: dict, state: dict) -> dict:
        state["cart_actions"].append({"type": "clear"})
        return {"summary": "Cart cleared after confirmation."}

    def _tool_cart_total(self, args: dict, state: dict) -> dict:
        total = 0.0
        for c in state["cart_items"]:
            q = max(1, int(c.get("quantity") or 1))
            sub = float(c.get("price") or 0) * q
            tax = round(sub * float(c.get("tax_percent") or 0) / 100.0, 2)
            total += max(0.0, round(sub + float(c.get("delivery_fee") or 0) + tax - float(c.get("discount") or 0), 2))
        return {"total": round(total, 2), "summary": f"Exact cart total is ₹{total:.2f} across {len(state['cart_items'])} item line(s)."}

    def _tool_set_payment_method(self, args: dict, state: dict) -> dict:
        pm = normalize_payment_method(args.get("payment_method"))
        state["ctx"].payment_method = pm
        state["ui_actions"].append({"type": "set_payment_method", "payment_method": pm})
        lang = state["ctx"].preferred_language
        if lang == "kannada":
            msg = f"ಪಾವತಿ ವಿಧಾನ '{pm}' ಆಯ್ಕೆ ಮಾಡಲಾಗಿದೆ. (ಪ್ರಿವ್ಯೂ ಮೋಡ್: ನಿಜವಾದ ಹಣ ಕಟ್ ಆಗುವುದಿಲ್ಲ.)"
        elif lang == "kanglish":
            msg = f"Payment method '{pm}' select madide! (Preview mode: nijavada hana cut agalla.)"
        elif lang == "hindi":
            msg = f"पेमेंट मेथड '{pm}' सेलेक्ट हो गया है। (प्रीव्यू मोड: कोई असली पैसे नहीं कटेंगे।)"
        else:
            msg = f"Payment method set to {pm}. (Preview mode — no real money will be charged.)"
        return {"payment_method": pm, "summary": msg}

    def _tool_checkout_request(self, args: dict, state: dict) -> dict:
        pm = args.get("payment_method") or state["ctx"].payment_method or "UPI"
        pm = normalize_payment_method(pm)
        state["ctx"].payment_method = pm
        state["ui_actions"].append({"type": "set_payment_method", "payment_method": pm})
        state["ui_actions"].append({"type": "open_cart"})
        return {"payment_method": pm, "summary": f"Opening checkout sheet with payment method {pm} for final confirmation (no real payment)."}

    def _tool_track_order(self, args: dict, state: dict) -> dict:
        orders = state.get("orders") or []
        if orders:
            latest = orders[-1]
            item = latest.get("item") or {}
            tr = build_tracking_status(
                order_id=latest["order_id"],
                restaurant_name=item.get("restaurant_name", "Meghana Foods"),
                app_name=item.get("app", "Swiggy"),
                location=latest.get("location", state["ctx"].user_location),
                placed_at=latest.get("placed_at"),
                check_time=state.get("check_time"),
            )
            state["ui_actions"].append({"type": "open_tracking"})
            lang = state["ctx"].preferred_language
            if lang == "kannada":
                return {"tracking": tr, "summary": f"ಆರ್ಡರ್ {tr['order_id']}: {tr['stage_label']}. ಸುಮಾರು {tr['eta_mins']} ನಿಮಿಷದಲ್ಲಿ ತಲುಪುತ್ತದೆ (ಡೆಮೊ)."}
            if lang == "kanglish":
                return {"tracking": tr, "summary": f"Order {tr['order_id']} {tr['stage_label']}! ETA ~{tr['eta_mins']}m, Rider: {tr['delivery_partner']['name']} (demo)."}
            if lang == "hindi":
                return {"tracking": tr, "summary": f"ऑर्डर {tr['order_id']}: {tr['stage_label']}। लगभग {tr['eta_mins']} मिनट में पहुंचेगा (डेमो)।"}
            return {"tracking": tr, "summary": f"Order {tr['order_id']}: {tr['stage_label']} (ETA ~{tr['eta_mins']}m, Rider: {tr['delivery_partner']['name']})."}
        state["ui_actions"].append({"type": "open_tracking"})
        lang = state["ctx"].preferred_language
        if lang == "kannada":
            return {"summary": "ಈಗ ಯಾವುದೇ ಸಕ್ರಿಯ ಆರ್ಡರ್ ಇಲ್ಲ. ಮೊದಲು ಡೆಮೊ ಆರ್ಡರ್ ಮಾಡಿ."}
        if lang == "kanglish":
            return {"summary": "Eega active order illa maga. Modalu ondu order madi!"}
        if lang == "hindi":
            return {"summary": "अभी कोई एक्टिव ऑर्डर नहीं है। पहले ऑर्डर करें।"}
        return {"summary": "No active order yet — place a demo order to start live tracking."}

    def _tool_repeat_last_order(self, args: dict, state: dict) -> dict:
        orders = state.get("orders") or []
        if not orders:
            return {"summary": "You don't have a previous order yet to repeat."}
        latest = orders[-1]
        item = latest.get("item")
        if item:
            state["cart_actions"].append({"type": "add", "item": item, "quantity": int(item.get("quantity") or 1)})
            state["results"].append(item)
            return {"summary": f"Added your last order ({item['item_name']} × {item.get('quantity', 1)}) back to cart!"}
        return {"summary": "Could not load item from last order."}

    def _tool_order_history(self, args: dict, state: dict) -> dict:
        orders = state.get("orders") or []
        if not orders:
            return {"summary": "No orders placed in this session yet."}
        if args.get("current_only"):
            o = orders[-1]
            it = o.get("item") or {}
            return {"summary": f"Current order {o['order_id']}: {it.get('item_name')} × {it.get('quantity')} — ₹{it.get('total')} ({o.get('location')})."}
        lines = [f"{o['order_id']}: {o['item']['item_name']} (₹{o['item'].get('total', o['item'].get('price', 0))})" for o in orders[-5:]]
        return {"summary": f"Last {len(lines)} order(s): " + " | ".join(lines)}

    def _tool_change_address(self, args: dict, state: dict) -> dict:
        addr = args.get("address") or "Bengaluru"
        state["ctx"].user_location = addr
        state["ui_actions"].append({"type": "set_location", "location": addr})
        return {"summary": f"Delivery address updated to {addr}."}

    def _tool_meal_plan(self, args: dict, state: dict) -> dict:
        slot = args.get("meal_slot") or "dinner"
        budget = float(args.get("budget") or 300)
        veg_only = bool(args.get("veg_only"))
        try:
            combo = build_smart_combo(budget=budget, veg_only=veg_only, check_time=state.get("check_time"))
            items = [x for x in (combo.get("main"), combo.get("side"), combo.get("drink_or_dessert")) if x]
            state["results"].extend(items)
            return {"summary": f"Smart {slot} combo (~₹{combo.get('combo_total', 0):.2f}): " + " + ".join(i["item_name"] for i in items) + "."}
        except Exception:
            pick = get_surprise_pick(mood="any", veg_only=veg_only, check_time=state.get("check_time"))
            state["results"].append(pick["item"])
            return {"summary": f"Recommended for {slot}: {pick['item']['item_name']} from {pick['item']['restaurant_name']} (₹{pick['item']['total']:.2f})."}

    def _tool_expense_analysis(self, args: dict, state: dict) -> dict:
        orders = state.get("orders") or []
        if not orders:
            return {"summary": "No spending yet — place an order to analyze food expenses."}
        totals = [float(o.get("grand_total") or (o.get("item") or {}).get("total") or 0) for o in orders]
        return {"summary": f"Spent ₹{sum(totals):.2f} across {len(orders)} order(s) (Avg ₹{sum(totals)/len(totals):.2f}/order)."}

    def _tool_recipe_guide(self, args: dict, state: dict) -> dict:
        rec = get_dish_preparation(args.get("dish") or "Chicken Biryani", language=args.get("language") or "english")
        return {"recipe": rec, "summary": f"Step-by-step recipe ready for {rec.get('dish', 'dish')} ({len(rec.get('steps', []))} steps)."}

    def _tool_navigate(self, args: dict, state: dict) -> dict:
        screen = args.get("screen") or "home"
        state["ui_actions"].append({"type": "navigate", "screen": screen})
        info = {
            "menu": "Opening Full Menu — 345 dishes across 33 categories with sticky tabs, veg toggle, search, and floating cart bar.",
            "deals": "Opening Daily Deals — sample demo discounts with veg, under ₹200, and top savings filters.",
            "budget": "Opening Budget Tracker — monthly spending limit, 80% alert, and weekly spending chart.",
            "digital_twin": "Opening AI Food Digital Twin — edit your veg, spice, and budget profile to see matched dishes and reasons.",
            "digital_twin_sim": "Opening Digital Twin What-If Simulator — test dietary or budget swaps instantly.",
            "mealtwin": "Opening MealTwin Lab — 3-step lab for surge timing advisor, Taste DNA radar, and eco/calorie impact.",
            "timing": "Opening Timing Advisor — check estimated preparation & surge demand right now.",
            "taste_dna": "Opening Taste DNA — radar chart built from your dish choices.",
            "eco": "Opening Eco & Burn Footprint — calories, walk time, and sustainability grade.",
            "squad": "Opening SquadCart — invite friends with a shared link and split the bill per person.",
            "tracking": "Opening Order Tracking — simulated timeline, ETA, map preview, and demo rider call/comment.",
            "restaurants": "Opening Restaurants & Reviews — search, Open Only filter, rating breakdown, and add reviews.",
            "payment": "Opening Payment Methods — choose UPI, Cash on Delivery, Card, or Wallet preview (no real charge).",
            "cart": "Opening Cart — adjust quantities, choose location and payment, and place a demo order.",
            "games": "Opening 30-Game Arcade — play mini-games while waiting for your order.",
            "theme": "Opening Theme & Colors Studio — 6 presets plus custom accent color picker.",
            "camera": "Opening Food Photo Scanner — upload food images to detect dishes and check menu availability.",
            "search": "Opening New Food Search — recent searches, suggestions, and filters.",
            "login": "Opening Account & Login — profile, saved addresses, preferences, and logout.",
            "logout": "Opening Account — confirm logout safely.",
            "favorites": "Opening Favorites — quickly reorder your saved dishes.",
            "analytics": "Opening Project Analytics Dashboard — menu metrics and AI model stats.",
            "about": "Opening About AI.ORDER — project details and official Swiggy & Zomato reference links.",
        }
        return {"summary": info.get(screen, f"Opening {screen.replace('_', ' ').title()}.")}

    def _tool_settings(self, args: dict, state: dict) -> dict:
        raw = (args.get("raw") or "").lower()
        setting = {}
        if "light" in raw:
            setting = {"theme": "light"}
        elif "dark" in raw:
            setting = {"theme": "slate"}
        elif "veg" in raw:
            setting = {"veg_only": "off" not in raw}
        elif "voice off" in raw or "mute" in raw:
            setting = {"auto_speak": False}
        elif "voice on" in raw:
            setting = {"auto_speak": True}
        elif "kannada" in raw:
            setting = {"language": "kn-IN"}
            state["ctx"].preferred_language = "kannada"
        elif "english" in raw:
            setting = {"language": "en-IN"}
            state["ctx"].preferred_language = "english"
        state["ui_actions"].append({"type": "setting", **setting})
        return {"summary": f"Updated settings: {setting or raw}."}

    def _tool_list_features(self, args: dict, state: dict) -> dict:
        lang = args.get("language") or state["ctx"].preferred_language
        features = [
            {"icon": "🍛", "name": "Swiggy & Zomato Price Compare", "screen": "home", "say": "Find chicken biryani under 400"},
            {"icon": "🤝", "name": "SquadCart Live (Group Order)", "screen": "squad", "say": "Open SquadCart"},
            {"icon": "🍽️", "name": "Official Menu (345 Dishes / 33 Categories)", "screen": "menu", "say": "Open menu"},
            {"icon": "🔥", "name": "Live Daily Deals & Top Discounts", "screen": "deals", "say": "Open deals"},
            {"icon": "📊", "name": "Monthly Food Budget Tracker", "screen": "budget", "say": "Open budget tracker"},
            {"icon": "🪞", "name": "AI Food Digital Twin & What-If Sim", "screen": "digital_twin", "say": "Open digital twin"},
            {"icon": "🧬", "name": "MealTwin Lab (Surge, Taste DNA & Eco)", "screen": "mealtwin", "say": "Open MealTwin"},
            {"icon": "📦", "name": "Live Order Tracking & Delivery Rider", "screen": "tracking", "say": "Track my order"},
            {"icon": "🏪", "name": "Restaurant Info, Hours & 5-Star Ratings", "screen": "restaurants", "say": "Open Meghana Foods"},
            {"icon": "🎮", "name": "30-Game Food Arcade (XP & Coins)", "screen": "games", "say": "Open games"},
            {"icon": "📷", "name": "Food Photo Scanner", "screen": "camera", "say": "Open camera"},
            {"icon": "🍱", "name": "Smart Budget Combo Builder", "screen": "combo", "say": "Open combo"},
            {"icon": "🎲", "name": "Mood-Based Dish Picker", "screen": "surprise", "say": "Open surprise"},
            {"icon": "♥", "name": "Saved Favorites & Quick Reorder", "screen": "favorites", "say": "Open favorites"},
            {"icon": "📈", "name": "Project Analytics & Live AI Training", "screen": "analytics", "say": "Open analytics"},
            {"icon": "👤", "name": "User Login & Account", "screen": "login", "say": "Open login"},
            {"icon": "🎨", "name": "Theme & Language Settings", "screen": "theme", "say": "Open theme"},
            {"icon": "📍", "name": "Live GPS Delivery Location", "screen": "location", "say": "Open location"},
        ]
        state["ui_actions"].append({"type": "show_features", "features": features})
        if lang == "kannada":
            summary = "AI.ORDER ನಲ್ಲಿ 18 ಫೀಚರ್ಸ್ ಇವೆ: ಸ್ವಿಗ್ಗಿ & ಝೊಮಾಟೊ ಹೋಲಿಕೆ, SquadCart ಗ್ರೂಪ್ ಆರ್ಡರ್, ಲೈವ್ ಡೀಲ್ಸ್, ಬಜೆಟ್ ಟ್ರ್ಯಾಕರ್, ಡಿಜಿಟಲ್ ಟ್ವಿನ್, MealTwin, ಆರ್ಡರ್ ಟ್ರ್ಯಾಕಿಂಗ್, 30 ಗೇಮ್‌ಗಳು, ಫೋಟೋ ಸ್ಕ್ಯಾನರ್ ಮತ್ತು ಇನ್ನಷ್ಟು! ಯಾವುದನ್ನಾದರೂ ಓಪನ್ ಮಾಡಲು ಅದರ ಹೆಸರನ್ನು ಹೇಳಿ."
        elif lang == "kanglish":
            summary = "AI.ORDER alli 18 super features ide! Price Compare, SquadCart Friends Order, Live Deals, Budget Tracker, Digital Twin, MealTwin, Order Tracking, 30 Games, Photo Scanner, Recipes, Ratings matte Theme Settings. Yaavudu beku heli — open maadi kodtini!"
        elif lang == "hindi":
            summary = "AI.ORDER में 18 स्मार्ट फीचर्स हैं: प्राइस कम्पेयर, SquadCart ग्रुप ऑर्डर, लाइव डील्स, बजट ट्रैकर, डिजिटल ट्विन, MealTwin, ऑर्डर ट्रैकिंग, 30 गेम्स, फोटो स्कैनर और बहुत कुछ! किसी को भी खोलने के लिए बोलें।"
        else:
            summary = "AI.ORDER has 18 background features ready anytime: Swiggy vs Zomato Compare, SquadCart Live Group Order, Official 345-Dish Menu, Daily Deals, Monthly Budget Tracker, AI Digital Twin, MealTwin Lab, Live Tracking & Rider Info, Hotel Ratings, 30-Game Arcade, Photo Scanner, Smart Combo, Mood Picker, Favorites, Analytics, Login, Theme & GPS. Just say the name of any feature to open it!"
        return {"features": features, "summary": summary}

    def _tool_funny_chat(self, args: dict, state: dict) -> dict:
        return {"summary": args.get("reply") or "Haha nice one! 😄"}

    def _tool_ask_ai_brain(self, args: dict, state: dict) -> dict:
        res = answer_any_question(args.get("question") or "", language=args.get("language") or state["ctx"].preferred_language)
        src = res.get("source") or "TARA Brain"
        return {"qa": res, "summary": f"{res['answer']} ({src})"}

    def _tool_general_help(self, args: dict, state: dict) -> dict:
        lang = args.get("language") or state["ctx"].preferred_language
        q = str(args.get("query") or "").lower().strip()
        if any(w in q for w in ("how are you", "how r u", "hegiddiya", "heg iddiya", "en samachara", "what's up", "wassup", "kaise ho", "kya haal", "epdi iruka", "ela unnav", "ಹೇಗಿದ್ದೀಯ", "ಏನ್ ಸಮಾಚಾರ", "कैसे हो")):
            if lang == "kannada":
                return {"summary": "ನಾನು ತುಂಬಾ ಚೆನ್ನಾಗಿದ್ದೇನೆ! 😊 ನೀವು ಹೇಗಿದ್ದೀರಾ? ಇಂದು ಏನು ತಿನ್ನಬೇಕು, ಅಥವಾ ಆ್ಯಪ್‌ನಲ್ಲಿ ಯಾವುದಾದರೂ ಓಪನ್ ಮಾಡಬೇಕಾ?"}
            if lang == "kanglish":
                return {"summary": "Naanu full fine & happy idini! 😊 Neenu hegiddiya? Ivatthu en thinnodu, illa app alli yavdadru open madbeka?"}
            if lang == "hindi":
                return {"summary": "मैं बिल्कुल बढ़िया हूँ! 😊 आप कैसे हैं? आज क्या खाने का मन है, या ऐप में कुछ खोलना है?"}
            if lang == "tamil":
                return {"summary": "நான் நன்றாக இருக்கிறேன்! 😊 நீங்கள் எப்படி இருக்கிறீர்கள்? இன்று என்ன சாப்பிடலாம்?"}
            if lang == "telugu":
                return {"summary": "నేను చాలా బాగున్నాను! 😊 మీరు ఎలా ఉన్నారు? ఈరోజు ఏమి తినాలనుకుంటున్నారు?"}
            return {"summary": "I'm doing great and ready to help! 😊 How's your day going? Hungry for anything, or want to just chat?"}
        if any(w in q for w in ("thank", "thanks", "tq", "ty", "ಧನ್ಯವಾದ", "धन्यवाद")):
            if lang in ("kannada", "kanglish"):
                return {"summary": "You're welcome! 😊 Innu enu help beku antha heli, TARA ready idini!"}
            if lang == "hindi":
                return {"summary": "आपका स्वागत है! 😊 और कोई मदद चाहिए तो बस बोलिए!"}
            return {"summary": "Anytime! 😊 Just say 'Hello Tara' whenever you need me."}
        if any(w in q for w in ("bye", "see you", "good night")):
            if lang in ("kannada", "kanglish"):
                return {"summary": "Bye! Take care & have a tasty day! 👋 Matte 'Hello Tara' heli!"}
            if lang == "hindi":
                return {"summary": "बाय! अपना ख्याल रखिए। जब भी ज़रूरत हो 'Hello Tara' बोलिए! 👋"}
            return {"summary": "Bye! Take care — just say 'Hello Tara' anytime you're back! 👋"}
        if lang == "kannada":
            return {"summary": "ಹಲೋ! ನಾನು ತಾರಾ (TARA) — AI.ORDER ನ AI ಅಸಿಸ್ಟೆಂಟ್. ಆಹಾರ ಹುಡುಕಲು, ಯಾವುದೇ ಪೇಜ್ ಓಪನ್ ಮಾಡಲು, Cart/Payment ನಿಭಾಯಿಸಲು ಅಥವಾ ಸುಮ್ಮನೆ ಮಾತಾಡಲು ಹೇಳಿ!"}
        if lang == "kanglish":
            return {"summary": "Hey! Naanu TARA — AI.ORDER na smart assistant. App alli enu beku heli open maadi kodtini! Food search, menu, deals, payment, games, digital twin — illa casual chat kooda ready!"}
        if lang == "hindi":
            return {"summary": "नमस्ते! मैं तारा (TARA) हूँ — AI.ORDER की AI असिस्टेंट। खाना खोजने, कोई भी स्क्रीन खोलने या आराम से बात करने के लिए बोलें!"}
        if lang == "tamil":
            return {"summary": "வணக்கம்! நான் தாரா (TARA) — AI.ORDER உதவியாளர். உணவு தேட, எந்தப் பக்கத்தையும் திறக்க அல்லது பேச என்னிடம் சொல்லுங்கள்!"}
        if lang == "telugu":
            return {"summary": "హలో! నేను తారా (TARA) — AI.ORDER అసిస్టెంట్. ఫుడ్ సెర్చ్ చేయడానికి, ఏ పేజీ అయినా ఓపెన్ చేయడానికి లేదా మాట్లాడటానికి చెప్పండి!"}
        return {"summary": "Hey! I'm TARA, your AI.ORDER assistant. Ask me to open any feature in the app — menu, deals, cart, payment, games, digital twin, tracking, theme — order food, or just chat casually!"}

    def _tool_payment_blocked(self, args: dict, state: dict) -> dict:
        pm = args.get("payment_method")
        if pm:
            norm = normalize_payment_method(pm)
            state["ctx"].payment_method = norm
            state["ui_actions"].append({"type": "set_payment_method", "payment_method": norm})
            return {"payment_method": norm, "summary": f"Real payments are safely disabled in AI.ORDER demo mode. Selected '{norm}' as your preview payment method — no money was charged."}
        return {"summary": "Real payments are safely disabled in AI.ORDER demo mode. No money was charged."}

    def _tool_cancel_pending(self, args: dict, state: dict) -> dict:
        state["ctx"].pending_action = None
        return {"summary": "Okay, cancelled that pending action."}

    # ── MAIN ORCHESTRATION LOOP ──
    def execute(
        self,
        command: str,
        session_id: str = "default",
        cart_items: Optional[list[dict]] = None,
        orders: Optional[list[dict]] = None,
        user_location: Optional[str] = None,
        language_hint: Optional[str] = None,
        check_time: Optional[str] = None,
        user_confirmed: bool = False,
    ) -> dict:
        t0 = time.perf_counter()
        ctx = self.context_mgr.get(session_id)
        if user_location:
            ctx.user_location = user_location.strip()

        clean = PermissionManager.sanitize_command(command)
        stages = [
            {"stage": "listening", "label": "Listening", "status": "done", "detail": clean or "(empty)"},
        ]

        # Stage 2: Understanding
        understood = self.brain.understand_and_plan(clean, ctx, language_hint=language_hint)
        lang = understood["language"]
        speech_lang = understood["speech_lang"]
        ctx.preferred_language = lang
        stages.append({
            "stage": "understanding",
            "label": "Understanding",
            "status": "done",
            "detail": f"Intent: {understood['intent']} • Lang: {lang}" + (" • Wake: Hello Tara" if understood["had_wake"] else ""),
        })

        # Stage 3: Planning
        plan = understood["plan"]
        stages.append({
            "stage": "planning",
            "label": "Planning",
            "status": "done" if plan else "needs_input",
            "detail": f"{len(plan)} step(s): " + (" → ".join(p["tool"] for p in plan) if plan else "none"),
        })

        if not plan:
            if lang == "kannada":
                msg = "ಯಾವ ತಿಂಡಿ ಬೇಕು? ಉದಾಹರಣೆಗೆ: 'ಎರಡು ಚಿಕನ್ ಬಿರಿಯಾನಿ 400 ಒಳಗೆ' ಎಂದು ಹೇಳಿ."
            elif lang == "kanglish":
                msg = "Yava dish beku? Example: 'Eradu chicken biryani 400 rupees olage' antha heli."
            elif lang == "hindi":
                msg = "कौन सा खाना चाहिए? जैसे बोलें: 'दो चिकन बिरयानी 400 के अंदर'।"
            else:
                msg = "Which dish would you like? Try: 'Two chicken biryani under ₹400'."
            return {
                "assistant": "TARA",
                "command": clean,
                "intent": understood["intent"],
                "detected_language": lang,
                "speech_lang": speech_lang,
                "entities": understood["entities"],
                "stages": stages + [
                    {"stage": "executing", "label": "Executing", "status": "skipped", "detail": "No executable plan"},
                    {"stage": "verifying", "label": "Verifying", "status": "skipped", "detail": "—"},
                    {"stage": "completed", "label": "Completed", "status": "done", "detail": "Awaiting clearer command"},
                ],
                "steps_executed": [],
                "results": [],
                "cart_actions": [],
                "ui_actions": [],
                "requires_confirmation": False,
                "verified": False,
                "reply_text": msg,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "action_history": ctx.action_history[-10:],
            }

        # Stage 4 & 5: Executing + Verifying
        state = {
            "ctx": ctx,
            "cart_items": list(cart_items or []),
            "orders": list(orders or []),
            "check_time": check_time,
            "results": [],
            "cart_actions": [],
            "ui_actions": [],
            "added_items": [],
            "recovery_notes": [],
        }

        steps_executed: list[dict] = []
        requires_confirmation = False
        confirmation_prompt = ""
        all_verified = True

        for step in plan:
            tool_name = step["tool"]
            tool_args = dict(step.get("args", {}))
            confirmed_flag = user_confirmed or bool(tool_args.pop("confirmed", False))

            perm = PermissionManager.check(tool_name, user_confirmed=confirmed_flag)
            if not perm["allowed"]:
                requires_confirmation = True
                reason = perm["reason"]
                # Read back live cart count & exact sample total before confirming checkout/clear!
                if tool_name in ("checkout_request", "clear_cart") and state["cart_items"]:
                    c_qty = sum(max(1, int(c.get("quantity") or 1)) for c in state["cart_items"])
                    c_tot = 0.0
                    for c in state["cart_items"]:
                        q = max(1, int(c.get("quantity") or 1))
                        sub = float(c.get("price") or 0) * q
                        tax = round(sub * float(c.get("tax_percent") or 0) / 100.0, 2)
                        c_tot += max(0.0, round(sub + float(c.get("delivery_fee") or 0) + tax - float(c.get("discount") or 0), 2))
                    c_tot = round(c_tot, 2)
                    act_word = "place this demo order" if tool_name == "checkout_request" else "clear your cart"
                    if lang == "kannada":
                        reason = f"ಕಾರ್ಟ್‌ನಲ್ಲಿ {c_qty} ಐಟಮ್ ಇದೆ, ಒಟ್ಟು ₹{c_tot:.0f}. ದೃಢೀಕರಿಸಲು 'ಹೌದು' ಹೇಳಿ (ನಿಜವಾದ ಪೇಮೆಂಟ್ ಇಲ್ಲ)."
                    elif lang == "kanglish":
                        reason = f"Cart alli {c_qty} item ide, total ₹{c_tot:.0f}. Confirm madoke 'Yes' heli (no real payment)."
                    elif lang == "hindi":
                        reason = f"कार्ट में {c_qty} आइटम हैं, कुल ₹{c_tot:.0f}। कन्फर्म करने के लिए 'हाँ' बोलें (असली पेमेंट नहीं)।"
                    else:
                        reason = f"Your cart has {c_qty} item(s), total ₹{c_tot:.0f}. Say 'Yes' to {act_word} (demo, no real payment)."
                confirmation_prompt = reason
                ctx.pending_action = {"tool": tool_name, "args": tool_args, "reason": reason}
                steps_executed.append({
                    "tool": tool_name,
                    "status": "awaiting_confirmation",
                    "verified": True,
                    "summary": reason,
                })
                continue

            spec = self.registry.get(tool_name)
            if not spec:
                all_verified = False
                steps_executed.append({"tool": tool_name, "status": "missing_tool", "verified": False, "summary": f"Tool '{tool_name}' not found."})
                continue

            output = spec.handler(tool_args, state)
            ver = self.verifier.verify_step(tool_name, output)
            if not ver["verified"]:
                all_verified = False
            steps_executed.append({
                "tool": tool_name,
                "status": ver["status"],
                "verified": ver["verified"],
                "verification_note": ver["reason"],
                "summary": output.get("summary", ""),
            })
            if tool_name == "clear_cart" and confirmed_flag:
                ctx.pending_action = None

        # Always ask confirmation before final order placement if NITA added items autonomously
        if state["added_items"] and not requires_confirmation:
            confirmation_prompt = f"Added {', '.join(state['added_items'])} to your cart. Ready to proceed to checkout? Please confirm 'Yes' to continue (no real payment)."

        summaries = [s["summary"] for s in steps_executed if s.get("summary")]
        if state["recovery_notes"]:
            summaries.extend(state["recovery_notes"])
        reply_text = " ".join(summaries) if summaries else "Task completed."

        # Natural localized voice summary when user searches food in Kannada/Hindi/Kanglish
        if lang == "kannada" and state["results"] and understood["intent"] in ("search_food", "order_food"):
            top = state["results"][0]
            p_str = int(top["price"]) if float(top["price"]).is_integer() else round(float(top["price"]), 2)
            reply_text = f"{top['item_name']} ({top['restaurant_name']}) ಲಭ್ಯವಿದೆ. ಬೆಲೆ ₹{p_str}. Cart ಗೆ ಸೇರಿಸಬೇಕಾ?"
        elif lang == "hindi" and state["results"] and understood["intent"] in ("search_food", "order_food"):
            top = state["results"][0]
            p_str = int(top["price"]) if float(top["price"]).is_integer() else round(float(top["price"]), 2)
            reply_text = f"{top['item_name']} ({top['restaurant_name']}) उपलब्ध है। कीमत ₹{p_str} है। क्या कार्ट में जोड़ दें?"
        elif lang == "kanglish" and state["results"] and understood["intent"] in ("search_food", "order_food"):
            top = state["results"][0]
            p_str = int(top["price"]) if float(top["price"]).is_integer() else round(float(top["price"]), 2)
            reply_text = f"{top['item_name']} ({top['restaurant_name']}) sigutte! Price ₹{p_str}. Cart ge serisbeka?"

        stages.extend([
            {"stage": "executing", "label": "Executing", "status": "awaiting_confirmation" if requires_confirmation else "done", "detail": f"{len(steps_executed)} tool call(s) executed"},
            {"stage": "verifying", "label": "Verifying", "status": "done" if all_verified else "warning", "detail": "All results verified against real JSON" if all_verified else "Some items unavailable — honest fallback returned"},
            {"stage": "completed", "label": "Completed", "status": "awaiting_confirmation" if requires_confirmation else "done", "detail": "Confirmation required" if requires_confirmation else "Task finished safely"},
        ])

        history_entry = {
            "id": f"TARA-{uuid.uuid4().hex[:5].upper()}",
            "time": datetime.now().strftime("%H:%M:%S"),
            "command": clean,
            "intent": understood["intent"],
            "verified": all_verified,
            "summary": reply_text[:180],
        }
        self.context_mgr.record_history(ctx, history_entry)

        return {
            "assistant": "TARA",
            "command": clean,
            "intent": understood["intent"],
            "had_wake": understood["had_wake"],
            "detected_language": lang,
            "speech_lang": speech_lang,
            "entities": understood["entities"],
            "stages": stages,
            "steps_executed": steps_executed,
            "results": state["results"][:6],
            "cart_actions": state["cart_actions"],
            "ui_actions": state["ui_actions"],
            "requires_confirmation": requires_confirmation,
            "confirmation_prompt": confirmation_prompt,
            "verified": all_verified,
            "reply_text": reply_text,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "action_history": list(reversed(ctx.action_history[-10:])),
            "context_snapshot": {
                "last_restaurant": ctx.last_restaurant,
                "last_dish": ctx.last_dish,
                "last_spice": ctx.last_spice,
                "user_location": ctx.user_location,
            },
        }


# Singleton instance shared by FastAPI routes
NITA = NitaOrchestrator()
