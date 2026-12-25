# AI Food Ordering App (Final College Project)

An independent, multilingual, AI-powered food ordering & comparison web/mobile demo built with **Python FastAPI**, **Gemini / OpenAI Vision & Chat APIs**, and **Flutter** (plus a live installable PWA).

- **Live App (24×7):** https://ai-food-order.onrender.com
- **API Docs (Swagger UI):** https://ai-food-order.onrender.com/docs
- **GitHub Repo:** https://github.com/nithin43-bk/ai-food-order

> **Important Rules & Safety:** Uses dummy data only. References [Swiggy](https://www.swiggy.com/) and [Zomato](https://www.zomato.com/) public food categories only — no scraping, no copied assets/code, no real orders, and no real payments. API keys live strictly in backend environment variables (`.env` / Render Dashboard), never in the client app.

## Complete Feature List

- **345 Menu Entries across 33 Categories** (including all 22 core categories: South Indian, North Indian, Chinese, Italian, Mexican, Fast Food, Street Food, Biryani, Pizza, Burgers, Sandwiches, Rolls & Wraps, Vegetarian, Non-Vegetarian, Bakery, Cakes & Desserts, Ice Cream, Juices, Milkshakes, Tea & Coffee, Soft Drinks, Mocktails — plus **50+ authentic Karnataka specialties**).
- **Multi-Platform Comparison (Swiggy vs Zomato):** Exact formula `Total = (price × quantity) + delivery_fee + tax - discount`, showing **Cheapest, Best Rated, Fastest, and Best Value**, skipping closed restaurants, and showing nearby matches first.
- **Strict 6-Tier Search + Self-Learning Aliases (`learned_aliases.json`):** Zero random food mismatches, auto-learns high-confidence typos, protects real closed dishes, plus **Teach AI** box for brand-new names shared by all users.
- **Image-Based Food Search (`📷`):** Upload 1 to 5 food photos -> detects single or multiple dishes (via Gemini Vision or OpenAI ChatGPT Vision when keyed; honest filename + quick-picker fallback otherwise) -> checks real availability -> displays dish image, description, price, **`Add to Cart`**, **`Order Now`**, or **`"Sorry, this food item is currently not available."`** + real alternatives.
- **Shopping Cart (`🛒`) & Safe Dummy Orders:** Multi-item cart checkout with explicit **`"Yes"`** confirmation (`DUMMY-XXXXXX` receipt, recalculated strictly on backend).
- **Live GPS Address Detection:** Exact street/area/pincode lookup via **Photon → BigDataCloud → Nominatim** (auto-works over HTTPS on Render!).
- **Multilingual Support & Casual Chat:** English front page; responds in the user's exact language (English, Kannada, Kanglish, Hindi, Hinglish, Tamil, Telugu, Malayalam + all languages via AI API) including greetings, jokes, timepass chat, and edit-sent-message (`✎`).
- **Step-by-Step Preparation Guide & ChatGPT Link:** Built-in authentic recipes + `POST /recipe` + 1-tap **`Ask ChatGPT ↗`**.
- **Theme Color Picker (`🎨`):** 6 presets (Saffron, Emerald, Ocean, Violet, Rose, Light) + custom color picker saved in `localStorage`.
- **7 Built-in Mini-Games While Waiting:** Catch Food, Memory Match, Tic-Tac-Toe, Karnataka Food Quiz, Whack-a-Dish, Word Scramble, and Lucky Spin Wheel (demo).
- **Voice Search (`🎤`):** Speak your food order in English (`en-IN`), Kannada (`kn-IN`), Hindi (`hi-IN`), Tamil, Telugu, or Malayalam (Chrome/Edge).
- **Visual Price-Duel Bar + Savings Callout:** Side-by-side Swiggy vs Zomato price bar highlighting exact savings (`Save up to Rs.XX`).
- **4-Stage Live Delivery Tracker & Downloadable Receipt:** Animated progress tracker (`Confirmed → Preparing → On Way → Delivered`) + 1-tap `⬇ Receipt` (`.txt`).
- **Live Analytics Dashboard (`📊`), Saved Favorites (`♥`), & `🥗 Veg Only` Filter:** Real metrics from `GET /analytics`, top live discount deals, saved favorite dishes, and official `GET /about` reference card.
- **MealTwin Lab (World-First Unique Innovation):**
  - **Order Timing & Weather Surge Advisor (`GET /timing-advisor`):** Peak-hour + simulated weather (Clear / Rain / Heavy Rain) demand score, wait-or-order verdict, and fastest open kitchens.
  - **5-Axis Taste DNA Radar (`POST /taste-dna`):** Generates an SVG palate fingerprint (`Spice`, `Sweet`, `Savory`, `Fresh`, `Karnataka`) from your orders & favorites plus an untried menu match.
  - **Earn-Your-Meal Burn & Eco CO₂e Footprint (`GET /impact`):** Approximate walk/jog/cycle burn time, CO₂e eco grade, and greener open-menu swap suggestion (labeled as educational estimates).
- **Installable PWA + Flutter Source (`frontend/`):** Works 24×7 on phones with laptop OFF via Render, plus ready Flutter code for future APK builds.

## Enable Real AI Vision & Unlimited AI Chat (1-Minute Setup)

1. Get a free API key from **Google AI Studio**: https://aistudio.google.com/apikey
2. Open **Render Dashboard** (`ai-food-order` → **Environment**).
3. Add / update **`GEMINI_API_KEY`** with your key and click **Save Changes**. *(Never paste your key into GitHub or chat!)*
   - *(Optional alternative: set `OPENAI_API_KEY` to use OpenAI ChatGPT instead.)*

## Local Setup & Tests

```powershell
py -m pip install -r backend/requirements.txt
Copy-Item backend\.env.example backend\.env   # optional for local AI
py backend/test_backend.py                    # 32/32 automated tests
py -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

## Key Backend Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Server health check |
| `GET` | `/menu` | Full categorized menu browser (`category`, `veg`, `q`, `check_time`) |
| `GET` | `/dish-image` | Crisp SVG dish artwork thumbnail |
| `POST` | `/search-direct` | Direct Swiggy & Zomato comparison |
| `POST` | `/chat` | Multilingual AI chat, search, recipe & casual conversation |
| `POST` | `/analyze-food-image` | Single/multi-image food detection & availability check |
| `POST` | `/recipe` | Step-by-step preparation guide |
| `POST` | `/order` | Single-item dummy order (requires `"Yes"`) |
| `POST` | `/cart/order` | Multi-item cart dummy order (requires `"Yes"`) |
| `GET` | `/orders` | Session dummy order history |
| `GET` | `/learned` / `POST /learn` | Shared self-learning dish aliases |
| `GET` | `/detect-location` / `/reverse-geocode` | Live location & readable address lookup |
| `GET` | `/timing-advisor` | Peak-hour & weather surge advisor + fastest open kitchens |
| `POST` | `/taste-dna` | 5-axis Taste DNA radar fingerprint & untried dish match |
| `GET` | `/impact` | Approximate burn time, eco CO₂e grade & greener swap |

## Build Flutter Android APK (Optional, Later)

Once Flutter SDK and Android Studio are installed locally, see `frontend/lib/` and run:

```powershell
cd frontend
flutter pub get
flutter build apk --release
```
Output: `frontend/build/app/outputs/flutter-apk/app-release.apk`
(Set the app's backend URL in **⚙️ Settings** to `https://ai-food-order.onrender.com`.)
