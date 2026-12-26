"""
Complete AI-Powered Multilingual Voice Ordering Engine.

Supports 11+ languages natively (plus Romanized Kanglish & Hinglish):
  English, Kannada, Hindi, Telugu, Tamil, Malayalam, Marathi, Bengali,
  Gujarati, Punjabi, Urdu (+ optional AI fallback via ai_parser.py when keyed).

Strict honesty rules:
  - NEVER invents availability, prices, discounts, or restaurant names.
  - All food lookups hit the real dummy Swiggy & Zomato JSON menus via search/pricing.
  - Checkout requests ask for explicit user confirmation before placing any order.
"""

from __future__ import annotations

import re
from typing import Optional

from image_search import _attach_visual_and_desc
from pricing import calculate_price
from search import search_food

# Official preview payment methods (NO real card/PIN/bank details collected)
PAYMENT_METHODS: list[str] = [
    "UPI",
    "Cash on Delivery",
    "Card",
    "Wallet / Net Banking",
]


def normalize_payment_method(value: Optional[str]) -> str:
    """Normalize any user/client payment method string to one of PAYMENT_METHODS."""
    raw = (value or "").strip().lower()
    if not raw:
        return "UPI"
    if any(k in raw for k in ("cod", "cash", "ನಗದು", "ಕ್ಯಾಶ್", "कैश", "नकद", "క్యాష్", "ரொக்கம்", "ക്യാഷ്")):
        return "Cash on Delivery"
    if any(k in raw for k in ("wallet", "net bank", "netbank", "amazon pay", "ವಾಲೆಟ್", "ನೆಟ್ ಬ್ಯಾಂಕಿಂಗ್", "वॉलेट", "नेट बैंकिंग", "వాలెట్", "வாலட்", "വാലറ്റ്")):
        return "Wallet / Net Banking"
    if any(k in raw for k in ("card", "debit", "credit", "visa", "master", "rupay", "ಕಾರ್ಡ್", "कार्ड", "కార్డ్", "கார்டு", "കാർഡ്")):
        return "Card"
    if any(k in raw for k in ("upi", "gpay", "google pay", "phonepe", "phone pe", "paytm", "bhim", "ಯುಪಿಐ", "ಜಿಪೇ", "ಫೋನ್‌ಪೇ", "यूपीआई", "జీపే", "யூபிஐ", "യുപിഐ")):
        return "UPI"
    return "UPI"


def detect_payment_method(text: str) -> Optional[str]:
    """Detect an explicitly spoken payment method in EN/KN/Kanglish/HI/TE/TA/ML."""
    low = (text or "").strip().lower()
    if not low:
        return None
    if re.search(r"\b(?:cod|cash on delivery|pay on delivery|hand cash|cash payment|by cash|with cash|in cash)\b", low) or any(
        k in low for k in ("ಕ್ಯಾಶ್ ಆನ್ ಡೆಲಿವರಿ", "ಕ್ಯಾಶ್", "ನಗದು", "कैश ऑन डिलीवरी", "नकद", "క్యాష్ ఆన్ డెలివరీ", "ரொக்கம்", "ക്യാഷ് ഓൺ ഡെലിവറി")
    ):
        return "Cash on Delivery"
    if re.search(r"\b(?:wallet|net\s*banking|online banking|amazon pay|mobikwik|freecharge)\b", low) or any(
        k in low for k in ("ವಾಲೆಟ್", "ನೆಟ್ ಬ್ಯಾಂಕಿಂಗ್", "वॉलेट", "नेट बैंकिंग", "వాలెట్", "வாலட்", "വാലറ്റ്")
    ):
        return "Wallet / Net Banking"
    if re.search(r"\b(?:debit card|credit card|card payment|by card|with card|via card|use card|select card|visa|mastercard|rupay)\b", low) or any(
        k in low for k in ("ಕಾರ್ಡ್", "कार्ड", "కార్డ్", "கார்டு", "കാർഡ്")
    ):
        return "Card"
    if re.search(r"\b(?:upi|gpay|google pay|phone\s*pe|paytm|bhim)\b", low) or any(
        k in low for k in ("ಯುಪಿಐ", "ಜಿಪೇ", "ಫೋನ್‌ಪೇ", "ಪೇಟಿಎಂ", "यूपीआई", "गूगल पे", "फोनपे", "पेटीएम", "యూపీఐ", "జీపే", "யூபிஐ", "യുപിഐ")
    ):
        return "UPI"
    return None


def _payment_reply(lang: str, method: str) -> str:
    """Friendly confirmation message confirming selected preview payment mode."""
    if lang == "kannada":
        return f"ಪಾವತಿ ವಿಧಾನ '{method}' ಆಯ್ಕೆ ಮಾಡಲಾಗಿದೆ. (ಪ್ರಿವ್ಯೂ ಮೋಡ್: ಯಾವುದೇ ನಿಜವಾದ ಹಣ ಕಟ್ ಆಗುವುದಿಲ್ಲ.)"
    if lang == "kanglish":
        return f"Payment method '{method}' select agide! (Preview mode: nijavada hana cut agalla.)"
    if lang == "hindi":
        return f"पेमेंट मेथड '{method}' सेलेक्ट हो गया है। (प्रीव्यू मोड: कोई असली पैसे नहीं कटेंगे।)"
    if lang == "tamil":
        return f"கட்டண முறை '{method}' தேர்ந்தெடுக்கப்பட்டது. (முன்னோட்ட முறை: உண்மையான பணம் எடுக்கப்படாது.)"
    if lang == "telugu":
        return f"పేమెంట్ విధానం '{method}' ఎంపిక చేయబడింది. (ప్రివ్యూ మోడ్: నిజమైన డబ్బు కట్ అవ్వదు.)"
    return f"Payment method set to '{method}'. (Preview mode — no real money will be charged.)"


# BCP-47 speech recognition & text-to-speech locales
LANG_TO_BCP47: dict[str, str] = {
    "english": "en-IN",
    "kannada": "kn-IN",
    "kanglish": "kn-IN",
    "hindi": "hi-IN",
    "hinglish": "hi-IN",
    "telugu": "te-IN",
    "tamil": "ta-IN",
    "malayalam": "ml-IN",
    "marathi": "mr-IN",
    "bengali": "bn-IN",
    "gujarati": "gu-IN",
    "punjabi": "pa-IN",
    "urdu": "ur-PK",
}

BCP47_TO_LANG: dict[str, str] = {
    "en": "english",
    "kn": "kannada",
    "hi": "hindi",
    "te": "telugu",
    "ta": "tamil",
    "ml": "malayalam",
    "mr": "marathi",
    "bn": "bengali",
    "gu": "gujarati",
    "pa": "punjabi",
    "ur": "urdu",
}

# Language-specific number words (supports natural speech across all 11 languages)
NUMBER_MAP: dict[str, int] = {
    # English
    "one": 1, "single": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    # Kannada / Kanglish
    "ಒಂದು": 1, "ondu": 1, "ಎರಡು": 2, "eradu": 2, "ಮೂರು": 3, "mooru": 3, "ನಾಲ್ಕು": 4, "naalku": 4, "ಐದು": 5, "aidu": 5,
    # Hindi / Hinglish / Marathi
    "एक": 1, "ek": 1, "दो": 2, "do": 2, "दोन": 2, "तीन": 3, "teen": 3, "चार": 4, "char": 4, "पांच": 5, "पाँच": 5, "paanch": 5, "पाच": 5,
    # Telugu
    "ఒక": 1, "ఒకటి": 1, "okati": 1, "రెండు": 2, "rendu": 2, "మూడు": 3, "moodu": 3, "నాలుగు": 4, "naalugu": 4, "ఐదు": 5, "aidu_te": 5,
    # Tamil
    "ஒரு": 1, "ஒன்று": 1, "onru": 1, "இரண்டு": 2, "irandu": 2, "மூன்று": 3, "moondru": 3, "நான்கு": 4, "naangu": 4, "ஐந்து": 5, "aindhu": 5,
    # Malayalam
    "ഒരു": 1, "ഒന്ന്": 1, "onnu": 1, "രണ്ട്": 2, "randu": 2, "മൂന്ന്": 3, "നാല്": 4, "naalu": 4, "അഞ്ച്": 5, "anju": 5,
    # Bengali
    "এক": 1, "একটা": 1, "একটি": 1, "দুই": 2, "দুটো": 2, "তিন": 3, "চার": 4, "পাঁচ": 5,
    # Gujarati
    "એક": 1, "બે": 2, "ત્રણ": 3, "ચાર": 4, "પાંચ": 5,
    # Punjabi
    "ਇੱਕ": 1, "ਇਕ": 1, "ਦੋ": 2, "ਤਿੰਨ": 3, "ਚਾਰ": 4, "ਪੰਜ": 5,
    # Urdu
    "ایک": 1, "دو": 2, "تین": 3, "چار": 4, "پانچ": 5,
}

# Multilingual dish phrase -> canonical English search query
DISH_PHRASE_MAP: list[tuple[str, str]] = [
    # Chicken Biryani
    ("ಚಿಕನ್ ಬಿರಿಯಾನಿ", "chicken biryani"), ("ಕೋಳಿ ಬಿರಿಯಾನಿ", "chicken biryani"),
    ("चिकन बिरयानी", "chicken biryani"), ("मुर्ग बिरयानी", "chicken biryani"),
    ("சிக்கன் பிரியாணி", "chicken biryani"), ("చికెన్ బిర్యానీ", "chicken biryani"),
    ("ചിക്കൻ ബിരിയാണി", "chicken biryani"), ("মুরগির বিরিয়ানি", "chicken biryani"),
    ("চিকেন বিরিয়ানি", "chicken biryani"), ("ચિકન બિરયાની", "chicken biryani"),
    ("ਚਿਕਨ ਬਿਰਯਾਨੀ", "chicken biryani"), ("چکن بریانی", "chicken biryani"),
    ("koli biryani", "chicken biryani"),
    # Veg Biryani
    ("ವೆಜ್ ಬಿರಿಯಾನಿ", "veg biryani"), ("वेज बिरयानी", "veg biryani"),
    ("வெஜ் பிரியாணி", "veg biryani"), ("వెజ్ బిర్యానీ", "veg biryani"),
    ("വെജ് ബിരിയാണി", "veg biryani"), ("ভেজ বিরিয়ানি", "veg biryani"),
    ("વેજ બિરયાની", "veg biryani"), ("ਵੈਜ ਬਿਰਯਾਨੀ", "veg biryani"),
    ("ویج بریانی", "veg biryani"),
    # Egg Biryani
    ("ಎಗ್ ಬಿರಿಯಾನಿ", "egg biryani"), ("ಮೊಟ್ಟೆ ಬಿರಿಯಾನಿ", "egg biryani"),
    ("अंडा बिरयानी", "egg biryani"), ("முட்டை பிரியாணி", "egg biryani"),
    ("గుడ్డు బిర్యానీ", "egg biryani"), ("motte biryani", "egg biryani"),
    ("anda biryani", "egg biryani"),
    # Biryani generic
    ("ಬಿರಿಯಾನಿ", "biryani"), ("बिरयानी", "biryani"), ("பிரியாணி", "biryani"),
    ("బిర్యానీ", "biryani"), ("ബിരിയാണി", "biryani"), ("বিরিয়ানি", "biryani"),
    ("બિરયાની", "biryani"), ("ਬਿਰਯਾਨੀ", "biryani"), ("بریانی", "biryani"),
    # Masala Dosa / Dosa
    ("ಮೈಸೂರು ಮಸಾಲೆ ದೋಸೆ", "mysore masala dosa"), ("ಮಸಾಲೆ ದೋಸೆ", "masala dosa"), ("ಮಸಾಲಾ ದೋಸೆ", "masala dosa"),
    ("ಬೆಣ್ಣೆ ಮಸಾಲೆ ದೋಸೆ", "benne masala dosa"), ("ಸೆಟ್ ದೋಸೆ", "set dosa"), ("ನೀರ್ ದೋಸೆ", "neer dosa"),
    ("मसाला डोसा", "masala dosa"), ("மசாலா தோசை", "masala dosa"),
    ("మసాలా దోసె", "masala dosa"), ("మసాలా దోశ", "masala dosa"),
    ("മസാല ദോശ", "masala dosa"), ("মসালা দোসা", "masala dosa"),
    ("મસાલા ઢોસા", "masala dosa"), ("ਮਸਾਲਾ ਡੋਸਾ", "masala dosa"),
    ("مسالہ ڈوسہ", "masala dosa"), ("masale dose", "masala dosa"),
    ("ದೋಸೆ", "dosa"), ("डोसा", "dosa"), ("தோசை", "dosa"), ("దోసె", "dosa"), ("ദോശ", "dosa"),
    # Idli / Vada / Ragi Mudde / Jolada Rotti / Bisi Bele Bath
    ("ರಾಗಿ ಮುದ್ದೆ", "ragi mudde"), ("ಜೋಳದ ರೊಟ್ಟಿ", "jolada rotti"),
    ("ಬಿಸಿ ಬೇಳೆ ಬಾತ್", "bisi bele bath"), ("ಬಿಸಿಬೇಳೆ ಬಾತ್", "bisi bele bath"),
    ("ಇಡ್ಲಿ", "idli"), ("इडली", "idli"), ("இட்லி", "idli"), ("ఇడ్లీ", "idli"), ("ഇഡ്ഡലി", "idli"),
    ("ವಡೆ", "vada"), ("वड़ा", "vada"), ("வடை", "vada"), ("వడ", "vada"),
    # Popular Fast Food & North Indian & Drinks
    ("ಪನ್ನೀರ್ ಬಟರ್ ಮಸಾಲ", "paneer butter masala"), ("पनीर बटर मसाला", "paneer butter masala"),
    ("ಪನ್ನೀರ್", "paneer butter masala"), ("पनीर", "paneer butter masala"),
    ("ಪೀಜಾ", "pizza"), ("ಪಿಜ್ಜಾ", "pizza"), ("पिज़्ज़ा", "pizza"), ("पिज्जा", "pizza"), ("பீட்சா", "pizza"), ("పిజ్జా", "pizza"),
    ("ಬರ್ಗರ್", "burger"), ("बर्गर", "burger"), ("பர்கர்", "burger"), ("బర్గర్", "burger"),
    ("ಗೋಬಿ ಮಂಚೂರಿಯನ್", "gobi manchurian"), ("ಗೋಬಿ", "gobi manchurian"), ("गोबी मंचूरियन", "gobi manchurian"),
    ("ನೂಡಲ್ಸ್", "noodles"), ("नूडल्स", "noodles"), ("நூடுல்ஸ்", "noodles"), ("నూడుల్స్", "noodles"),
    ("ಫ್ರೈಡ್ ರೈಸ್", "fried rice"), ("फ्राइड राइस", "fried rice"),
    ("ಪಲಾವ್", "veg pulao"), ("पुलाव", "veg pulao"), ("புலாவ்", "veg pulao"),
    ("ಪಾನಿ ಪುರಿ", "pani puri"), ("पानी पूरी", "pani puri"), ("ಮಸಾಲಾ ಪುರಿ", "masala puri"),
    ("ಸಮೋಸ", "samosa"), ("समोसा", "samosa"),
    ("ಫಿಲ್ಟರ್ ಕಾಫಿ", "filter coffee"), ("ಕಾಫಿ", "coffee"), ("कॉफी", "coffee"), ("காபி", "coffee"), ("కాఫీ", "coffee"),
    ("ಚಹಾ", "masala chai"), ("ಟೀ", "masala chai"), ("चाय", "masala chai"), ("டீ", "masala chai"), ("టీ", "masala chai"),
    ("ಐಸ್ ಕ್ರೀಮ್", "ice cream"), ("आइसक्रीम", "ice cream"), ("ಮೈಸೂರು ಪಾಕ್", "mysore pak"),
    ("ಸ್ಯಾಂಡ್‌ವಿಚ್", "sandwich"), ("सैंडविच", "sandwich"),
    ("ಚಪಾತಿ", "roti"), ("रोटी", "roti"), ("नान", "naan"),
    ("ಮಟನ್ ಬಿರಿಯಾನಿ", "mutton biryani"), ("मटन बिरयानी", "mutton biryani"),
    ("ಫಿಶ್ ಕರಿ", "fish curry"), ("मछली करी", "fish curry"),
    ("ಪರೋಟ", "parotta"), ("पराठा", "paratha"),
]

# Marathi words distinguishing Devanagari Marathi from Hindi
MARATHI_MARKERS = {"मला", "आहे", "हवे", "हवी", "पाहिजे", "दोन", "होय", "नाही", "काढा", "सांगा", "दाखवा", "रिकामी", "एकूण", "किंमत", "जोडा"}


def detect_voice_language(text: str, hint: Optional[str] = None) -> str:
    """Detect language from Unicode script + lexical clues across 11+ languages."""
    raw = (text or "").strip()
    if re.search(r"[\u0C80-\u0CFF]", raw):
        return "kannada"
    if re.search(r"[\u0C00-\u0C7F]", raw):
        return "telugu"
    if re.search(r"[\u0B80-\u0BFF]", raw):
        return "tamil"
    if re.search(r"[\u0D00-\u0D7F]", raw):
        return "malayalam"
    if re.search(r"[\u0980-\u09FF]", raw):
        return "bengali"
    if re.search(r"[\u0A80-\u0AFF]", raw):
        return "gujarati"
    if re.search(r"[\u0A00-\u0A7F]", raw):
        return "punjabi"
    if re.search(r"[\u0600-\u06FF]", raw):
        return "urdu"
    if re.search(r"[\u0900-\u097F]", raw):
        tokens = set(re.findall(r"[\u0900-\u097F]+", raw))
        if tokens & MARATHI_MARKERS:
            return "marathi"
        if hint and hint.lower().startswith("mr"):
            return "marathi"
        return "hindi"

    # Romanized Kanglish / Hinglish clues
    toks = set(re.findall(r"[a-z]+", raw.lower()))
    if toks & {"eradu", "ondu", "mooru", "naalku", "beku", "kodi", "olage", "serisi", "tege", "haaku", "nange", "madi", "eshtu", "torsi", "khali", "beda", "haudu", "oota"}:
        return "kanglish"
    if toks & {"chahiye", "karo", "dikhao", "khali", "hatao", "andar", "mujhe", "kitna", "daalo", "jodo", "haan", "nahi", "bhai"}:
        return "hinglish"

    if hint:
        prefix = hint.lower().split("-")[0]
        if prefix in BCP47_TO_LANG:
            return BCP47_TO_LANG[prefix]
    return "english"


def _extract_quantity(text: str) -> int:
    m = re.search(r"\b([1-9]\d?)\b", text)
    if m:
        return max(1, min(20, int(m.group(1))))
    low = text.lower()
    for word, val in NUMBER_MAP.items():
        if word.isascii():
            if re.search(rf"\b{re.escape(word)}\b", low) and word not in ("a", "an"):
                return val
        elif word in text:
            return val
    return 1


def _extract_budget(text: str) -> Optional[float]:
    patterns = [
        r"(?:under|below|within|max|less than|olage|ಒಳಗೆ|के अंदर|लोपु|లోపు|க்குள்|നുള്ളിൽ)\s*(?:rs\.?|₹|inr)?\s*(\d{2,5})",
        r"(?:rs\.?|₹)\s*(\d{2,5})\s*(?:olage|ಒಳಗೆ|के अंदर|లోపు|க்குள்|under|max|only)?",
        r"(\d{2,5})\s*(?:rupees|rs|₹|ರೂಪಾಯಿ|रुपये|ரூபாய்|రూపాయలు|olage|ಒಳಗೆ|ke andar|के अंदर)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            try:
                val = float(m.group(1))
                if 20 <= val <= 5000:
                    return val
            except ValueError:
                pass
    return None


def _extract_dish_query(text: str) -> Optional[str]:
    low = text.lower().strip()
    # 1. Exact phrase mapping for regional languages (longest first)
    for phrase, english_dish in DISH_PHRASE_MAP:
        if phrase.lower() in low or phrase in text:
            return english_dish

    # 2. English / Kanglish / Hinglish clean-up fallback
    if re.search(r"[a-z]{3,}", low):
        noise = {
            "i", "want", "to", "order", "please", "give", "me", "find", "search", "show",
            "get", "need", "have", "can", "you", "buy", "some", "a", "an", "the", "of",
            "under", "below", "within", "max", "budget", "rs", "inr", "rupees", "only",
            "veg", "non", "nonveg", "from", "swiggy", "zomato", "on", "in", "for", "my",
            "cart", "add", "this", "item", "beku", "kodi", "nange", "olage", "chahiye",
            "mujhe", "ek", "do", "teen", "ondu", "eradu", "mooru", "one", "two", "three",
            "four", "five", "plate", "plates", "qty", "quantity", "is", "available", "there",
            "how", "much", "price", "cost",
        }
        cleaned = re.sub(r"[^a-z\s]", " ", low)
        words = [w for w in cleaned.split() if w not in noise and len(w) >= 2]
        if words:
            return " ".join(words[:4])
    return None


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    low = text.lower()
    for term in terms:
        if term.isascii():
            if re.search(rf"\b{re.escape(term)}\b", low):
                return True
        elif term in text:
            return True
    return False


def detect_voice_action(text: str, awaiting_add_confirm: bool = False) -> str:
    """Classify natural voice utterance into cart management, confirmation, or food search."""
    low = text.lower().strip()
    if not low:
        return "unclear"

    # Cart actions checked BEFORE generic food search
    if _has_any(text, ("clear cart", "clear my cart", "empty cart", "empty my cart", "delete all", "ಖಾಲಿ", "empty", "खाली करो", "காலி", "ఖాళీ", "ശൂന്യ", "रिकामी", "খালি", "ખાલી", "ਖਾਲੀ", "خالی")):
        if _has_any(text, ("cart", "ಕಾರ್ಟ್", "कार्ट", "கார்ட்", "కార్ట్", "കാർട്ട്", "কার্ট", "કાર્ટ", "ਕਾਰਟ", "کارٹ", "bag", "basket", "all", "ella")):
            return "clear_cart"

    if _has_any(text, ("proceed to checkout", "checkout", "place order", "place my order", "pay now", "buy now", "ಚೆಕ್‌ಔಟ್", "चेकआउट", "செக் அவுట్", "చెక్అవుట్", "చెక్ అవుట్", "ചെക്ക്ഔട്ട്", "চেকআউট", "ચેકઆઉટ", "ਚੈੱਕਆਊਟ", "چیک آؤٹ")):
        return "checkout"

    if detect_payment_method(text) and not _has_any(text, ("biryani", "dosa", "idli", "pizza", "burger", "noodles", "roti", "rotti", "rice", "curry", "tea", "coffee", "juice")):
        return "set_payment"

    if _has_any(text, ("total price", "total cost", "total amount", "grand total", "how much is my cart", "cart total", "bill", "ಒಟ್ಟು ಬೆಲೆ", "ಮೊತ್ತ", "कुल कीमत", "कुल बिल", "மொத்த விலை", "మొత్తం ధర", "ആകെ വില", "एकूण किंमत", "মোট দাম", "કુલ કિંમત", "ਕੁੱਲ ਕੀਮਤ", "کل قیمت", "eshtu", "kitna")):
        if _has_any(text, ("total", "bill", "cart", "price", "amount", "ಒಟ್ಟು", "कुल", "மொத்த", "మొత్తం", "ആകെ", "एकूण", "মোট", "કુલ", "ਕੁੱਲ", "کل", "eshtu", "kitna")):
            return "total_price"

    if _has_any(text, ("show cart", "show my cart", "open cart", "view cart", "what is in my cart", "my cart", "ಕಾರ್ಟ್ ತೋರಿಸಿ", "ಕಾರ್ಟ್ ತೆರೆಯಿರಿ", "कार्ट दिखाओ", "कार्ट दिखाएं", "கார்ட் காட்டு", "కార్ట్ చూపించు", "കാർട്ട് കാണിക്കൂ", "कार्ट दाखवा", "কার্ট দেখাও", "કાર્ટ બતાવો", "ਕਾਰਟ ਦਿਖਾਓ", "کارٹ دکھاؤ")):
        return "show_cart"

    if _has_any(text, ("increase quantity", "increase qty", "add one more", "one more", "plus one", "increase", "ಜಾಸ್ತಿ", "ಹೆಚ್ಚಿಸಿ", "बढ़ाओ", "ज़्यादा", "அதிக", "పెంచండి", "കൂട്ടൂ", "वाढवा", "বাড়াও", "વધારો", "ਵਧਾਓ", "بڑھاؤ")):
        return "increase_qty"

    if _has_any(text, ("decrease quantity", "decrease qty", "reduce quantity", "one less", "minus one", "decrease", "reduce", "ಕಡಿಮೆ", "ಇಳಿಸಿ", "कम करो", "घटाओ", "குறை", "తగ్గించండి", "കുറയ്ക്കൂ", "कमी करा", "কমাও", "ઘટાડો", "ਘਟਾਓ", "کم کرو")):
        return "decrease_qty"

    if _has_any(text, ("remove", "delete", "drop", "take out", "ತೆಗೆ", "ತೆಗೆದುಹಾಕಿ", "ಹಾಕಬೇಡಿ", "हटाओ", "निकालो", "நீக்கு", "నీక", "తీసివేయండి", "తీసేయండి", "ഒഴിവാക്കൂ", "काढा", "সরাও", "દૂર કરો", "ਹਟਾਓ", "ہٹاؤ")):
        return "remove_from_cart"

    if _has_any(text, ("add to cart", "add this item", "add this", "add it", "put in cart", "add into cart", "ಸೇರಿಸಿ", "serisi", "serisu", "जोड़ो", "डालो", "சேர்", "చేర్చండి", "యాడ్ చేయండి", "ചേർക്കൂ", "जोडा", "যোগ করো", "ઉમેરો", "ਜੋੜੋ", "شامل کریں")):
        if not re.search(r"(?:want|order|beku|chahiye|வேண்டும்|కావాలి)", low):
            return "add_to_cart"

    # Follow-up confirmation ("Yes" -> add last offered dish to cart)
    if awaiting_add_confirm:
        if _has_any(text, ("yes", "yeah", "yep", "sure", "ok", "okay", "add", "haudu", "ಹೌದು", "ಸರಿ", "haan", "हाँ", "जी", "ஆம்", "సరే", "అవును", "അതെ", "होय", "হ্যাঁ", "હા", "ਹਾਂ", "جی ہاں", "ہاں")):
            return "confirm_yes"
        if _has_any(text, ("no", "nope", "cancel", "beda", "ಬೇಡ", "ಇಲ್ಲ", "nahi", "नहीं", "வேண்டாம்", "వద్దు", "വേണ്ട", "नाही", "না", "ના", "ਨਹੀਂ", "نہیں")):
            return "confirm_no"

    return "search_food"


def _msg(lang: str, key: str, **kw) -> str:
    """Native-script voice assistant replies across 11+ languages."""
    dish = kw.get("dish", "Item")
    price = kw.get("price", 0)
    price_str = f"{int(price) if float(price).is_integer() else round(float(price), 2)}"
    qty = kw.get("qty", 1)
    total = kw.get("total", 0)
    total_str = f"{int(total) if float(total).is_integer() else round(float(total), 2)}"

    templates: dict[str, dict[str, str]] = {
        "english": {
            "found": f"{dish} is available. Price is {price_str} rupees. Should I add it to your cart?",
            "not_found": f"Sorry, {dish} is currently not available in open restaurants.",
            "added": f"Added {qty} {dish} to your cart. Cart total is {total_str} rupees.",
            "removed": f"Removed {dish} from your cart.",
            "inc": f"Increased quantity of {dish} to {qty}. Total is {total_str} rupees.",
            "dec": f"Decreased quantity of {dish} to {qty}. Total is {total_str} rupees.",
            "empty_cart": "Your cart is currently empty. Tell me what food you want to order.",
            "show_cart": f"You have {qty} item(s) in your cart. Total price is {total_str} rupees.",
            "cleared": "Your cart has been cleared.",
            "total": f"Your cart total is {total_str} rupees for {qty} item(s).",
            "checkout": f"Ready to checkout! Your total is {total_str} rupees. Please confirm Yes to place your order.",
            "cancelled": "Okay, I did not add that item. What else would you like to order?",
            "no_item": "Please search for a dish first so I know which item to update.",
            "unclear": "Sorry, I could not understand that clearly. Please try again or say a dish name like chicken biryani.",
        },
        "kannada": {
            "found": f"{dish} ಲಭ್ಯವಿದೆ. ಇದರ ಬೆಲೆ {price_str} ರೂಪಾಯಿ. Cart ಗೆ ಸೇರಿಸಬೇಕಾ?",
            "not_found": f"ಕ್ಷಮಿಸಿ, {dish} ಈಗ ತೆರೆದಿರುವ ಹೋಟೆಲ್‌ಗಳಲ್ಲಿ ಲಭ್ಯವಿಲ್ಲ.",
            "added": f"{qty} {dish} ಅನ್ನು Cart ಗೆ ಸೇರಿಸಲಾಗಿದೆ. ಒಟ್ಟು ಮೊತ್ತ {total_str} ರೂಪಾಯಿ.",
            "removed": f"{dish} ಅನ್ನು Cart ನಿಂದ ತೆಗೆದುಹಾಕಲಾಗಿದೆ.",
            "inc": f"{dish} ಪ್ರಮಾಣವನ್ನು {qty} ಕ್ಕೆ ಹೆಚ್ಚಿಸಲಾಗಿದೆ. ಒಟ್ಟು {total_str} ರೂಪಾಯಿ.",
            "dec": f"{dish} ಪ್ರಮಾಣವನ್ನು {qty} ಕ್ಕೆ ಕಡಿಮೆ ಮಾಡಲಾಗಿದೆ. ಒಟ್ಟು {total_str} ರೂಪಾಯಿ.",
            "empty_cart": "ನಿಮ್ಮ Cart ಖಾಲಿಯಾಗಿದೆ. ನಿಮಗೆ ಬೇಕಾದ ಆಹಾರದ ಹೆಸರನ್ನು ಹೇಳಿ.",
            "show_cart": f"ನಿಮ್ಮ Cart ನಲ್ಲಿ {qty} ಐಟಂ ಇವೆ. ಒಟ್ಟು ಬೆಲೆ {total_str} ರೂಪಾಯಿ.",
            "cleared": "ನಿಮ್ಮ Cart ಖಾಲಿ ಮಾಡಲಾಗಿದೆ.",
            "total": f"ನಿಮ್ಮ Cart ಒಟ್ಟು ಬೆಲೆ {total_str} ರೂಪಾಯಿ.",
            "checkout": f"ಚೆಕ್‌ಔಟ್‌ಗೆ ಸಿದ್ಧ! ಒಟ್ಟು ಮೊತ್ತ {total_str} ರೂಪಾಯಿ. ಡಮ್ಮಿ ಆರ್ಡರ್ ಮಾಡಲು ದೃಢೀಕರಿಸಿ.",
            "cancelled": "ಸರಿ, ಸೇರಿಸಲಿಲ್ಲ. ಬೇರೆ ಏನು ಬೇಕು?",
            "no_item": "ದಯವಿಟ್ಟು ಮೊದಲು ಒಂದು ಆಹಾರದ ಹೆಸರನ್ನು ಹೇಳಿ.",
            "unclear": "ಕ್ಷಮಿಸಿ, ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
        },
        "kanglish": {
            "found": f"{dish} sigutte! Price {price_str} rupees. Cart ge serisbeka?",
            "not_found": f"Sorry, {dish} eega open iruva hotels alli sigalla.",
            "added": f"{qty} {dish} cart ge serisidini. Total {total_str} rupees.",
            "removed": f"{dish} cart inda remove madidini.",
            "inc": f"{dish} quantity {qty} ge jasthi madidini. Total {total_str} rupees.",
            "dec": f"{dish} quantity {qty} ge kadime madidini. Total {total_str} rupees.",
            "empty_cart": "Nimma cart khali ide. Yav food beku heli!",
            "show_cart": f"Nimma cart alli {qty} item ide. Total {total_str} rupees.",
            "cleared": "Nimma cart khali madidini.",
            "total": f"Nimma cart total {total_str} rupees.",
            "checkout": f"Checkout ge ready! Total {total_str} rupees. Order madoke confirm Yes heli.",
            "cancelled": "Sari, add madilla. Bere enu beku?",
            "no_item": "Modalu ondu food name heli.",
            "unclear": "Sorry, clear agi kelislilla. Matte try madi!",
        },
        "hindi": {
            "found": f"{dish} उपलब्ध है। इसकी कीमत {price_str} रुपये है। क्या इसे कार्ट में जोड़ दें?",
            "not_found": f"क्षमा करें, {dish} अभी खुले रेस्तरां में उपलब्ध नहीं है।",
            "added": f"{qty} {dish} कार्ट में जोड़ दिया गया है। कुल कीमत {total_str} रुपये है।",
            "removed": f"{dish} को कार्ट से हटा दिया गया है।",
            "inc": f"{dish} की मात्रा {qty} कर दी गई है। कुल {total_str} रुपये।",
            "dec": f"{dish} की मात्रा {qty} कर दी गई है। कुल {total_str} रुपये।",
            "empty_cart": "आपका कार्ट खाली है। आप क्या ऑर्डर करना चाहते हैं?",
            "show_cart": f"आपके कार्ट में {qty} आइटम हैं। कुल कीमत {total_str} रुपये है।",
            "cleared": "आपका कार्ट खाली कर दिया गया है।",
            "total": f"आपके कार्ट की कुल कीमत {total_str} रुपये है।",
            "checkout": f"चेकआउट के लिए तैयार! कुल {total_str} रुपये। ऑर्डर कन्फर्म करें।",
            "cancelled": "ठीक है, नहीं जोड़ा गया। और क्या चाहिए?",
            "no_item": "कृपया पहले किसी डिश का नाम बोलें।",
            "unclear": "क्षमा करें, ठीक से समझ नहीं आया। कृपया दोबारा बोलें।",
        },
        "tamil": {
            "found": f"{dish} கிடைக்கிறது. விலை {price_str} ரூபாய். கார்ட்டில் சேர்க்கட்டுமா?",
            "not_found": f"மன்னிக்கவும், {dish} தற்போது கிடைக்கவில்லை.",
            "added": f"{qty} {dish} கார்ட்டில் சேர்க்கப்பட்டது. மொத்தம் {total_str} ரூபாய்.",
            "removed": f"{dish} கார்ட்டில் இருந்து நீக்கப்பட்டது.",
            "inc": f"{dish} அளவு {qty} ஆக அதிகரிக்கப்பட்டது. மொத்தம் {total_str} ரூபாய்.",
            "dec": f"{dish} அளவு {qty} ஆக குறைக்கப்பட்டது. மொத்தம் {total_str} ரூபாய்.",
            "empty_cart": "உங்கள் கார்ட் காலியாக உள்ளது.",
            "show_cart": f"உங்கள் கார்ட்டில் {qty} பொருட்கள் உள்ளன. மொத்தம் {total_str} ரூபாய்.",
            "cleared": "உங்கள் கார்ட் காலி செய்யப்பட்டது.",
            "total": f"மொத்த விலை {total_str} ரூபாய்.",
            "checkout": f"செக்அவுட்டுக்கு தயார்! மொத்தம் {total_str} ரூபாய். உறுதிப்படுத்தவும்.",
            "cancelled": "சரி, சேர்க்கப்படவில்லை.",
            "no_item": "முதலில் ஒரு உணவின் பெயரைக் கூறுங்கள்.",
            "unclear": "மன்னிக்கவும், தெளிவாகப் புரியவில்லை. மீண்டும் சொல்லவும்.",
        },
        "telugu": {
            "found": f"{dish} అందుబాటులో ఉంది. ధర {price_str} రూపాయలు. కార్ట్‌లో చేర్చమంటారా?",
            "not_found": f"క్షమించండి, {dish} ప్రస్తుతం అందుబాటులో లేదు.",
            "added": f"{qty} {dish} కార్ట్‌లో చేర్చబడింది. మొత్తం {total_str} రూపాయలు.",
            "removed": f"{dish} కార్ట్ నుండి తీసివేయబడింది.",
            "inc": f"{dish} పరిమాణం {qty}కి పెంచబడింది. మొత్తం {total_str} రూపాయలు.",
            "dec": f"{dish} పరిమాణం {qty}కి తగ్గించబడింది. మొత్తం {total_str} రూపాయలు.",
            "empty_cart": "మీ కార్ట్ ఖాళీగా ఉంది.",
            "show_cart": f"మీ కార్ట్‌లో {qty} ఐటమ్స్ ఉన్నాయి. మొత్తం ధర {total_str} రూపాయలు.",
            "cleared": "మీ కార్ట్ ఖాళీ చేయబడింది.",
            "total": f"మొత్తం ధర {total_str} రూపాయలు.",
            "checkout": f"చెక్అవుట్‌కు సిద్ధం! మొత్తం {total_str} రూపాయలు. దయచేసి నిర్ధారించండి.",
            "cancelled": "సరే, చేర్చలేదు.",
            "no_item": "దయచేసి ముందుగా వంటకం పేరు చెప్పండి.",
            "unclear": "క్షమించండి, స్పష్టంగా అర్థం కాలేదు. మళ్లీ చెప్పండి.",
        },
        "malayalam": {
            "found": f"{dish} ലഭ്യമാണ്. വില {price_str} രൂപയാണ്. കാർട്ടിൽ ചേർക്കണോ?",
            "not_found": f"ക്ഷമിക്കണം, {dish} ഇപ്പോൾ ലഭ്യമല്ല.",
            "added": f"{qty} {dish} കാർട്ടിൽ ചേർത്തു. ആകെ {total_str} രൂപ.",
            "removed": f"{dish} കാർട്ടിൽ നിന്ന് നീക്കം ചെയ്തു.",
            "inc": f"{dish} അളവ് {qty} ആക്കി. ആകെ {total_str} രൂപ.",
            "dec": f"{dish} അളവ് {qty} ആക്കി. ആകെ {total_str} രൂപ.",
            "empty_cart": "നിങ്ങളുടെ കാർട്ട് ശൂന്യമാണ്.",
            "show_cart": f"നിങ്ങളുടെ കാർട്ടിൽ {qty} ഇനങ്ങൾ ഉണ്ട്. ആകെ {total_str} രൂപ.",
            "cleared": "കാർട്ട് ശൂന്യമാക്കി.",
            "total": f"ആകെ വില {total_str} രൂപയാണ്.",
            "checkout": f"ചെക്ക്ഔട്ടിന് തയ്യാർ! ആകെ {total_str} രൂപ. ദയവായി സ്ഥിരീകരിക്കുക.",
            "cancelled": "ശരി, ചേർത്തില്ല.",
            "no_item": "ആദ്യം ഒരു ഭക്ഷണത്തിന്റെ പേര് പറയൂ.",
            "unclear": "ക്ഷമിക്കണം, വ്യക്തമായില്ല. വീണ്ടും പറയൂ.",
        },
        "marathi": {
            "found": f"{dish} उपलब्ध आहे. किंमत {price_str} रुपये आहे. कार्टमध्ये जोडायचे का?",
            "not_found": f"माफ करा, {dish} सध्या उपलब्ध नाही.",
            "added": f"{qty} {dish} कार्टमध्ये जोडले आहे. एकूण {total_str} रुपये.",
            "removed": f"{dish} कार्टमधून काढले आहे.",
            "inc": f"{dish} प्रमाण {qty} केले. एकूण {total_str} रुपये.",
            "dec": f"{dish} प्रमाण {qty} केले. एकूण {total_str} रुपये.",
            "empty_cart": "तुमची कार्ट रिकामी आहे.",
            "show_cart": f"तुमच्या कार्टमध्ये {qty} आयटम आहेत. एकूण {total_str} रुपये.",
            "cleared": "तुमची कार्ट रिकामी केली आहे.",
            "total": f"एकूण किंमत {total_str} रुपये आहे.",
            "checkout": f"चेकआउटसाठी तयार! एकूण {total_str} रुपये. कृपया पुष्टी करा.",
            "cancelled": "ठीक आहे, जोडले नाही.",
            "no_item": "कृपया आधी पदार्थाचे नाव सांगा.",
            "unclear": "माफ करा, स्पष्ट ऐकू आले नाही. पुन्हा प्रयत्न करा.",
        },
        "bengali": {
            "found": f"{dish} পাওয়া যাচ্ছে। দাম {price_str} টাকা। কার্টে যোগ করব?",
            "not_found": f"দুঃখিত, {dish} এখন পাওয়া যাচ্ছে না।",
            "added": f"{qty} {dish} কার্টে যোগ করা হয়েছে। মোট {total_str} টাকা।",
            "removed": f"{dish} কার্ট থেকে সরানো হয়েছে।",
            "inc": f"{dish} পরিমাণ {qty} করা হয়েছে। মোট {total_str} টাকা।",
            "dec": f"{dish} পরিমাণ {qty} করা হয়েছে। মোট {total_str} টাকা।",
            "empty_cart": "আপনার কার্ট খালি আছে।",
            "show_cart": f"আপনার কার্টে {qty} টি আইটেম আছে। মোট দাম {total_str} টাকা।",
            "cleared": "আপনার কার্ট খালি করা হয়েছে।",
            "total": f"মোট দাম {total_str} টাকা।",
            "checkout": f"চেকআউটের জন্য প্রস্তুত! মোট {total_str} টাকা। নিশ্চিত করুন।",
            "cancelled": "ঠিক আছে, যোগ করা হয়নি।",
            "no_item": "অনুগ্রহ করে আগে খাবারের নাম বলুন।",
            "unclear": "দুঃখিত, পরিষ্কার বোঝা যায়নি। আবার বলুন।",
        },
        "gujarati": {
            "found": f"{dish} ઉપલબ્ધ છે. કિંમત {price_str} રૂપિયા છે. કાર્ટમાં ઉમેરું?",
            "not_found": f"માફ કરશો, {dish} હાલમાં ઉપલબ્ધ નથી.",
            "added": f"{qty} {dish} કાર્ટમાં ઉમેરાયું. કુલ {total_str} રૂપિયા.",
            "removed": f"{dish} કાર્ટમાંથી દૂર કરાયું.",
            "inc": f"{dish} જથ્થો {qty} થયો. કુલ {total_str} રૂપિયા.",
            "dec": f"{dish} જથ્થો {qty} થયો. કુલ {total_str} રૂપિયા.",
            "empty_cart": "તમારી કાર્ટ ખાલી છે.",
            "show_cart": f"તમારી કાર્ટમાં {qty} વસ્તુઓ છે. કુલ કિંમત {total_str} રૂપિયા.",
            "cleared": "તમારી કાર્ટ ખાલી કરવામાં આવી છે.",
            "total": f"કુલ કિંમત {total_str} રૂપિયા છે.",
            "checkout": f"ચેકઆઉટ માટે તૈયાર! કુલ {total_str} રૂપિયા. કન્ફર્મ કરો.",
            "cancelled": "બરાબર, ઉમેર્યું નથી.",
            "no_item": "કૃપા કરીને પહેલા વાનગીનું નામ કહો.",
            "unclear": "માફ કરશો, સ્પષ્ટ સમજાયું નથી. ફરી કહો.",
        },
        "punjabi": {
            "found": f"{dish} ਉਪਲਬਧ ਹੈ। ਕੀਮਤ {price_str} ਰੁਪਏ ਹੈ। ਕਾਰਟ ਵਿੱਚ ਜੋੜਾਂ?",
            "not_found": f"ਮਾਫ਼ ਕਰਨਾ, {dish} ਇਸ ਵੇਲੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।",
            "added": f"{qty} {dish} ਕਾਰਟ ਵਿੱਚ ਜੋੜ ਦਿੱਤਾ ਗਿਆ। ਕੁੱਲ {total_str} ਰੁਪਏ।",
            "removed": f"{dish} ਕਾਰਟ ਵਿੱਚੋਂ ਹਟਾ ਦਿੱਤਾ ਗਿਆ।",
            "inc": f"{dish} ਮਾਤਰਾ {qty} ਹੋ ਗਈ। ਕੁੱਲ {total_str} ਰੁਪਏ।",
            "dec": f"{dish} ਮਾਤਰਾ {qty} ਹੋ ਗਈ। ਕੁੱਲ {total_str} ਰੁਪਏ।",
            "empty_cart": "ਤੁਹਾਡਾ ਕਾਰਟ ਖਾਲੀ ਹੈ।",
            "show_cart": f"ਤੁਹਾਡੇ ਕਾਰਟ ਵਿੱਚ {qty} ਆਈਟਮ ਹਨ। ਕੁੱਲ {total_str} ਰੁਪਏ।",
            "cleared": "ਤੁਹਾਡਾ ਕਾਰਟ ਖਾਲੀ ਕਰ ਦਿੱਤਾ ਗਿਆ।",
            "total": f"ਕੁੱਲ ਕੀਮਤ {total_str} ਰੁਪਏ ਹੈ।",
            "checkout": f"ਚੈੱਕਆਊਟ ਲਈ ਤਿਆਰ! ਕੁੱਲ {total_str} ਰੁਪਏ। ਪੁਸ਼ਟੀ ਕਰੋ।",
            "cancelled": "ਠੀਕ ਹੈ, ਨਹੀਂ ਜੋੜਿਆ।",
            "no_item": "ਕਿਰਪਾ ਕਰਕੇ ਪਹਿਲਾਂ ਖਾਣੇ ਦਾ ਨਾਮ ਦੱਸੋ।",
            "unclear": "ਮਾਫ਼ ਕਰਨਾ, ਸਾਫ਼ ਸਮਝ ਨਹੀਂ ਆਇਆ। ਦੁਬਾਰਾ ਕਹੋ।",
        },
        "urdu": {
            "found": f"{dish} دستیاب ہے۔ قیمت {price_str} روپے ہے۔ کیا اسے کارٹ میں شامل کریں؟",
            "not_found": f"معذرت، {dish} اس وقت دستیاب نہیں ہے۔",
            "added": f"{qty} {dish} کارٹ میں شامل کر دیا گیا۔ کل قیمت {total_str} روپے۔",
            "removed": f"{dish} کارٹ سے ہٹا دیا گیا ہے۔",
            "inc": f"{dish} کی مقدار {qty} کر دی گئی۔ کل {total_str} روپے۔",
            "dec": f"{dish} کی مقدار {qty} کر دی گئی۔ کل {total_str} روپے۔",
            "empty_cart": "آپ کا کارٹ خالی ہے۔",
            "show_cart": f"آپ کے کارٹ میں {qty} آئٹم ہیں۔ کل قیمت {total_str} روپے ہے۔",
            "cleared": "آپ کا کارٹ خالی کر دیا گیا ہے۔",
            "total": f"آپ کے کارٹ کی کل قیمت {total_str} روپے ہے۔",
            "checkout": f"چیک آؤٹ کے لیے تیار! کل {total_str} روپے۔ براہ کرم تصدیق کریں۔",
            "cancelled": "ٹھیک ہے، شامل نہیں کیا گیا۔",
            "no_item": "براہ کرم پہلے کسی ڈش کا نام بتائیں۔",
            "unclear": "معذرت، واضح سمجھ نہیں آیا۔ دوبارہ کوشش کریں۔",
        },
    }
    if lang == "hinglish":
        lang = "hindi"
    pack = templates.get(lang, templates["english"])
    return pack.get(key, templates["english"][key])


def _cart_stats(cart_items: list[dict]) -> tuple[int, float]:
    total_qty = 0
    total_amt = 0.0
    for c in cart_items or []:
        qty = max(1, int(c.get("quantity") or 1))
        price = float(c.get("price") or 0)
        fee = float(c.get("delivery_fee") or 0)
        tax_pct = float(c.get("tax_percent") or 0)
        disc = float(c.get("discount") or 0)
        sub = price * qty
        tax = round(sub * tax_pct / 100.0, 2)
        item_total = max(0.0, round(sub + fee + tax - disc, 2))
        total_qty += qty
        total_amt += item_total
    return total_qty, round(total_amt, 2)


def process_voice_command(
    transcript: str,
    language_hint: Optional[str] = None,
    cart_items: Optional[list[dict]] = None,
    last_item: Optional[dict] = None,
    awaiting_add_confirm: bool = False,
    check_time: Optional[str] = None,
) -> dict:
    """Process a spoken transcript end-to-end against real Swiggy/Zomato dummy JSON."""
    text = (transcript or "").strip()
    lang = detect_voice_language(text, hint=language_hint)
    speech_lang = LANG_TO_BCP47.get(lang, "en-IN")
    cart = list(cart_items or [])
    cur_qty, cur_total = _cart_stats(cart)

    if len(text) < 2:
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "unclear",
            "reply_text": _msg(lang, "unclear"),
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    action = detect_voice_action(text, awaiting_add_confirm=awaiting_add_confirm)
    qty = _extract_quantity(text)
    budget = _extract_budget(text)

    if action == "show_cart":
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "show_cart",
            "reply_text": _msg(lang, "show_cart" if cur_qty > 0 else "empty_cart", qty=cur_qty, total=cur_total),
            "cart_summary": {"count": cur_qty, "total": cur_total},
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    if action == "total_price":
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "total_price",
            "reply_text": _msg(lang, "total" if cur_qty > 0 else "empty_cart", qty=cur_qty, total=cur_total),
            "cart_summary": {"count": cur_qty, "total": cur_total},
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    if action == "clear_cart":
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "clear_cart",
            "reply_text": _msg(lang, "cleared"),
            "cart_summary": {"count": 0, "total": 0.0},
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    if action == "set_payment":
        pm = detect_payment_method(text) or "UPI"
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "set_payment",
            "payment_method": pm,
            "reply_text": _payment_reply(lang, pm),
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    if action == "checkout":
        pm = detect_payment_method(text)
        if cur_qty == 0:
            return {
                "detected_language": lang,
                "speech_lang": speech_lang,
                "action": "empty_cart",
                "payment_method": pm,
                "reply_text": _msg(lang, "empty_cart"),
                "results": [],
                "best_match": None,
                "ask_add_confirm": False,
            }
        reply = _msg(lang, "checkout", qty=cur_qty, total=cur_total)
        if pm:
            reply = f"{reply} {_payment_reply(lang, pm)}"
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "checkout",
            "payment_method": pm,
            "reply_text": reply,
            "cart_summary": {"count": cur_qty, "total": cur_total},
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    if action == "confirm_no":
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "confirm_no",
            "reply_text": _msg(lang, "cancelled"),
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    if action in ("add_to_cart", "confirm_yes"):
        target = last_item
        if not target:
            return {
                "detected_language": lang,
                "speech_lang": speech_lang,
                "action": "unclear",
                "reply_text": _msg(lang, "no_item"),
                "results": [],
                "best_match": None,
                "ask_add_confirm": False,
            }
        add_qty = qty if action == "add_to_cart" else 1
        est_item = dict(target)
        est_item["quantity"] = add_qty
        sim_cart = cart + [est_item]
        n_qty, n_total = _cart_stats(sim_cart)
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "add_to_cart",
            "quantity": add_qty,
            "cart_target": target,
            "reply_text": _msg(lang, "added", dish=target["item_name"], qty=add_qty, total=n_total),
            "cart_summary": {"count": n_qty, "total": n_total},
            "results": [],
            "best_match": target,
            "ask_add_confirm": False,
        }

    if action in ("remove_from_cart", "increase_qty", "decrease_qty"):
        if not cart:
            return {
                "detected_language": lang,
                "speech_lang": speech_lang,
                "action": "empty_cart",
                "reply_text": _msg(lang, "empty_cart"),
                "results": [],
                "best_match": None,
                "ask_add_confirm": False,
            }
        # Match dish mentioned in command, else default to last item in cart
        mentioned = _extract_dish_query(text)
        target_idx = len(cart) - 1
        if mentioned:
            for i, c in enumerate(cart):
                if mentioned.lower() in c["item_name"].lower() or c["item_name"].lower() in mentioned.lower():
                    target_idx = i
                    break
        target = dict(cart[target_idx])
        if action == "remove_from_cart":
            sim = [c for i, c in enumerate(cart) if i != target_idx]
            n_qty, n_total = _cart_stats(sim)
            return {
                "detected_language": lang,
                "speech_lang": speech_lang,
                "action": "remove_from_cart",
                "cart_index": target_idx,
                "cart_target": target,
                "reply_text": _msg(lang, "removed", dish=target["item_name"], total=n_total),
                "cart_summary": {"count": n_qty, "total": n_total},
                "results": [],
                "best_match": None,
                "ask_add_confirm": False,
            }
        new_qty = int(target.get("quantity") or 1) + (1 if action == "increase_qty" else -1)
        sim = list(cart)
        if new_qty <= 0:
            sim.pop(target_idx)
        else:
            sim[target_idx] = {**target, "quantity": new_qty}
        n_qty, n_total = _cart_stats(sim)
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": action,
            "cart_index": target_idx,
            "new_quantity": max(0, new_qty),
            "cart_target": target,
            "reply_text": _msg(lang, "inc" if action == "increase_qty" else "dec", dish=target["item_name"], qty=max(0, new_qty), total=n_total),
            "cart_summary": {"count": n_qty, "total": n_total},
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    # Default: Voice Food Search against real Swiggy & Zomato dummy JSON
    dish_query = _extract_dish_query(text)
    if not dish_query:
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "unclear",
            "reply_text": _msg(lang, "unclear"),
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    search_res = search_food(dish_query, check_time=check_time)
    raw_matches = search_res.get("results", [])
    if not raw_matches:
        return {
            "detected_language": lang,
            "speech_lang": speech_lang,
            "action": "search_food",
            "dish": dish_query,
            "quantity": qty,
            "budget": budget,
            "reply_text": _msg(lang, "not_found", dish=dish_query),
            "results": [],
            "best_match": None,
            "ask_add_confirm": False,
        }

    enriched = []
    for item in raw_matches:
        priced = _attach_visual_and_desc(calculate_price(item, qty))
        enriched.append(priced)

    if budget:
        under = [x for x in enriched if x["total"] <= budget]
        if under:
            enriched = under

    enriched.sort(key=lambda x: (x["total"], -x["rating"]))
    best = enriched[0]
    return {
        "detected_language": lang,
        "speech_lang": speech_lang,
        "action": "search_food",
        "dish": dish_query,
        "quantity": qty,
        "budget": budget,
        "used_alternatives": bool(search_res.get("used_alternatives")),
        "reply_text": _msg(lang, "found", dish=best["item_name"], price=best["price"]),
        "results": enriched[:6],
        "best_match": best,
        "ask_add_confirm": True,
    }
