"""
Step 3: Use Gemini API to understand user messages in Kannada, English, Hindi, or Kanglish.

Rules enforced here:
- API key is loaded ONLY from backend/.env (never hardcoded or sent to the app).
- Answers ONLY food ordering questions.
- Detects the user's language and returns reply_message in the same language.
- Gemini NEVER invents prices or discounts — it only extracts dish, quantity,
  budget, and veg_only. All prices come from backend/pricing.py + JSON files.
"""

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger("ai_order.parser")

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types

from local_ai import parse_with_local_ai
from pricing import compare_food_options, print_comparison
from recipes import get_dish_preparation
from smart_features import build_smart_combo, estimate_nutrition, get_surprise_pick

# Load environment variables from backend/.env
ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM_PROMPT = """
You are the message-understanding assistant for a college AI food ordering app
that compares dummy Swiggy and Zomato menus.

Your job is ONLY to understand the user's message and return valid JSON with these exact keys:
{
  "is_food_request": boolean,
  "intent": "search" | "recipe" | "casual_chat" | "confirm_order" | "cancel_order" | "off_topic",
  "language": string (e.g. "english", "kannada", "kanglish", "hindi", "hinglish", "tamil", "telugu", "malayalam", or any language the user wrote in),
  "dish": string or null,
  "quantity": integer (at least 1, default 1),
  "budget": number or null,
  "veg_only": boolean,
  "reply_message": string
}

STRICT RULES:
1. Support ALL human languages (English, Kannada, Kanglish, Hindi, Hinglish, Tamil,
   Telugu, Malayalam, Marathi, Bengali, Spanish, French, Arabic, Japanese, etc.).
2. ALWAYS write "reply_message" in the EXACT same language and script as the user's message.
   - Example English: "Sure! Comparing 2 chicken biryani options under Rs.400."
   - Example Kannada: "ಖಂಡಿತ! 400 ಒಳಗೆ 2 ಚಿಕನ್ ಬಿರಿಯಾನಿ ಆಪ್ಷನ್‌ಗಳನ್ನು ಹುಡುಕುತ್ತಿದ್ದೇನೆ."
   - Example Kanglish: "Sari! 400 olage 2 chicken biryani options compare maduttiddene."
   - Example Hindi: "ज़रूर! 400 के अंदर 2 चिकन बिरयानी ऑप्शन खोज रहा हूँ।"
   - Example Hinglish: "Zaroor! 400 ke andar 2 chicken biryani options dhoondh raha hoon."
   - Example Tamil: "நிச்சயமாக! 400க்குள் 2 சிக்கன் பிரியாணி விருப்பங்களைத் தேடுகிறேன்."
   - Example Telugu: "తప్పకుండా! 400 లోపు 2 చికెన్ బిర్యానీ ఆప్షన్లను వెతుకుతున్నాను."
   - Example Malayalam: "തീർച്ചയായും! 400-നുള്ളിൽ 2 ചിക്കൻ ബിരിയാணி ഓപ്ഷനുകൾ തിരയുന്നു."
3. Friendly casual chat & food-only balance:
   - If the user sends greetings or friendly timepass chat (examples: "hi", "hlo", "hello", "namaskara",
     "how are you", "hegidira", "good morning", "good night", "bore agtide", "i am bored",
     "tell me a joke", "thank you", "who are you", "haha", "sakkath", "bye"),
     set "is_food_request": true, "intent": "casual_chat", "dish": null, and respond warmly
     and naturally in the SAME language and script (and optionally invite them to play the 7 mini-games
     or order food).
   - For serious unrelated tasks (example: write Python code, solve math homework, stock prices,
     weather report), set "is_food_request": false, "intent": "off_topic", "dish": null, and politely
     reply in the user's language that you focus on food ordering and friendly foodie chat.
4. Translate dish names to simple English so Python can search the JSON menu.
   - Examples: "koli biryani" / "ಚಿಕನ್ ಬಿರಿಯಾನಿ" / "चिकन बिरयानी" -> "chicken biryani"
   - "masale dose" / "ಮಸಾಲೆ ದೋಸೆ" -> "masala dosa"
   - "motte biryani" / "anda biryani" -> "egg biryani"
5. Understand numbers in Kannada, Kanglish, Hindi, and English:
   - ondu/ಒಂದು/ek/एक = 1, eradu/ಎರಡು/do/दो = 2, mooru/ಮೂರು/teen/तीन = 3, etc.
   - Understand budget phrases like "400 olage", "400 ಒಳಗೆ", "400 ke andar", "under 400".
6. NEVER invent or mention any price, discount, rating, restaurant name, or delivery time
   in "reply_message". Python will fetch exact data from JSON files.
7. Confirmation / Recipe intents:
   - If user asks how a dish (or their ordered food) is prepared, cooked, made, its recipe, or ingredients
     (example: "how is ragi mudde made?", "hege ready madide?", "ಮುದ್ದೆ ಹೇಗೆ ಮಾಡುವುದು?", "kaise banate hain?"),
     set "intent": "recipe", "is_food_request": true, and put the dish name in "dish" (or null if they mean their last order).
   - If user clearly says "Yes" / "Confirm" / "Haudo Yes" / "Haan order karo", set
     "intent": "confirm_order" and "is_food_request": true.
   - If user says "No" / "Cancel" / "Beda" / "Nahi", set
     "intent": "cancel_order" and "is_food_request": true.
8. Return ONLY raw JSON (no markdown fences, no extra text).
"""


def _get_client() -> genai.Client:
    """Create a Gemini client using GEMINI_API_KEY from backend/.env."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise RuntimeError(
            "GEMINI_API_KEY is missing! Copy backend/.env.example to backend/.env "
            "and add your real Gemini API key."
        )
    return genai.Client(api_key=api_key)


def _clean_parsed_output(data: dict) -> dict:
    """Validate and normalize fields returned by Gemini."""
    is_food = bool(data.get("is_food_request", False))
    intent = data.get("intent", "off_topic")
    if intent not in ("search", "recipe", "casual_chat", "confirm_order", "cancel_order", "off_topic"):
        intent = "search" if is_food else "off_topic"

    language = str(data.get("language", "english")).strip().lower() or "english"

    dish = data.get("dish")
    if isinstance(dish, str):
        dish = dish.strip().lower() or None
    else:
        dish = None

    try:
        quantity = max(1, int(data.get("quantity") or 1))
    except (TypeError, ValueError):
        quantity = 1

    raw_budget = data.get("budget")
    try:
        budget = float(raw_budget) if raw_budget is not None else None
        if budget is not None and budget <= 0:
            budget = None
    except (TypeError, ValueError):
        budget = None

    veg_only = bool(data.get("veg_only", False))
    reply_message = str(data.get("reply_message", "")).strip()

    if not is_food:
        intent = "off_topic"
        dish = None

    return {
        "is_food_request": is_food,
        "intent": intent,
        "language": language,
        "dish": dish,
        "quantity": quantity,
        "budget": budget,
        "veg_only": veg_only,
        "reply_message": reply_message,
    }


def _try_openai_parse(clean_message: str) -> dict | None:
    """Use OpenAI ChatGPT API when OPENAI_API_KEY is set on the backend."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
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
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"User message: {clean_message}"},
            ],
        },
        timeout=20,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return json.loads((content or "").strip())


def parse_user_message(message: str) -> dict:
    """Send user message to ChatGPT (if OPENAI_API_KEY set) or Gemini and return clean JSON."""
    clean_message = message.strip()
    if not clean_message:
        return _clean_parsed_output(
            {
                "is_food_request": False,
                "intent": "off_topic",
                "language": "english",
                "reply_message": "Please type the food you want to order.",
            }
        )

    # 1. Prefer OpenAI ChatGPT if OPENAI_API_KEY is configured
    fallback_reason = None
    try:
        openai_parsed = _try_openai_parse(clean_message)
        if openai_parsed is not None:
            res = _clean_parsed_output(openai_parsed)
            res["model"] = "openai_chatgpt"
            return res
    except Exception as err:
        fallback_reason = f"OpenAI unavailable ({type(err).__name__}); using local AI."
        logger.warning("OpenAI parse failed: %s", err)

    # 2. Otherwise use Gemini API if a valid GEMINI_API_KEY is configured
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key and api_key != "your_gemini_api_key_here":
        if not api_key.startswith("AIza"):
            fallback_reason = "GEMINI_API_KEY format looks invalid (expected 'AIza...'). Using local AI."
            logger.warning(fallback_reason)
        else:
            try:
                client = _get_client()
                response = client.models.generate_content(
                    model=DEFAULT_MODEL,
                    contents=f"User message: {clean_message}",
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )
                raw_text = (response.text or "").strip()
                res = _clean_parsed_output(json.loads(raw_text))
                res["model"] = "gemini_api"
                return res
            except Exception as err:
                fallback_reason = f"Gemini API error ({type(err).__name__}); using local AI."
                logger.warning("Gemini parse failed: %s", err)

    # 3. Seamless fallback to our trained local TF-IDF Cosine AI model (zero API key needed!)
    local_res = parse_with_local_ai(clean_message)
    if fallback_reason:
        local_res["ai_fallback_reason"] = fallback_reason
    return local_res


def handle_food_query(
    message: str,
    check_time: str | None = None,
    user_location: str | None = None,
    last_ordered_dish: str | None = None,
) -> dict:
    """
    Full chat flow:
    1. Understand message using Gemini (any language).
    2. Reject non-food questions politely in user's language.
    3. For recipe / preparation questions, return step-by-step recipe in user's language.
    4. For food searches, fetch exact prices & 4 options from pricing.py.
    """
    parsed = parse_user_message(message)

    if not parsed["is_food_request"] or parsed["intent"] == "off_topic":
        return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": None}

    if parsed["intent"] == "recipe":
        dish_name = parsed["dish"] or (last_ordered_dish.strip() if last_ordered_dish else "")
        if not dish_name:
            return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": None}
        recipe = get_dish_preparation(dish_name, language=parsed["language"])
        return {"parsed": parsed, "comparison": None, "recipe": recipe, "combo": None, "surprise": None, "nutrition": None}

    if parsed["intent"] == "combo":
        try:
            combo = build_smart_combo(
                budget=float(parsed["budget"] or 350.0),
                veg_only=bool(parsed["veg_only"]),
                check_time=check_time,
            )
            return {"parsed": parsed, "comparison": None, "recipe": None, "combo": combo, "surprise": None, "nutrition": None}
        except ValueError:
            return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": None}

    if parsed["intent"] == "surprise":
        try:
            surprise = get_surprise_pick(
                mood="spicy" if "spicy" in message.lower() else ("sweet" if "sweet" in message.lower() else ("karnataka" if "karnataka" in message.lower() else "any")),
                veg_only=bool(parsed["veg_only"]),
                max_budget=parsed["budget"],
                check_time=check_time,
            )
            return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": surprise, "nutrition": None}
        except ValueError:
            return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": None}

    if parsed["intent"] == "nutrition":
        dish_name = parsed["dish"] or (last_ordered_dish.strip() if last_ordered_dish else "")
        if not dish_name:
            return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": None}
        nutr = estimate_nutrition(dish_name)
        return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": nutr}

    if parsed["intent"] in ("casual_chat", "confirm_order", "cancel_order"):
        return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": None}

    if not parsed["dish"]:
        return {"parsed": parsed, "comparison": None, "recipe": None, "combo": None, "surprise": None, "nutrition": None}

    comparison = compare_food_options(
        query=parsed["dish"],
        quantity=parsed["quantity"],
        budget=parsed["budget"],
        veg_only=parsed["veg_only"],
        check_time=check_time,
        user_location=user_location,
    )
    return {"parsed": parsed, "comparison": comparison, "recipe": None, "combo": None, "surprise": None, "nutrition": None}


if __name__ == "__main__":
    print("=== AI Food Order - Step 3 Gemini Parser Test ===")
    user_msg = input("Type your food message (Kannada/English/Hindi/Kanglish): ").strip()
    time_input = input("Enter test time HH:MM (press Enter for current time): ").strip()
    check_time = time_input if time_input else None

    try:
        output = handle_food_query(user_msg, check_time=check_time)
    except RuntimeError as err:
        print(f"\nSetup needed: {err}")
        raise SystemExit(1)

    parsed_info = output["parsed"]
    print("\n--- Gemini Understanding ---")
    print(json.dumps(parsed_info, indent=2, ensure_ascii=False))

    if output["comparison"] is not None:
        print_comparison(output["comparison"])
    else:
        print(f"\nAssistant Reply: {parsed_info['reply_message']}")
