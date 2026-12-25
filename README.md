# AI Food Ordering App (College Project)

A multilingual AI food ordering demo built with **Flutter**, **Python FastAPI**, and **Gemini API**.
Compares **dummy** Swiggy and Zomato JSON menus across **Kannada, English, Hindi, and Kanglish**.

> **Safety & Demo Rules:** Dummy data only. No scraping, no real orders, no real payments.
> `GEMINI_API_KEY` stays strictly in `backend/.env` and is **never** placed in the Flutter app.

## Project Structure

```text
ai.order/
├── backend/
│   ├── data/
│   │   ├── swiggy_dummy.json
│   │   └── zomato_dummy.json
│   ├── .env.example
│   ├── requirements.txt
│   ├── search.py          # Step 1: JSON loading, open/closed filter, close matches
│   ├── pricing.py         # Step 2: Total formula + 4 options ranking
│   ├── ai_parser.py       # Step 3: Gemini multilingual parser + food-only guard
│   ├── main.py            # Step 4: FastAPI server (/health, /chat, /order, /orders)
│   └── test_backend.py    # Step 6: Automated unit tests
└── frontend/
    ├── pubspec.yaml
    └── lib/
        ├── models.dart
        ├── api_service.dart
        └── main.dart      # Step 5: Chat UI, 4 cards, location, Yes confirm
```

## 1. Run Backend (FastAPI)

```powershell
py -m pip install -r backend/requirements.txt
Copy-Item backend\.env.example backend\.env
# Open backend/.env and paste your real GEMINI_API_KEY
py -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive API docs: `http://127.0.0.1:8000/docs`

## 2. Run Tests

```powershell
py backend/test_backend.py
```

### Manual End-to-End Checklist
- [ ] `eradu chicken biryani, 400 olage` -> Kanglish reply + 4 options all ≤ Rs.400
- [ ] `ಎರಡು ಮಸಾಲೆ ದೋಸೆ 200 ಒಳಗೆ` (time `09:00`) -> Kannada reply + open tiffin spots
- [ ] `do paneer butter masala 500 ke andar` -> Hindi reply + Paneer Butter Masala options
- [ ] `masala dosa` at `23:55` -> Closed restaurants skipped, close alternatives shown
- [ ] `chicken biryani`, qty `2`, budget `250` -> Over-budget notice + closest options
- [ ] `weather today?` -> Polite off-topic refusal, no food cards
- [ ] Tap **Select & Order** with empty location -> Blocked
- [ ] `POST /order` with `confirmation: "no"` -> Rejected with HTTP 400
- [ ] Enter location + tap **Yes, Order** -> `DUMMY-XXXXXX` receipt (`NO REAL PAYMENT`)

## 3. Build Android APK (Flutter)

First initialize the Android/Web platform folders safely inside `frontend/` (only once):

```powershell
cd frontend
Copy-Item lib lib_backup -Recurse
Copy-Item pubspec.yaml pubspec_backup.yaml
flutter create --platforms=android,web .
Remove-Item lib -Recurse -Force
Rename-Item lib_backup lib
Move-Item pubspec_backup.yaml pubspec.yaml -Force
flutter pub get
```

### Important for Release APK Calling Local FastAPI (`http://`)
Open `frontend/android/app/src/main/AndroidManifest.xml` and make sure:
1. Above `<application ...>`, add:
   ```xml
   <uses-permission android:name="android.permission.INTERNET" />
   ```
2. Inside `<application ...>`, add (only for local HTTP college demo):
   ```xml
   android:usesCleartextTraffic="true"
   ```

### Analyze, Test & Build APK

```powershell
cd frontend
flutter analyze
flutter build apk --release
```

Your installable APK will be created at:
```text
frontend/build/app/outputs/flutter-apk/app-release.apk
```

When installing on a real phone:
1. Connect phone and laptop to the same Wi-Fi (or phone hotspot).
2. Find your laptop IP with `ipconfig` (IPv4 Address, e.g., `192.168.1.5`).
3. Start FastAPI with `--host 0.0.0.0 --port 8000`.
4. Open the app, tap ⚙️ **Settings**, and set URL to `http://192.168.1.5:8000`.
