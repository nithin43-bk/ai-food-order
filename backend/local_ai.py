"""
Self-contained Multilingual TF-IDF + Cosine AI Intent Classifier
(pure Python — zero heavy ML dependencies, trains in < 0.05s right on Render!).

Features:
- Real TF-IDF weighted vectorization (word unigrams + bigrams + light prefixes)
  with length-normalized Cosine k-NN + Class Centroid scoring (no class-size bias!).
- Live 5-fold cross-validation accuracy reporting (GET /ai-status).
- Multilingual entity extraction: language, quantity, budget, veg_only, dish name.
- Live incremental retraining via POST /ai-train (saved to training_data.json).
"""

import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from search import get_all_menu_item_names, load_learned_aliases

DATA_DIR = Path(__file__).parent / "data"
TRAINING_FILE = DATA_DIR / "training_data.json"

NUMBER_WORDS = {
    "ondu": 1, "one": 1, "ek": 1, "onru": 1, "okati": 1, "onnu": 1,
    "ಒಂದು": 1, "एक": 1, "ஒன்று": 1, "ఒకటి": 1, "ഒന്ന്": 1,
    "eradu": 2, "two": 2, "do": 2, "irandu": 2, "rendu": 2, "randu": 2,
    "ಎರಡು": 2, "दो": 2, "இரண்டு": 2, "రెండు": 2, "രണ്ട്": 2,
    "mooru": 3, "moodu": 3, "three": 3, "teen": 3, "moondru": 3,
    "ಮೂರು": 3, "तीन": 3, "மூன்று": 3, "మూడు": 3, "മൂന്ന്": 3,
    "naalku": 4, "four": 4, "char": 4, "naangu": 4, "naalugu": 4,
    "ನಾಲ್ಕು": 4, "चार": 4, "நான்கு": 4, "నాలుగు": 4, "നാല്": 4,
    "aidu": 5, "five": 5, "paanch": 5, "aindhu": 5, "anju": 5,
    "ಐದು": 5, "पांच": 5, "ஐந்து": 5, "ఐదు": 5, "അഞ്ച്": 5,
}

# Light function words ignored during dish-entity extraction
FILLER_WORDS = {
    "i", "want", "need", "order", "give", "me", "show", "find", "search",
    "compare", "swiggy", "zomato", "and", "for", "with", "the", "a", "an",
    "please", "cheapest", "fastest", "best", "rated", "value", "options",
    "price", "near", "beku", "kodi", "madu", "madbeku", "nange",
    "yavudu", "olage", "olagade", "chahiye", "dikhao", "bhai", "yaar",
    "andar", "ke", "ka", "ki", "under", "below", "within", "max", "budget",
    "less", "than", "rs", "rupees", "how", "is", "are", "to", "make", "made",
    "prepare", "prepared", "cook", "cooked", "ready", "recipe", "steps",
    "step", "by", "ingredients", "hege", "heyge", "madodu", "maadodu",
    "madide", "madtare", "idanna", "idu", "nanna", "nann", "my", "helu",
    "kaise", "banate", "hain", "banane", "tarika", "batao", "calories",
    "calorie", "protein", "carbs", "fat", "nutrition", "healthy", "ah",
    "eshtu", "kitni", "hai", "mein", "facts", "of", "in", "ಹೇಗೆ", "ಮಾಡುವುದು",
    "ರೆಸಿಪಿ", "ತಯಾರಿಸುವ", "ವಿಧಾನ", "ಬೇಕು", "ಆರ್ಡರ್", "ಒಳಗೆ",
    "कैसे", "बनाते", "हैं", "रेसिपी", "चाहिए", "दिखाओ", "अंदर", "के",
    "ಬೆಲೆ", "ಎಷ್ಟು", "వేണം", "வேண்டும்",
}

INTENT_STOPWORDS = {"the", "a", "an", "for", "of", "to", "in", "is", "it", "me", "my", "and", "or", "with"}


# Preload real dish vocabulary for domain feature engineering
_MENU_WORDS: set[str] = set()
try:
    for _n in get_all_menu_item_names():
        for _w in _n.lower().split():
            if len(_w) >= 3:
                _MENU_WORDS.add(_w)
    for _a in load_learned_aliases():
        for _w in _a.lower().split():
            if len(_w) >= 3:
                _MENU_WORDS.add(_w)
except Exception:
    pass


def _tokenize(text: str) -> list[str]:
    clean = re.sub(r"[,?.!:;\"'()\[\]{}]+", " ", text.lower()).strip()
    raw_words = [w for w in clean.split() if len(w) >= 2]
    words = [
        "<NUM>" if w.isdigit() else w
        for w in raw_words
        if (w not in INTENT_STOPWORDS or len(raw_words) <= 2)
    ]
    feats = list(words)
    for i in range(len(words) - 1):
        feats.append(f"{words[i]}_{words[i + 1]}")
    for w in words:
        if w != "<NUM>" and w.isascii() and w.isalpha() and len(w) >= 5:
            feats.append(f"p:{w[:4]}")

    # Domain-engineered semantic signals (evaluated purely inside TF-IDF weights)
    if any(w in _MENU_WORDS for w in raw_words):
        feats.extend(["f:HAS_MENU_DISH"] * 2)
    if any(w.isdigit() for w in raw_words) or any(w in {"olage", "andar", "under", "below", "cheapest", "fastest", "compare", "swiggy", "zomato", "order", "beku", "chahiye", "ಒಳಗೆ", "ಬೇಕು", "ಆರ್ಡರ್", "अंदर", "चाहिए", "दिखाओ", "சસ્તા"} for w in raw_words):
        feats.append("f:HAS_ORDER_CUE")
    if any(w in {"recipe", "prepare", "prepared", "make", "cook", "cooking", "ingredients", "steps", "method", "hege", "madodu", "madide", "madtare", "kaise", "banate", "banane", "tarika", "ಹೇಗೆ", "ಮಾಡುವುದು", "ರೆಸಿಪಿ", "ತಯಾರಿಸುವ", "ವಿಧಾನ", "कैसे", "बनाते", "रेसिपी"} for w in raw_words):
        feats.extend(["f:HAS_RECIPE_CUE"] * 3)
    if any(w in {"combo", "combos", "ಕಾಂಬೊ"} for w in raw_words):
        feats.extend(["f:HAS_COMBO_CUE"] * 3)
    if any(w in {"surprise", "random", "decide", "anything", "enadru", "yavudaru", "kuch", "ಏನಾದರೂ", "ಸಜೆಸ್ಟ್"} for w in raw_words):
        feats.extend(["f:HAS_SURPRISE_CUE"] * 3)
    if any(w in {"calories", "calorie", "kcal", "protein", "carbs", "carb", "fat", "fiber", "nutrition", "healthy", "diet", "ಕ್ಯಾಲೋರಿ", "ಹೆಲ್ತಿಯಾ"} for w in raw_words):
        feats.extend(["f:HAS_NUTR_CUE"] * 3)
    if any(w in {"hi", "hlo", "hello", "hey", "namaskara", "namaste", "morning", "evening", "night", "bored", "bore", "joke", "funny", "thank", "thanks", "dhanyavada", "shukriya", "bye", "hungry", "hegidira", "kaise", "who", "sakkath", "ನಮಸ್ಕಾರ", "ಬೋರ್", "ಹೇಗಿದ್ದೀರಾ", "नमस्ते"} for w in raw_words):
        feats.extend(["f:HAS_CHAT_CUE"] * 3)
    if any(w in {"python", "java", "html", "css", "code", "program", "weather", "forecast", "cricket", "score", "match", "homework", "equation", "calculus", "math", "dbms", "deadlock", "laptop", "smartphone", "wifi", "stock", "bitcoin", "crypto", "movie", "president", "capital"} for w in raw_words):
        feats.extend(["f:HAS_OFFTOPIC_CUE"] * 3)
    return feats


class TfIdfIntentModel:
    """Pure-Python TF-IDF Cosine k-NN + Class Centroid classifier."""

    def __init__(self) -> None:
        self.idf: dict[str, float] = {}
        self.doc_vectors: list[tuple[str, dict[str, float]]] = []
        self.centroids: dict[str, dict[str, float]] = {}
        self.class_counts: Counter = Counter()
        self.vocab: set[str] = set()
        self.total_docs: int = 0
        self.trained_accuracy: float = 0.0
        self.cv_accuracy: float = 0.0

    @staticmethod
    def _normalize(vec: dict[str, float]) -> dict[str, float]:
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {k: v / norm for k, v in vec.items()}

    @staticmethod
    def _dot(a: dict[str, float], b: dict[str, float]) -> float:
        if len(a) > len(b):
            a, b = b, a
        return sum(v * b[k] for k, v in a.items() if k in b)

    def _vectorize(self, text: str) -> dict[str, float]:
        counts = Counter(_tokenize(text))
        vec = {tok: (1.0 + math.log(cnt)) * self.idf.get(tok, 1.0) for tok, cnt in counts.items()}
        return self._normalize(vec)

    def fit(self, examples: list[dict]) -> None:
        self.class_counts.clear()
        self.doc_vectors.clear()
        self.centroids.clear()
        self.idf.clear()
        self.vocab.clear()
        self.total_docs = len(examples)

        tokenized = []
        df: Counter = Counter()
        for ex in examples:
            toks = _tokenize(ex["text"])
            tokenized.append((ex["intent"], toks))
            self.class_counts[ex["intent"]] += 1
            for tok in set(toks):
                df[tok] += 1
                self.vocab.add(tok)

        for tok, freq in df.items():
            self.idf[tok] = math.log((self.total_docs + 1.0) / (freq + 1.0)) + 1.0

        sum_vecs: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for intent, toks in tokenized:
            counts = Counter(toks)
            vec = self._normalize({tok: (1.0 + math.log(cnt)) * self.idf[tok] for tok, cnt in counts.items()})
            self.doc_vectors.append((intent, vec))
            for k, v in vec.items():
                sum_vecs[intent][k] += v

        for intent, svec in sum_vecs.items():
            self.centroids[intent] = self._normalize(dict(svec))

    def predict(self, text: str) -> tuple[str, float]:
        if not self.total_docs:
            return "search", 0.0
        qvec = self._vectorize(text)
        # Check domain food-menu presence for strong zero-shot recognition of unseen dishes
        q_low = text.lower()
        scores: dict[str, float] = {}

        # 1. Class centroid similarity (balanced across class sizes)
        for intent, cvec in self.centroids.items():
            scores[intent] = self._dot(qvec, cvec) * 0.55

        # 2. Weighted top-5 nearest neighbors similarity
        nn = sorted(((self._dot(qvec, dvec), intent) for intent, dvec in self.doc_vectors), reverse=True)[:5]
        nn_weight = 0.0
        for sim, intent in nn:
            if sim > 0.05:
                scores[intent] = scores.get(intent, 0.0) + sim * 0.45
                nn_weight += sim

        best_intent = max(scores, key=scores.get)
        best_raw = scores[best_intent]

        # If query has virtually zero similarity to training examples, fall back cleanly to search if food-like
        if best_raw < 0.12 and nn_weight < 0.12:
            if any(w in q_low for w in ("biryani", "dosa", "rotti", "mudde", "pizza", "burger", "cake", "juice", "tea", "coffee", "paneer", "chicken", "mutton", "rice", "idli", "vada", "curry", "roll", "wrap", "sandwich", "mojito", "shake", "ice cream")):
                return "search", 0.72
            return "search", 0.40

        total_pos = sum(max(0.01, v) for v in scores.values())
        conf = max(0.0, min(0.99, best_raw / total_pos * 2.2))
        return best_intent, round(conf, 3)


def load_training_examples() -> list[dict]:
    if not TRAINING_FILE.exists():
        return []
    with open(TRAINING_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def _compute_cv_accuracy(examples: list[dict], folds: int = 5) -> float:
    if len(examples) < folds * 2:
        return 0.0
    shuffled = list(examples)
    rng = random.Random(42)
    rng.shuffle(shuffled)
    fold_size = len(shuffled) // folds
    correct = 0
    total = 0
    for i in range(folds):
        val = shuffled[i * fold_size : (i + 1) * fold_size]
        train = shuffled[: i * fold_size] + shuffled[(i + 1) * fold_size :]
        m = TfIdfIntentModel()
        m.fit(train)
        for ex in val:
            pred, _ = m.predict(ex["text"])
            if pred == ex["intent"]:
                correct += 1
            total += 1
    return round((correct / total) * 100, 1) if total else 0.0


def train_local_model() -> TfIdfIntentModel:
    examples = load_training_examples()
    model = TfIdfIntentModel()
    model.fit(examples)
    if examples:
        hits = sum(1 for ex in examples if model.predict(ex["text"])[0] == ex["intent"])
        model.trained_accuracy = round((hits / len(examples)) * 100, 1)
        model.cv_accuracy = _compute_cv_accuracy(examples, folds=5)
    return model


# Train once at import time (< 0.05s)
_LOCAL_MODEL: TfIdfIntentModel = train_local_model()


def get_ai_status() -> dict:
    return {
        "model": "TF-IDF Cosine k-NN + Class Centroid (Multilingual NLP)",
        "training_examples": _LOCAL_MODEL.total_docs,
        "intents": sorted(_LOCAL_MODEL.class_counts.keys()),
        "intent_counts": dict(_LOCAL_MODEL.class_counts),
        "vocab_size": len(_LOCAL_MODEL.vocab),
        "training_accuracy_pct": _LOCAL_MODEL.trained_accuracy,
        "cv_accuracy_pct": _LOCAL_MODEL.cv_accuracy,
    }


def add_training_example(text: str, intent: str) -> dict:
    """Append a new labeled example and live-retrain the local AI model."""
    global _LOCAL_MODEL
    valid_intents = {"search", "recipe", "combo", "surprise", "nutrition", "casual_chat", "off_topic"}
    clean_text = text.strip()
    clean_intent = intent.strip().lower()
    if len(clean_text) < 2:
        raise ValueError("Example text must be at least 2 characters.")
    if clean_intent not in valid_intents:
        raise ValueError(f"Invalid intent. Must be one of: {sorted(valid_intents)}")

    examples = load_training_examples()
    examples.append({"text": clean_text, "intent": clean_intent})
    with open(TRAINING_FILE, "w", encoding="utf-8") as f:
        json.dump(examples, f, indent=2, ensure_ascii=False)
    _LOCAL_MODEL = train_local_model()
    return get_ai_status()


def detect_language(text: str) -> str:
    if re.search(r"[\u0C80-\u0CFF]", text):
        return "kannada"
    if re.search(r"[\u0900-\u097F]", text):
        return "hindi"
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "tamil"
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "telugu"
    if re.search(r"[\u0D00-\u0D7F]", text):
        return "malayalam"
    toks = set(re.split(r"[\s,?.!]+", text.lower()))
    if toks & {"eradu", "olage", "olagade", "beku", "kodi", "mooru", "ondu", "naalku", "koli", "motte", "oota", "nange", "madbeku", "hegidira", "agtide", "sakkath", "namaskara", "hege", "madodu", "guru"}:
        return "kanglish"
    if toks & {"chahiye", "andar", "bhai", "yaar", "khana", "murgh", "anda", "do", "teen", "paanch", "kaise", "banate", "dikhao", "namaste", "shukriya"}:
        return "hinglish"
    return "english"


def _extract_entities(text: str) -> dict:
    lower = text.lower().strip()
    qty = 1
    budget = None
    veg_only = bool(re.search(r"\b(veg only|pure veg|vegetarian|\bveg\b)\b", lower))

    b_match = (
        re.search(r"(?:under|below|within|less than|₹|rs\.?)\s*(\d+)", lower)
        or re.search(r"(\d+)\s*(?:olage|olagade|ke andar|andar|rs|rupees|ಒಳಗೆ|अंदर|க்குள்|లోపు|നുള്ളിൽ)", lower)
    )
    if b_match:
        budget = float(b_match.group(1))

    tokens = re.split(r"[\s,]+", lower)
    for tok in tokens:
        if tok in NUMBER_WORDS:
            qty = NUMBER_WORDS[tok]
            break
    else:
        lead = re.match(r"^(\d+)\s+(?!olage|rs)", lower)
        if lead and int(lead.group(1)) <= 20:
            qty = int(lead.group(1))

    # Match real dish name or learned multilingual alias inside message first
    dish = None
    aliases = load_learned_aliases()
    for alias in sorted(aliases.keys(), key=len, reverse=True):
        if len(alias) >= 3 and alias in lower:
            dish = aliases[alias]
            break
    if not dish:
        for name in sorted(get_all_menu_item_names(), key=len, reverse=True):
            if name.lower() in lower:
                dish = name.lower()
                break

    if not dish:
        stripped = re.sub(r"(?:under|below|within|less than|₹|rs\.?)\s*\d+", " ", lower)
        stripped = re.sub(r"\d+\s*(?:olage|olagade|ke andar|andar|rs|rupees|ಒಳಗೆ|अंदर|க்குள்|లోపు|നുള്ളിൽ)", " ", stripped)
        stripped = re.sub(r"^\d+\s+", " ", stripped)
        cleaned = [
            w for w in re.sub(r"[,?.!]+", " ", stripped).split()
            if w and w not in NUMBER_WORDS and w not in FILLER_WORDS
        ]
        dish = " ".join(cleaned).strip() or None

    return {"quantity": qty, "budget": budget, "veg_only": veg_only, "dish": dish}


def parse_with_local_ai(message: str) -> dict:
    """Predict intent & extract entities using the trained local TF-IDF AI model."""
    intent, confidence = _LOCAL_MODEL.predict(message)
    language = detect_language(message)
    entities = _extract_entities(message)
    dish = entities["dish"]

    reply_templates = {
        "english": {
            "search": f"Sure! Comparing {entities['quantity']} × {dish or 'food'} across Swiggy & Zomato:",
            "recipe": f"Here is how {dish or 'your ordered dish'} is prepared step by step:",
            "combo": f"Here is a smart 3-item meal combo within ₹{int(entities['budget'] or 350)}:",
            "surprise": "Here is a hand-picked surprise dish open right now!",
            "nutrition": f"Here is the approximate nutrition estimate for {dish or 'your dish'}:",
            "casual_chat": "Hey there! 👋 Ready to chat, play our 7 mini-games, or find a great meal on Swiggy & Zomato?",
            "off_topic": "Sorry! I specialize in food ordering, recipes, combos, and friendly foodie chat.",
        },
        "kanglish": {
            "search": f"Sari! {entities['quantity']} × {dish or 'food'} Swiggy & Zomato alli compare maduttiddene:",
            "recipe": f"{dish or 'ninna order'} step-by-step hege ready madtare antha nodi:",
            "combo": f"₹{int(entities['budget'] or 350)} olage super 3-item combo ready madidini:",
            "surprise": "Ninge ondu super surprise dish pick madidini!",
            "nutrition": f"{dish or 'ee dish'} approximate nutrition details illide:",
            "casual_chat": "Hey! Namaskara 👋 Hegidira? Chat madona, 7 mini-games aadona, illa food order madona!",
            "off_topic": "Sorry! Naanu food ordering, recipes, combos mattu friendly chat ge help madtini.",
        },
        "kannada": {
            "search": f"ಖಂಡಿತ! Swiggy ಮತ್ತು Zomato ನಲ್ಲಿ {entities['quantity']} × {dish or 'ಆಹಾರ'} ಹೋಲಿಕೆ ಮಾಡುತ್ತಿದ್ದೇನೆ:",
            "recipe": f"{dish or 'ನಿಮ್ಮ ಆರ್ಡರ್'} ಹಂತ-ಹಂತವಾಗಿ ತಯಾರಿಸುವ ವಿಧಾನ ಇಲ್ಲಿದೆ:",
            "combo": f"₹{int(entities['budget'] or 350)} ಒಳಗೆ ಉತ್ತಮ 3-ಐಟಂ ಕಾಂಬೊ ಇಲ್ಲಿದೆ:",
            "surprise": "ನಿಮಗಾಗಿ ಒಂದು ಅದ್ಭುತ ಸರ್ಪ್ರೈಸ್ ಡಿಶ್ ಆಯ್ಕೆ ಮಾಡಿದ್ದೇನೆ!",
            "nutrition": f"{dish or 'ಈ ಆಹಾರ'} ದ ಅಂದಾಜು ಪೌಷ್ಟಿಕಾಂಶ ವಿವರ:",
            "casual_chat": "ನಮಸ್ಕಾರ! 👋 ಹೇಗಿದ್ದೀರಾ? ಮಾತಾಡೋಣ, ಗೇಮ್ ಆಡೋಣ, ಅಥವಾ ಊಟ ಹುಡುಕೋಣ!",
            "off_topic": "ಕ್ಷಮಿಸಿ! ನಾನು ಆಹಾರ ಆರ್ಡರ್, ರೆಸಿಪಿ ಮತ್ತು ಕಾಂಬೊಗಳಿಗೆ ಮಾತ್ರ ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",
        },
        "hindi": {
            "search": f"ज़रूर! Swiggy और Zomato पर {entities['quantity']} × {dish or 'खाना'} की तुलना कर रहा हूँ:",
            "recipe": f"{dish or 'आपका ऑर्डर'} बनाने की स्टेप-बाय-स्टेप विधि यहाँ है:",
            "combo": f"₹{int(entities['budget'] or 350)} के अंदर बढ़िया 3-आइटम कॉम्बो यहाँ है:",
            "surprise": "आपके लिए एक शानदार सरप्राइज़ डिश चुना है!",
            "nutrition": f"{dish or 'इस डिश'} का अनुमानित न्यूट्रिशन विवरण:",
            "casual_chat": "नमस्ते! 👋 कैसे हैं आप? बात करें, गेम्स खेलें या बढ़िया खाना खोजें!",
            "off_topic": "क्षमा करें! मैं केवल फूड ऑर्डरिंग, रेसिपी और कॉम्बो में मदद करता हूँ।",
        },
        "hinglish": {
            "search": f"Zaroor! Swiggy aur Zomato par {entities['quantity']} × {dish or 'food'} compare kar raha hoon:",
            "recipe": f"{dish or 'aapka order'} step-by-step kaise banate hain dekhiye:",
            "combo": f"₹{int(entities['budget'] or 350)} ke andar mast 3-item combo ready hai:",
            "surprise": "Aapke liye ek tasty surprise dish pick kiya hai!",
            "nutrition": f"{dish or 'is dish'} ka approximate nutrition info:",
            "casual_chat": "Hey buddy! 👋 Kaise ho? Chill chat karein, games khelein, ya food order karein?",
            "off_topic": "Sorry! Main sirf food ordering, recipes aur combos mein help karta hoon.",
        },
    }
    lang_pack = reply_templates.get(language, reply_templates["english"])

    return {
        "is_food_request": intent != "off_topic",
        "intent": intent,
        "confidence": confidence,
        "model": "local_tfidf_ai",
        "language": language,
        "dish": dish if intent not in ("off_topic", "casual_chat") else None,
        "quantity": entities["quantity"],
        "budget": entities["budget"],
        "veg_only": entities["veg_only"],
        "reply_message": lang_pack.get(intent, lang_pack["search"]),
    }
