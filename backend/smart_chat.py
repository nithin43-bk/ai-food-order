"""
Smart Phonetic Spell-Fixer & Funny Multilingual Banter Engine for AI.ORDER & TARA.

1. Corrects heavy spelling mistakes in English/Kanglish/Hinglish food names
   and commands ("chkn bryni", "masla doosa", "piza", "filtr cofee", "opn gams").
2. Responds humorously and warmly to funny/playful chats in English, Kanglish,
   Kannada, Hindi, and Hinglish.
"""

from __future__ import annotations

import random
import re
from difflib import SequenceMatcher
from typing import Optional

from search import get_all_menu_item_names

# Common command-word typo dictionary (never restricts unknown words)
CMD_TYPO_MAP: dict[str, str] = {
    "opn": "open", "opne": "open", "openn": "open",
    "shw": "show", "shwo": "show",
    "gams": "games", "gam": "games", "gaem": "games", "gaems": "games",
    "crat": "cart", "kat": "cart",
    "mnu": "menu", "meenu": "menu",
    "trck": "track", "trak": "track", "traking": "tracking",
    "ordr": "order", "odrer": "order", "oredr": "order",
    "fud": "food", "fod": "food",
    "dlt": "delete", "remv": "remove", "rmove": "remove",
    "clr": "clear", "cler": "clear",
    "prce": "price", "pric": "price",
    "chp": "cheap", "chep": "cheap", "chepest": "cheapest",
    "rstaurant": "restaurant", "resturent": "restaurant", "restorent": "restaurant", "restorant": "restaurant",
    "birtyani": "biryani", "bryni": "biryani", "biryni": "biryani", "biriyani": "biryani", "biriyni": "biryani", "briyani": "biryani",
    "chkn": "chicken", "chiken": "chicken", "chckn": "chicken", "chikn": "chicken", "chikan": "chicken",
    "paner": "paneer", "panir": "paneer", "panner": "paneer",
    "doosa": "dosa", "dossa": "dosa", "dso": "dosa",
    "masla": "masala", "msala": "masala", "maslaa": "masala",
    "piza": "pizza", "pizaa": "pizza", "piiza": "pizza", "pizz": "pizza",
    "brgr": "burger", "burgr": "burger", "barger": "burger", "buger": "burger",
    "cofee": "coffee", "cofi": "coffee", "coffe": "coffee", "kofi": "coffee",
    "filtr": "filter", "fltr": "filter",
    "mude": "mudde", "muddee": "mudde", "muda": "mudde",
    "roti": "rotti", "jola": "jolada", "jolad": "jolada",
    "goby": "gobi", "mancurian": "manchurian", "manchuri": "manchurian",
    "idly": "idli", "idlyy": "idli", "vda": "vada", "wada": "vada",
    "butr": "butter", "buttr": "butter",
    "nudls": "noodles", "noodle": "noodles", "nodles": "noodles",
    "choklet": "chocolate", "choco": "chocolate",
    "milkshke": "milkshake", "shak": "shake",
    "sndwich": "sandwich", "sandwitch": "sandwich",
    "deels": "deals", "ofrs": "offers", "offr": "offer",
    "bujet": "budget", "bdgt": "budget",
    "featurs": "features", "fucher": "features", "futucher": "features", "fetures": "features",
    "plz": "please", "pls": "please", "helo": "hello", "hlo": "hello", "hii": "hi",
    "cmpr": "compare", "comper": "compare", "compar": "compare",
    "spcy": "spicy", "spisy": "spicy", "spici": "spicy",
    "smosa": "samosa", "samosaa": "samosa",
}

# Words that should never be aggressively auto-corrected to a food item
SAFE_SKIP_WORDS = {"laptop", "phone", "mobile", "car", "bike", "shirt", "shoes", "movie", "cricket", "python", "java", "exam", "college", "book", "pen", "watch", "hello", "hi", "hey", "joke", "funny", "lol", "haha", "love", "bro", "maga", "guru"}


def _phonetic_key(word: str) -> str:
    """Simple phonetic skeleton so 'chiken'/'chckn'/'chikn' all map closely."""
    w = (word or "").lower()
    w = re.sub(r"[^a-z]", "", w)
    w = w.replace("ph", "f").replace("ck", "k").replace("sh", "s").replace("ee", "i").replace("oo", "u").replace("aa", "a")
    w = re.sub(r"(.)\1+", r"\1", w)
    return w


def normalize_command_typos(text: str) -> str:
    """Fix obvious spelling mistakes in commands while preserving regional scripts."""
    if not text:
        return text
    tokens = text.split()
    out = []
    for tok in tokens:
        lead = re.match(r"^([^A-Za-z]*)", tok).group(1)
        trail = re.search(r"([^A-Za-z]*)$", tok).group(1)
        core = tok[len(lead): len(tok) - len(trail) if trail else len(tok)]
        low = core.lower()
        # Collapse 3+ repeated letters (e.g. "piizzzzaaa" -> "piizza")
        low_c = re.sub(r"(.)\1{2,}", r"\1\1", low)
        if low in CMD_TYPO_MAP:
            out.append(lead + CMD_TYPO_MAP[low] + trail)
        elif low_c in CMD_TYPO_MAP:
            out.append(lead + CMD_TYPO_MAP[low_c] + trail)
        elif re.sub(r"(.)\1+", r"\1", low) in CMD_TYPO_MAP:
            out.append(lead + CMD_TYPO_MAP[re.sub(r"(.)\1+", r"\1", low)] + trail)
        else:
            out.append(tok)
    return " ".join(out)


def smart_spellfix_dish(raw_query: str) -> Optional[str]:
    """Match heavily misspelled dish query to an actual Swiggy/Zomato menu item."""
    clean = normalize_command_typos((raw_query or "").strip()).lower()
    clean = re.sub(r"[^a-z\s]", " ", clean).strip()
    if not clean or len(clean) < 3:
        return None
    words = clean.split()
    if all(w in SAFE_SKIP_WORDS for w in words):
        return None

    menu_names = get_all_menu_item_names()
    q_phon = _phonetic_key(clean)
    best_name, best_score = None, 0.0

    for name in menu_names:
        nl = name.lower()
        if clean == nl:
            return name
        r_plain = SequenceMatcher(None, clean, nl).ratio()
        r_phon = SequenceMatcher(None, q_phon, _phonetic_key(nl)).ratio()
        score = max(r_plain, r_phon * 0.98)
        if score > best_score:
            best_score = score
            best_name = name

    if best_name and best_score >= 0.66:
        return best_name
    return None


def get_funny_chat_reply(raw_text: str, lang: str = "english") -> Optional[str]:
    """Return witty, friendly, relatable funny chat reply in English/Kanglish/Kannada/Hindi."""
    t = (raw_text or "").lower().strip()
    if not t:
        return None

    def pick_lang(en_list, kg_list, kn_list=None, hi_list=None):
        if lang == "kannada" and kn_list:
            return random.choice(kn_list)
        if lang in ("kanglish",) and kg_list:
            return random.choice(kg_list)
        if lang in ("hindi", "hinglish") and hi_list:
            return random.choice(hi_list)
        return random.choice(en_list)

    # Jokes & comedy
    if any(w in t for w in ("joke", "comedy", "funny", "make me laugh", "hasya", "ಜೋಕ್", "ಹಾಸ್ಯ", "चुटकुला", "जोक")):
        return pick_lang(
            [
                "Why did the masala dosa cross the road? To get to the coconut chutney on the other side! 🥞😂",
                "My phone battery lasts longer than my 'I will eat healthy today' promise! 🔋😅",
                "Why did the biryani get promoted? Because it had incredible layers! 🍛😎",
                "Doctor: You should cut down on pizza. Me: Okay, I'll cut it into 4 slices instead of 8! 🍕😂",
                "What's a dosa's favorite movie? *The Crispy Knight*! 🎬😄",
            ],
            [
                "Dosa doctor hatra hoythu, yaake gotha? Edge alli full crispy agbittittu antha! 🥞😂",
                "Nann diet plan simple maga: 'I see food, I eat it!' Especially Benne Masala Dosa! 😋",
                "Teacher: Name 3 types of biryani. Student: Monday, Wednesday, Sunday! 🍛🤣",
                "Pizza slice na 8 alla 4 piece madtidini — doctor kammi thinni andru! 🍕😂",
            ],
            [
                "ಮಸಾಲೆ ದೋಸೆ ಡಾಕ್ಟರ್ ಹತ್ರ ಹೋಯ್ತು… ಯಾಕೆ ಗೊತ್ತಾ? ಸುತ್ತ ಫುಲ್ ಕ್ರಿಸ್ಪಿ ಆಗಿತ್ತಂತೆ! 🥞😂",
                "ನನ್ನ ಡಯಟ್ ಪ್ಲಾನ್ ಸಿಂಪಲ್: ಊಟ ಕಂಡ್ರೆ ತಿನ್ನೋದು, ಡಯಟ್ ನಾಳೆ ನೋಡೋಣ! 😋🤣",
            ],
            [
                "डॉक्टर ने बोला पिज़्ज़ा कम खाओ… तो मैंने 8 के बजाय 4 स्लाइस कटवा लिए! 🍕😂",
                "बिरयानी का प्रमोशन क्यों हुआ? क्योंकि उसकी लेयर्स कमाल की थीं! 🍛🤣",
            ],
        )

    # Laughing / silly reactions
    if re.search(r"\b(?:haha+|hehe+|hihi+|lol+|lmao|rofl|xd|😂|🤣)\b", t):
        return pick_lang(
            [
                "Glad I made you smile! 😄 Happy tummy = happy life! Want to spin the 30-Game Arcade or grab a snack?",
                "Ayy look at that laugh! 😂 Careful, laughing burns calories — better order some Mysore Pak to recharge!",
                "Peak comedy achieved! 🏆 Now tell me: Biryani or Dosa?",
            ],
            [
                "Super naga maga! 😂 Naga madidre calories burn aagutte — Mysore Pak order madona refill ge! 😋",
                "Haha full vibe! 😄 Game aadona illa tasty food nodona?",
            ],
            ["ನಗುತ್ತಾ ಇರಿ! 😄 ನಕ್ಕರೆ ಕ್ಯಾಲೋರಿ ಬರ್ನ್ ಆಗುತ್ತೆ — ಬಿಸಿ ಬಿಸಿ ಮೈಸೂರು ಪಾಕ್ ಆರ್ಡರ್ ಮಾಡೋಣ್ವಾ! 😋"],
            ["हंसते रहो यार! 😄 हंसने से कैलोरी बर्न होती है — गरमागरम समोसा मंगवाएं? 😋"],
        )

    # Broke / no money / salary / student budget humor
    if any(w in t for w in ("no money", "broke", "duddu illa", "paise nahi", "salary", "empty wallet", "month end", "ದುಡ್ಡಿಲ್ಲ", "पैसे नहीं")):
        return pick_lang(
            [
                "Month-end survival mode unlocked! 💸 Don't worry, say 'open deals' or 'Idli Vada' — tasty food under ₹100!",
                "Wallet crying? Same energy! 😅 Check 'Live Deals' for max discounts before spending a single rupee!",
            ],
            [
                "Month-end struggle artha aagutte maga! 💸 Tension beda — 'open deals' heli, ₹100 olage sakkath food ide! 😎",
                "Wallet khali aadre enu tension? Idli Vada + Filter Coffee gang zindabad! ☕💪",
            ],
            ["ತಿಂಗಳ ಕೊನೆ ಬಜೆಟ್ ಅರ್ಥ ಆಗುತ್ತೆ! 💸 ಚಿಂತೆ ಬೇಡ — 'open deals' ಹೇಳಿ, ಕಡಿಮೆ ಬೆಲೆಯಲ್ಲಿ ಒಳ್ಳೆ ಊಟ ಇದೆ!"],
            ["महीने के अंत का दर्द समझता हूँ भाई! 💸 'open deals' बोलो, ₹100 के अंदर मस्त खाना मिलेगा!"],
        )

    # Diet / gym / fat humor
    if any(w in t for w in ("diet", "gym", "workout", "weight loss", "fat", "ಡಯಟ್", "ಜಿಮ್")):
        return pick_lang(
            [
                "Diet starts tomorrow… said everyone right before ordering Chicken Biryani! 💪🍛 Try 'open digital twin' for low-calorie swaps!",
                "Abs are made in the kitchen… unfortunately my kitchen makes Benne Masala Dosa! 😅",
            ],
            [
                "Diet naale inda maga — ivattu ondu plate Donne Biryani chalta hai! 😂 Check 'Digital Twin' for healthy swaps!",
                "Gym ge hogtiro? Super! Ragi Mudde + Protein combo try madi — OG Karnataka fitness! 💪",
            ],
            ["ಡಯಟ್ ನಾಳೆಯಿಂದ ಅಲ್ವಾ? 😂 ಇವತ್ತು ರಾಗಿ ಮುದ್ದೆ ಟ್ರೈ ಮಾಡಿ — ಹೆಲ್ದಿ + ಟೇಸ್ಟಿ! 💪"],
            ["डाइट कल से शुरू होगी… आज तो बिरयानी बनती है! 😂"],
        )

    # Exam / college / project / monday / sleepy humor
    if any(w in t for w in ("exam", "college", "homework", "assignment", "monday", "sleepy", "niddhe", "neend", "tired", "bore", "bored")):
        return pick_lang(
            [
                "Brain at 2% battery? ⚡ Recharge immediately with Filter Coffee and a quick round of Biryani Snake in the 30-Game Arcade!",
                "Monday/exam stress detected! ☕ Prescription: 1 Masala Dosa + 1 Filter Coffee + 0 worries!",
                "Boredom alert! 🚨 Say 'open games' — we have 30 mini-games waiting for you!",
            ],
            [
                "Exam/boredom stress FULL detect aagide! ☕ Remedy: 1 Filter Coffee + 30 Games Arcade! 'open games' heli maga! 😎",
                "Niddhe bartidya? Strong Filter Coffee kudidre brain turbo mode ge hogutte! ⚡",
            ],
            ["ಬೋರ್ ಆಗ್ತಿದೆಯಾ? 'open games' ಹೇಳಿ — 30 ಮಜವಾದ ಗೇಮ್‌ಗಳು ಕಾಯುತ್ತಿವೆ! 🎮☕"],
            ["बोर हो रहे हो? 'open games' बोलो — 30 मज़ेदार गेम्स इंतज़ार कर रहे हैं! 🎮☕"],
        )

    # Roast me / playful banter
    if any(w in t for w in ("roast me", "marry me", "love you", "luv u", "you are cute", "miss you", "single", "girlfriend", "boyfriend")):
        return pick_lang(
            [
                "I'd roast you, but you're not a Kundapura Chicken Ghee Roast! 🔥😂",
                "Love you too — as much as Bengaluru loves Benne Masala Dosa! ❤️🥞",
                "Single? No problem! Biryani never breaks your heart and always shows up hot! 🍛❤️",
                "Marry me? Wait let's check our Taste DNA compatibility first! 🧬😄",
            ],
            [
                "Roast madbeka? Neevu Ghee Roast alla, aadre comedy piece pakka! 🔥😂",
                "Love you too maga — Bengaluru ge Benne Dosa ishta iruvastu! ❤️🥞",
                "Single antha feel beda guru — Biryani yavattu dhoka kodalla, bisi bisi barutte! 🍛😂",
            ],
            ["ಸಿಂಗಲ್ ಅಂತ ಚಿಂತೆ ಬೇಡ — ಬಿರಿಯಾನಿ ಯಾವತ್ತೂ ಕೈ ಕೊಡಲ್ಲ, ಬಿಸಿ ಬಿಸಿ ಮನೆಗೆ ಬರುತ್ತೆ! 🍛😂"],
            ["प्यार? बिरयानी कभी धोखा नहीं देती, हमेशा गरम आती है! 🍛❤️😂"],
        )

    # Friendly Desi slang greetings (maga, guru, macha, bro, boss, anna)
    if re.search(r"^(?:maga|guru|macha|machaa|bro|boss|anna|bhai|yaar|dost|machan)[!.,\s]*$", t) or (len(t.split()) <= 3 and any(w in t.split() for w in ("maga", "guru", "macha", "bro", "bhai", "yaar"))):
        return pick_lang(
            ["Yo boss! 😎 What's the vibe — food, jokes, games, or SquadCart with friends?"],
            [
                "Boli maga! 😎 Enu scene — Biryani, jokes, 30 Games, illa SquadCart party?",
                "Hey guru! Full ready idini — order madona illa timepass chat madona? 🔥",
            ],
            ["ಹೇಳಿ ಗುರು! 😎 ಊಟ, ಜೋಕ್ಸ್, ಗೇಮ್ಸ್ — ಏನು ಬೇಕು ಹೇಳಿ!"],
            ["बोलो भाई! 😎 क्या सीन है — बिरयानी, जोक्स, या गेम्स?"],
        )

    # Pizza vs Biryani
    if "biryani" in t and "pizza" in t and ("or" in t or "vs" in t or "better" in t):
        return pick_lang(
            ["Impossible question! 😅 Pizza is a crush, Biryani is TRUE LOVE! Why not order both in SquadCart?"],
            ["Tough question maga! Pizza temporary, Biryani emotion! 😂 Eradu order madona!"],
        )

    return None
