"""
Step-by-step food preparation / recipe guide for ordered dishes.

- If GEMINI_API_KEY is configured in environment/.env, uses Gemini to generate
  accurate step-by-step preparation info in the user's exact language.
- Otherwise uses a clean built-in kitchen guide covering Karnataka specialties,
  Indian favorites, and world cuisines (with a category-aware fallback so every
  menu dish returns useful steps with zero errors).
"""

import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

BUILTIN_RECIPES: dict[str, dict] = {
    "ragi mudde": {
        "prep_time": "20 mins",
        "ingredients": ["Ragi flour", "Water", "Salt", "Ghee (optional)"],
        "steps": [
            "Boil water in a thick-bottomed pot with a pinch of salt and a drop of ghee.",
            "Lower the flame and sprinkle a little ragi flour to form a light paste, then bring back to a boil.",
            "Add the remaining ragi flour slowly in one mound without stirring immediately.",
            "Cook covered on low heat for 4–5 minutes until steam comes through the flour.",
            "Stir vigorously with a wooden stick (mudde kolu) until smooth and lump-free.",
            "Wet your hands with cool water and roll into soft round balls. Serve hot with bassaru or soppu saaru.",
        ],
    },
    "bassaru": {
        "prep_time": "30 mins",
        "ingredients": ["Mixed greens (palak/amaranth)", "Toor dal", "Garlic", "Dry red chillies", "Cumin & pepper", "Tamarind", "Onion", "Oil & mustard seeds"],
        "steps": [
            "Boil mixed leafy greens and toor dal together in water until soft and cooked.",
            "Strain the clear nutritious broth (kattu) into a separate bowl — keep cooked greens/dal aside for palya.",
            "Roast dry red chillies, garlic, cumin, peppercorns, and a little onion with a teaspoon of oil.",
            "Grind the roasted spices with grated coconut and tamarind into a smooth masala paste.",
            "Mix the ground masala into the strained broth with salt and simmer for 8–10 minutes.",
            "Temper with mustard seeds, curry leaves, and crushed garlic. Serve hot over Ragi Mudde.",
        ],
    },
    "jolada rotti": {
        "prep_time": "25 mins",
        "ingredients": ["Jowar (sorghum) flour", "Hot boiling water", "Salt", "Dry flour for dusting"],
        "steps": [
            "Pour boiling hot water gradually into jowar flour with a pinch of salt to gelatinize the starch.",
            "Mix with a spoon until warm enough to handle, then knead firmly for 5 minutes until smooth and pliable.",
            "Divide into lemon-sized dough balls and dust a flat board with dry jowar flour.",
            "Pat gently with your palm (or roll lightly) into a thin, even round flatbread.",
            "Transfer onto a hot iron tawa and brush the top surface lightly with a wet cloth.",
            "Cook until bubbles form, flip once, and puff lightly over direct flame. Serve with ennegayi & peanut chutney.",
        ],
    },
    "bisi bele bath": {
        "prep_time": "40 mins",
        "ingredients": ["Rice", "Toor dal", "Mixed vegetables", "Tamarind extract", "Bisi bele bath masala", "Ghee", "Cashews", "Mustard seeds & curry leaves"],
        "steps": [
            "Pressure cook rice, toor dal, and chopped vegetables (carrot, beans, peas) until soft and mushy.",
            "Soak tamarind in warm water and extract thick pulp.",
            "Boil tamarind juice with turmeric, salt, jaggery, and bisi bele bath masala until raw smell fades.",
            "Fold the cooked rice-dal-vegetable mixture into the spiced broth, adjusting water to a porridge consistency.",
            "Simmer gently on low heat for 6–8 minutes so flavors absorb evenly.",
            "Prepare a rich ghee tempering with mustard seeds, curry leaves, hing, dry chillies, and golden cashews. Pour on top and serve hot with boondi.",
        ],
    },
    "chicken biryani": {
        "prep_time": "55 mins",
        "ingredients": ["Basmati rice", "Chicken", "Curd/yogurt", "Fried onions (birista)", "Ginger-garlic paste", "Mint & coriander", "Whole spices", "Biryani masala", "Ghee & saffron"],
        "steps": [
            "Marinate cleaned chicken with curd, ginger-garlic paste, turmeric, chilli powder, biryani masala, mint, coriander, and fried onions for 30–60 minutes.",
            "Soak basmati rice for 20 minutes, then parboil with whole spices (bay leaf, cardamom, cloves, cinnamon) until 70% cooked. Drain.",
            "Cook the marinated chicken in a heavy-bottomed handi until tender and oil starts to separate.",
            "Layer the 70%-cooked rice evenly over the chicken gravy.",
            "Top with saffron milk, ghee, extra mint leaves, and crispy fried onions.",
            "Seal the pot tightly (dum) and cook on very low flame for 15–20 minutes. Rest 5 minutes before fluffing and serving with raita.",
        ],
    },
    "donne biryani": {
        "prep_time": "45 mins",
        "ingredients": ["Short-grain jeera samba/seera rice", "Chicken", "Fresh mint & coriander", "Green chillies", "Ginger & garlic", "Whole spices", "Ghee", "Curd"],
        "steps": [
            "Grind fresh mint, coriander, green chillies, ginger, garlic, and roasted whole spices into a vibrant green paste.",
            "Heat ghee and oil in a deep pot; sauté sliced onions until golden.",
            "Add the green masala paste and sauté until aromatic and the raw smell disappears.",
            "Add marinated chicken and curd, cooking until the chicken is tender and coated in green gravy.",
            "Pour in measured hot water and bring to a rolling boil; add soaked short-grain rice and salt.",
            "Cover tightly and cook on low flame until fluffy and aromatic. Traditionally served in dried palm leaf bowls (donne).",
        ],
    },
    "mysore masala dosa": {
        "prep_time": "25 mins",
        "ingredients": ["Fermented dosa batter", "Red garlic chutney", "Boiled spiced potato palya", "Ghee/butter"],
        "steps": [
            "Prepare red garlic chutney by grinding soaked dry red chillies, garlic, roasted gram, cumin, and tamarind.",
            "Mash boiled potatoes and mix into sautéed onions, mustard seeds, curry leaves, green chillies, and turmeric.",
            "Heat a cast-iron tawa, ladle dosa batter, and spread thinly in circular strokes.",
            "Drizzle generous ghee around the edges and let the base turn golden crisp.",
            "Spread a bold layer of spicy Mysore red garlic chutney across the inside of the dosa.",
            "Place a scoop of potato palya in the center, fold neatly, and serve hot with coconut chutney & sambar.",
        ],
    },
    "benne masala dosa": {
        "prep_time": "25 mins",
        "ingredients": ["Thick fermented dosa batter (with poha & rice)", "Fresh white butter (benne)", "Mildly spiced potato palya", "Coconut chutney"],
        "steps": [
            "Heat a thick seasoned iron tawa until medium-hot.",
            "Pour slightly thick fermented batter and spread into a medium circle — keep edges slightly puffy and crisp.",
            "Add a generous dollop of fresh white butter (benne) over the top and sides.",
            "Roast slowly until the underside turns deep golden-brown and crunchy while the inside stays soft.",
            "Add mild, buttery potato palya inside and fold into a triangle or roll.",
            "Serve immediately with an extra pat of white butter and smooth Davangere-style coconut chutney.",
        ],
    },
    "masala dosa": {
        "prep_time": "25 mins",
        "ingredients": ["Fermented rice-urad batter", "Boiled potatoes", "Onion", "Mustard seeds", "Curry leaves", "Turmeric", "Ghee/oil"],
        "steps": [
            "Sauté mustard seeds, chana dal, curry leaves, green chillies, and onions until soft.",
            "Add turmeric, salt, and mashed boiled potatoes to prepare the golden palya filling.",
            "Spread a ladle of fermented batter thinly onto a hot greased tawa.",
            "Drizzle ghee or oil along the edges until crispy and golden underneath.",
            "Place potato palya across the center and fold carefully.",
            "Serve hot with fresh coconut chutney and steaming sambar.",
        ],
    },
    "neer dosa": {
        "prep_time": "20 mins",
        "ingredients": ["Soaked raw rice", "Fresh grated coconut", "Water", "Salt", "Oil"],
        "steps": [
            "Soak raw rice for 3–4 hours and grind with grated coconut into a very smooth paste.",
            "Add plenty of water and salt until the batter is thin and watery (like milk).",
            "Heat a flat non-stick or iron pan lightly greased with oil.",
            "Swirl a thin ladle of watery batter quickly across the pan to form lacy edges.",
            "Cover immediately with a lid and steam-cook for about 45–60 seconds (do not flip).",
            "Fold gently into a triangle and serve with kori rotti gravy, chicken sukka, or sweet coconut-jaggery mix.",
        ],
    },
    "kori rotti": {
        "prep_time": "45 mins",
        "ingredients": ["Crispy thin rice wafers (rotti)", "Chicken", "Byadgi red chillies", "Coriander seeds & cumin", "Fresh coconut", "Tamarind", "Onion & curry leaves"],
        "steps": [
            "Dry roast Byadgi red chillies, coriander seeds, cumin, fenugreek, peppercorns, garlic, and cloves.",
            "Grind roasted spices with freshly grated coconut and tamarind into a rich silky Kundapura/Mangalore paste.",
            "Sauté onions, curry leaves, and chicken pieces until lightly seared.",
            "Add the coconut masala paste with water and salt; simmer until chicken is tender and flavorful.",
            "Arrange crisp thin rice wafers (kori rotti) on a serving plate.",
            "Ladle hot spicy chicken curry generously right over the wafers so they soften slightly while staying tasty.",
        ],
    },
    "kundapura chicken ghee roast": {
        "prep_time": "40 mins",
        "ingredients": ["Chicken", "Generous pure ghee", "Byadgi red chillies", "Curd", "Tamarind", "Garlic", "Fenugreek & coriander seeds", "Jaggery & curry leaves"],
        "steps": [
            "Marinate chicken pieces with thick curd, turmeric, and a little lemon juice for 30 minutes.",
            "Dry roast Byadgi chillies, peppercorns, cloves, cumin, fenugreek, and coriander seeds; grind with garlic and tamarind to a fiery red paste.",
            "Heat plenty of pure ghee in a wide pan and cook marinated chicken until almost done.",
            "Add the ground red masala paste and sauté slowly on medium flame until the ghee separates cleanly.",
            "Balance the heat with a pinch of jaggery, salt, and crisp curry leaves.",
            "Roast until the chicken is richly coated in glossy red ghee masala. Serve hot with neer dosa or appam.",
        ],
    },
    "coorg pandi curry": {
        "prep_time": "55 mins",
        "ingredients": ["Pork pieces", "Roasted dark Coorg masala (coriander, cumin, pepper, mustard)", "Kachampuli (black vinegar)", "Onions", "Ginger & garlic", "Green chillies"],
        "steps": [
            "Dry roast coriander seeds, cumin, peppercorns, cloves, cinnamon, and mustard seeds until dark brown and aromatic; grind finely.",
            "Cook pork with turmeric, salt, and a little water until partially tender.",
            "Sauté sliced onions, crushed ginger, garlic, and green chillies until golden.",
            "Add the dark roasted Coorg spice powder and combine thoroughly with the pork.",
            "Simmer slowly on low flame until meat is tender and coated in deep dark gravy.",
            "Finish with a splash of tangy Kachampuli vinegar and curry leaves. Serve with akki rotti or kadubu.",
        ],
    },
    "holige (obbattu)": {
        "prep_time": "50 mins",
        "ingredients": ["Chana dal (or toor dal)", "Jaggery", "Cardamom", "Maida/wheat dough", "Turmeric", "Ghee"],
        "steps": [
            "Boil chana dal until soft, drain thoroughly, and mash with powdered jaggery over low heat until thick (hoorana).",
            "Flavor the sweet filling with freshly crushed cardamom and nutmeg, then let cool into smooth balls.",
            "Knead soft elastic dough with maida, a pinch of turmeric, salt, and oil; rest for 30 minutes.",
            "Flatten a dough ball, place a larger hoorana ball inside, and seal gently without air pockets.",
            "Roll thinly on a greased banana leaf or parchment sheet into an even round flatbread.",
            "Roast on a hot tawa with ghee on both sides until golden-spotted. Serve warm with extra ghee or milk.",
        ],
    },
    "mysore pak": {
        "prep_time": "30 mins",
        "ingredients": ["Besan (gram flour)", "Sugar", "Water", "Generous pure melted ghee"],
        "steps": [
            "Sieve gram flour finely and keep warm melted ghee ready in a separate pan.",
            "Boil sugar and water until it reaches a single-string consistency.",
            "Lower the flame and whisk in sieved gram flour continuously to avoid lumps.",
            "Pour hot melted ghee one ladle at a time, stirring steadily as the mixture absorbs ghee.",
            "Continue until the mixture becomes frothy, porous, and leaves the sides of the pan.",
            "Pour into a greased tray, level gently, cut into warm rectangles, and let cool before serving.",
        ],
    },
    "puliyogare": {
        "prep_time": "30 mins",
        "ingredients": ["Steamed rice", "Tamarind pulp", "Puliyogare gojju powder", "Peanuts", "Chana & urad dal", "Mustard seeds", "Dry red chillies", "Jaggery & curry leaves"],
        "steps": [
            "Cook rice so grains remain separate and cool slightly with a teaspoon of gingelly oil.",
            "Heat oil; crackle mustard seeds, dry red chillies, chana dal, urad dal, curry leaves, and peanuts.",
            "Add thick tamarind extract, turmeric, salt, and a small piece of jaggery; boil until thick and glossy.",
            "Stir in roasted puliyogare masala powder (coriander, sesame, fenugreek, pepper, dry coconut) until oil separates.",
            "Gently mix the thick gojju paste into the cooled rice until evenly coated.",
            "Rest for 15 minutes so the tangy, nutty flavor deepens before serving.",
        ],
    },
    "veg pulao": {
        "prep_time": "30 mins",
        "ingredients": ["Basmati or jeera rice", "Mixed vegetables", "Whole spices", "Onion", "Mint & coriander", "Ginger-garlic paste", "Ghee"],
        "steps": [
            "Soak rice for 15 minutes and drain cleanly.",
            "Heat ghee in a pan and temper whole spices (bay leaf, cardamom, cloves, cinnamon, shahi jeera).",
            "Sauté sliced onions, green chillies, and ginger-garlic paste until translucent.",
            "Toss in chopped carrots, beans, peas, and potato with mint leaves and salt.",
            "Add drained rice and stir gently for 1 minute to coat with ghee.",
            "Pour hot water (1:2 ratio), cover tightly, and simmer until tender and fluffy. Serve with raita.",
        ],
    },
    "paneer butter masala": {
        "prep_time": "30 mins",
        "ingredients": ["Fresh paneer cubes", "Ripe tomatoes", "Cashews", "Onion", "Butter & cream", "Ginger-garlic paste", "Kashmiri chilli powder", "Garam masala & kasuri methi"],
        "steps": [
            "Simmer tomatoes, onions, cashews, and ginger-garlic until soft, then blend into a velvety smooth puree.",
            "Melt butter in a pan and bloom Kashmiri red chilli powder for rich color.",
            "Pour in the strained tomato-cashew puree and cook until butter begins to rise.",
            "Add garam masala, salt, and a pinch of sugar to balance the tanginess.",
            "Gently fold in soft paneer cubes and simmer for 3–4 minutes.",
            "Finish with fresh cream, crushed kasuri methi, and a small knob of butter. Serve with naan or jeera rice.",
        ],
    },
    "margherita pizza": {
        "prep_time": "25 mins",
        "ingredients": ["Hand-stretched pizza dough", "Crushed tomato sauce", "Fresh mozzarella cheese", "Olive oil", "Fresh basil leaves", "Salt & oregano"],
        "steps": [
            "Stretch fermented pizza dough gently into a thin round base with a slightly thicker crust edge.",
            "Spread seasoned crushed tomato sauce evenly, leaving a small border around the crust.",
            "Tear fresh mozzarella evenly across the sauce and drizzle lightly with olive oil.",
            "Bake in a very hot oven (230–250°C) for 8–12 minutes until the crust blisters and cheese bubbles golden.",
            "Top immediately with fresh basil leaves, oregano, and optional chilli flakes.",
            "Slice hot and serve straight out of the oven.",
        ],
    },
    "gobi manchurian": {
        "prep_time": "30 mins",
        "ingredients": ["Cauliflower florets", "Maida & cornflour", "Garlic & ginger", "Onion & capsicum", "Soy sauce", "Chilli & tomato sauce", "Spring onions"],
        "steps": [
            "Blanch cauliflower florets briefly in hot salted water and drain completely.",
            "Coat florets in a seasoned maida-cornflour batter and fry until crisp and golden.",
            "In a hot wok, stir-fry finely chopped garlic, ginger, green chillies, onions, and capsicum on high flame.",
            "Add soy sauce, red chilli sauce, tomato ketchup, and a splash of vinegar.",
            "Pour in a light cornflour slurry to thicken into a glossy coating sauce.",
            "Toss the crispy gobi florets quickly in the sauce, garnish with spring onions, and serve immediately.",
        ],
    },
    "masala chai": {
        "prep_time": "10 mins",
        "ingredients": ["Water", "Milk", "Black tea leaves", "Crushed ginger", "Green cardamom", "Sugar"],
        "steps": [
            "Bring water to a boil with freshly crushed ginger and green cardamom pods.",
            "Add black tea leaves and simmer for 2 minutes until deep amber color develops.",
            "Pour in fresh milk and sugar to taste.",
            "Bring to a frothy rolling boil, lower flame briefly, and boil once more for rich body.",
            "Strain cleanly through a fine mesh into warm cups and serve hot.",
        ],
    },
    "filter coffee": {
        "prep_time": "15 mins",
        "ingredients": ["Coffee-chicory filter powder", "Hot boiling water", "Fresh hot milk", "Sugar"],
        "steps": [
            "Pack finely ground coffee-chicory powder lightly into the upper chamber of a traditional brass filter.",
            "Pour boiling hot water slowly over it, cover, and let it drip for 10–15 minutes to form thick decoction.",
            "Boil fresh milk until rich and steaming.",
            "Pour desired strength of fresh decoction into a tumbler (davara) and add hot milk and sugar.",
            "Pull back and forth between davara and tumbler from height to create thick aromatic froth.",
            "Serve immediately piping hot.",
        ],
    },
}


def _category_fallback_steps(dish: str) -> dict:
    """Return honest, helpful general step-by-step preparation info for any menu dish."""
    d = dish.strip().lower()
    if any(w in d for w in ("roti", "rotti", "paratha", "parotta", "naan", "kulcha", "chapati")):
        return {
            "prep_time": "25 mins",
            "ingredients": ["Grain flour", "Warm water", "Salt", "Oil or ghee"],
            "steps": [
                f"Prepare soft, smooth dough using quality flour, salt, and water suited for {dish}.",
                "Rest the dough briefly so the flatbread stays tender and easy to shape.",
                "Divide into even portions and roll or pat gently into thin rounds.",
                "Cook on a hot iron tawa or tandoor until golden spots appear on both sides.",
                "Brush lightly with warm ghee or butter and serve hot with chutney or curry.",
            ],
        }
    if any(w in d for w in ("dosa", "idli", "vada", "paddu", "bath", "avalakki", "poha", "buns")):
        return {
            "prep_time": "25 mins",
            "ingredients": ["Rice / lentils / semolina", "Fresh herbs & curry leaves", "Mild Karnataka spices", "Ghee or oil"],
            "steps": [
                f"Prepare fresh batter or soaked grains specifically for {dish}.",
                "Season lightly with mustard seeds, curry leaves, green chillies, and ginger as needed.",
                "Cook fresh on a hot tawa, steamer, or kadai until the ideal texture develops.",
                "Finish with a light drizzle of aromatic ghee for authentic flavor.",
                "Serve hot alongside fresh coconut chutney and steaming sambar.",
            ],
        }
    if any(w in d for w in ("payasa", "holige", "pak", "peda", "kunda", "laddu", "chiroti", "karanji", "jamun", "jalebi", "kulfi", "halwa", "brownie", "waffle", "pancake")):
        return {
            "prep_time": "35 mins",
            "ingredients": ["Milk / flour / lentils", "Sugar or jaggery", "Pure ghee", "Cardamom & dry fruits"],
            "steps": [
                f"Measure and prepare base ingredients carefully for {dish}.",
                "Slow-cook with milk, jaggery, or sugar syrup on gentle heat for rich aroma.",
                "Add pure ghee and fragrant cardamom or vanilla at the right temperature.",
                "Shape, bake, fry, or chill to the traditional texture.",
                "Garnish with roasted nuts and serve fresh.",
            ],
        }
    if any(w in d for w in ("tea", "chai", "coffee", "lassi", "juice", "shake", "soda", "milk", "buttermilk")):
        return {
            "prep_time": "10 mins",
            "ingredients": ["Main base (milk / fresh fruit / tea / coffee)", "Natural sweetener", "Spices or ice"],
            "steps": [
                f"Measure fresh base ingredients cleanly for {dish}.",
                "Brew, blend, or whisk smoothly to achieve the right strength and froth.",
                "Adjust sweetness and spice/cooling balance to taste.",
                "Strain or chill well and serve immediately.",
            ],
        }
    return {
        "prep_time": "30 mins",
        "ingredients": ["Fresh main ingredients", "Aromatic spices & herbs", "Onion / ginger / garlic", "Cooking oil or ghee"],
        "steps": [
            f"Clean, chop, and prep fresh ingredients required for {dish}.",
            "Heat oil or ghee and temper aromatic spices, herbs, and ginger-garlic.",
            "Cook the main ingredients slowly until tender and well infused with masala.",
            "Adjust salt, spice level, and seasoning carefully for balanced taste.",
            "Garnish freshly and pack hot for quick delivery.",
        ],
    }


def _try_gemini_recipe(dish: str, language: str) -> dict | None:
    """Use Gemini if GEMINI_API_KEY is configured to get tailored steps in the user's language."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return None

    try:
        from google import genai
        from google.genai import types

        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        client = genai.Client(api_key=api_key)
        prompt = (
            f"Give clear, authentic step-by-step home/restaurant preparation instructions for '{dish}'. "
            f"Write strictly in the language '{language}' (use simple natural words). "
            'Return ONLY JSON with keys: {"prep_time": string, "ingredients": [strings], "steps": [strings (5 to 6 concise steps)]}.'
        )
        resp = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        data = json.loads((resp.text or "").strip())
        if isinstance(data, dict) and data.get("steps"):
            return {
                "dish": dish,
                "language": language,
                "prep_time": str(data.get("prep_time") or "30 mins"),
                "ingredients": [str(i) for i in (data.get("ingredients") or [])][:10],
                "steps": [str(s) for s in (data.get("steps") or [])][:8],
                "source": "gemini",
            }
    except Exception:
        pass
    return None


def _try_openai_recipe(dish: str, language: str) -> dict | None:
    """Use OpenAI ChatGPT API when OPENAI_API_KEY is configured."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
        prompt = (
            f"Give clear, authentic step-by-step home/restaurant preparation instructions for '{dish}'. "
            f"Write strictly in the language '{language}' (simple natural words). "
            'Return ONLY JSON with keys: {"prep_time": string, "ingredients": [strings], "steps": [strings (5 to 6 concise steps)]}.'
        )
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "temperature": 0.3,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=20,
        )
        resp.raise_for_status()
        data = json.loads(resp.json()["choices"][0]["message"]["content"])
        if isinstance(data, dict) and data.get("steps"):
            return {
                "dish": dish,
                "language": language,
                "prep_time": str(data.get("prep_time") or "30 mins"),
                "ingredients": [str(i) for i in (data.get("ingredients") or [])][:10],
                "steps": [str(s) for s in (data.get("steps") or [])][:8],
                "source": "chatgpt",
            }
    except Exception:
        pass
    return None


def get_dish_preparation(dish: str, language: str = "english") -> dict:
    """Return step-by-step preparation info for a dish."""
    clean_dish = dish.strip()
    if not clean_dish:
        raise ValueError("Dish name is required.")

    # 1. Prefer OpenAI ChatGPT when OPENAI_API_KEY is configured
    chatgpt_data = _try_openai_recipe(clean_dish, language)
    if chatgpt_data:
        return chatgpt_data

    # 2. Otherwise use Gemini when GEMINI_API_KEY is configured (supports any world language!)
    gemini_data = _try_gemini_recipe(clean_dish, language)
    if gemini_data:
        return gemini_data

    # 2. Resolve Kannada/Hindi/Tamil/Telugu/Malayalam/Kanglish aliases so authentic recipe matches!
    key = clean_dish.lower()
    try:
        from search import load_learned_aliases
        aliases = load_learned_aliases()
        if key in aliases:
            key = aliases[key]
    except Exception:
        pass

    recipe = BUILTIN_RECIPES.get(key)
    if not recipe:
        for name, data in BUILTIN_RECIPES.items():
            if name in key or key in name:
                recipe = data
                break

    source = "builtin"
    if not recipe:
        recipe = _category_fallback_steps(clean_dish)
        source = "guide"

    return {
        "dish": clean_dish,
        "language": language,
        "prep_time": recipe["prep_time"],
        "ingredients": recipe["ingredients"],
        "steps": recipe["steps"],
        "source": source,
    }
