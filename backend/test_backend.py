"""
Step 6: Automated unit tests for the AI Food Ordering backend.
Uses Python's built-in unittest module (no extra packages needed).

Run from project root:
    py backend/test_backend.py
"""

import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pricing import calculate_price, compare_food_options  # noqa: E402
from search import (  # noqa: E402
    forget_alias,
    is_restaurant_open,
    learn_alias,
    load_learned_aliases,
    load_restaurants,
    search_food,
)


class TestStep1SearchAndData(unittest.TestCase):
    def test_loads_both_swiggy_and_zomato(self):
        restaurants = load_restaurants()
        apps = {r["app"] for r in restaurants}
        self.assertEqual(apps, {"Swiggy", "Zomato"})
        self.assertGreaterEqual(len(restaurants), 10)

    def test_required_fields_present_in_json(self):
        for r in load_restaurants():
            for field in (
                "restaurant_name",
                "app",
                "rating",
                "num_ratings",
                "delivery_time_mins",
                "delivery_fee",
                "tax_percent",
                "open_time",
                "close_time",
                "opening_hours",
                "menu",
            ):
                self.assertIn(field, r)
            for item in r["menu"]:
                for field in ("item_name", "price", "discount", "veg"):
                    self.assertIn(field, item)

    def test_open_closed_hours_logic(self):
        # Normal daytime restaurant (06:30 - 22:30)
        self.assertTrue(is_restaurant_open("06:30", "22:30", "09:00"))
        self.assertFalse(is_restaurant_open("06:30", "22:30", "23:55"))

        # Overnight restaurant (12:00 - 03:00)
        self.assertTrue(is_restaurant_open("12:00", "03:00", "23:55"))
        self.assertTrue(is_restaurant_open("12:00", "03:00", "01:30"))
        self.assertFalse(is_restaurant_open("12:00", "03:00", "09:00"))

        # 24-hour restaurant
        self.assertTrue(is_restaurant_open("00:00", "23:59", "04:15"))

    def test_search_skips_closed_restaurants(self):
        morning = search_food("masala dosa", check_time="09:00")
        midnight = search_food("masala dosa", check_time="23:55")
        self.assertTrue(morning["exact_match"])
        self.assertGreaterEqual(len(morning["results"]), 1)
        self.assertFalse(midnight["exact_match"])

    def test_search_typo_returns_close_alternatives(self):
        res = search_food("chckn biryni", check_time="23:55", auto_learn=False)
        self.assertFalse(res["exact_match"])
        self.assertGreaterEqual(len(res["results"]), 1)
        self.assertEqual(res["results"][0]["item_name"], "Chicken Biryani")

    def test_non_food_word_returns_empty(self):
        res = search_food("laptop", check_time="13:00", auto_learn=False)
        self.assertFalse(res["exact_match"])
        self.assertEqual(res["results"], [])


class TestSelfLearningAliases(unittest.TestCase):
    def tearDown(self):
        forget_alias("zz_test_koli_rice")
        forget_alias("chicken biryaani")

    def test_manual_learn_and_reuse(self):
        saved = learn_alias("zz_test_koli_rice", "Chicken Biryani")
        self.assertEqual(saved["target_dish"], "Chicken Biryani")
        res = search_food("zz_test_koli_rice", check_time="23:55")
        self.assertTrue(res["exact_match"])
        self.assertTrue(res["learned_match"])
        self.assertEqual(res["resolved_query"], "chicken biryani")
        self.assertGreaterEqual(len(res["results"]), 2)

    def test_rejects_fake_target_dish(self):
        with self.assertRaises(ValueError):
            learn_alias("zz_test_koli_rice", "Flying Car Dish")

    def test_auto_learn_high_confidence_typo(self):
        first = search_food("chicken biryaani", check_time="23:55", auto_learn=True)
        self.assertTrue(first["auto_learned"])
        self.assertIn("chicken biryaani", load_learned_aliases())
        second = search_food("chicken biryaani", check_time="23:55")
        self.assertTrue(second["exact_match"])
        self.assertTrue(second["learned_match"])

    def test_closed_real_dish_is_never_auto_overwritten(self):
        search_food("masala dosa", check_time="23:55", auto_learn=True)
        self.assertNotIn("masala dosa", load_learned_aliases())


class TestStep2PricingAndOptions(unittest.TestCase):
    def test_exact_price_formula(self):
        sample = {
            "restaurant_name": "Test Kitchen",
            "app": "Swiggy",
            "item_name": "Chicken Biryani",
            "price": 190,
            "delivery_fee": 35,
            "tax_percent": 5,
            "discount": 40,
            "rating": 4.5,
            "num_ratings": 1000,
            "delivery_time_mins": 25,
            "opening_hours": "Open 24 Hours",
        }
        # Total = (190 * 2) + 35 + 19.0 - 40 = 394.0
        priced = calculate_price(sample, quantity=2)
        self.assertEqual(priced["subtotal"], 380)
        self.assertEqual(priced["tax"], 19.0)
        self.assertEqual(priced["total"], 394.0)

    def test_eradu_chicken_biryani_under_400(self):
        res = compare_food_options("chicken biryani", quantity=2, budget=400, check_time="23:55")
        self.assertTrue(res["exact_match"])
        self.assertTrue(res["budget_met"])
        self.assertEqual(
            set(res["options"].keys()),
            {"cheapest", "best_rated", "fastest", "best_value"},
        )
        for option in res["options"].values():
            self.assertLessEqual(option["total"], 400)

    def test_over_budget_fallback(self):
        res = compare_food_options("chicken biryani", quantity=2, budget=250, check_time="23:55")
        self.assertFalse(res["budget_met"])
        self.assertEqual(len(res["options"]), 4)
        self.assertGreater(res["options"]["cheapest"]["total"], 250)


class TestStep3ParserValidationOptional(unittest.TestCase):
    def test_parser_cleanup_if_dependencies_installed(self):
        try:
            from ai_parser import _clean_parsed_output
        except ImportError:
            self.skipTest("google-genai / python-dotenv not installed yet.")

        cleaned = _clean_parsed_output(
            {
                "is_food_request": False,
                "intent": "search",
                "language": "kanglish",
                "dish": "chicken biryani",
                "quantity": 0,
                "budget": "-50",
                "reply_message": "Naanu bari food order questions-ge help madtini.",
            }
        )
        self.assertFalse(cleaned["is_food_request"])
        self.assertEqual(cleaned["intent"], "off_topic")
        self.assertIsNone(cleaned["dish"])
        self.assertEqual(cleaned["quantity"], 1)
        self.assertIsNone(cleaned["budget"])


class TestStepByStepRecipe(unittest.TestCase):
    def test_builtin_recipe_has_steps(self):
        from recipes import get_dish_preparation

        rec = get_dish_preparation("Ragi Mudde")
        self.assertEqual(rec["dish"], "Ragi Mudde")
        self.assertGreaterEqual(len(rec["steps"]), 4)
        self.assertGreaterEqual(len(rec["ingredients"]), 2)

    def test_fallback_recipe_works_for_any_dish(self):
        from recipes import get_dish_preparation

        rec = get_dish_preparation("Belgaum Kunda")
        self.assertGreaterEqual(len(rec["steps"]), 3)


class TestImageFoodSearch(unittest.TestCase):
    def test_dish_svg_generation(self):
        from image_search import build_dish_image_svg

        svg = build_dish_image_svg("Chicken Biryani", "Biryani")
        self.assertIn("<svg", svg)
        self.assertIn("Chicken Biryani", svg)

    def test_available_item_returns_real_price_and_desc(self):
        from image_search import check_item_availability

        res = check_item_availability("Jolada Rotti", check_time="23:55")
        self.assertTrue(res["available"])
        self.assertIsNotNone(res["best_option"])
        self.assertIn("description", res["best_option"])
        self.assertIn("/dish-image", res["best_option"]["image_url"])
        self.assertGreater(res["best_option"]["total"], 0)

    def test_unavailable_item_shows_exact_message_and_alternatives(self):
        from image_search import check_item_availability

        res = check_item_availability("Unicorn Burger", check_time="23:55")
        self.assertFalse(res["available"])
        self.assertEqual(res["message"], "Sorry, this food item is currently not available.")
        self.assertGreaterEqual(len(res["alternatives"]), 1)

    def test_multiple_images_filename_fallback_without_api_key(self):
        from image_search import analyze_food_images

        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        report = analyze_food_images(
            [
                ("chicken_biryani_and_pizza.png", "image/png", fake_png),
                ("unicorn_sushi_cake.png", "image/png", fake_png),
            ],
            check_time="23:55",
        )
        self.assertEqual(report["images_analyzed"], 2)
        self.assertGreaterEqual(report["total_detected"], 2)
        self.assertGreaterEqual(report["available_count"], 1)


class TestComprehensiveMenuCategories(unittest.TestCase):
    def test_all_requested_categories_covered(self):
        cats = set()
        has_veg = False
        has_nonveg = False
        for r in load_restaurants():
            for item in r["menu"]:
                cats.add(item["category"])
                if item["veg"]:
                    has_veg = True
                else:
                    has_nonveg = True

        required = {
            "Karnataka", "South Indian", "North Indian", "Chinese", "Italian",
            "Mexican", "Fast Food", "Street Food", "Biryani", "Pizza",
            "Burgers", "Sandwiches", "Rolls & Wraps", "Bakery",
            "Cakes & Desserts", "Ice Cream", "Juices", "Milkshakes",
            "Tea & Coffee", "Soft Drinks", "Mocktails",
        }
        missing = required - cats
        self.assertEqual(missing, set(), f"Missing categories: {missing}")
        self.assertTrue(has_veg)
        self.assertTrue(has_nonveg)


class TestProFeatures(unittest.TestCase):
    def test_analytics_returns_real_metrics(self):
        from main import analytics_endpoint

        data = analytics_endpoint(check_time="13:00")
        self.assertGreaterEqual(data["total_restaurants"], 14)
        self.assertGreaterEqual(data["total_menu_entries"], 300)
        self.assertIn("Swiggy", data["platforms"])
        self.assertIn("Zomato", data["platforms"])
        self.assertGreaterEqual(len(data["top_deals"]), 1)

    def test_about_contains_official_references(self):
        from main import about_endpoint

        info = about_endpoint()
        urls = {r["url"] for r in info["references"]}
        self.assertIn("https://www.swiggy.com/", urls)
        self.assertIn("https://www.zomato.com/", urls)

    def test_veg_only_filter_excludes_nonveg(self):
        res = compare_food_options("biryani", quantity=1, veg_only=True, check_time="23:55")
        self.assertTrue(len(res["all_options"]) > 0)
        for item in res["all_options"]:
            self.assertTrue(item["veg"])

    def test_surprise_me_returns_open_item(self):
        from smart_features import get_surprise_pick

        res = get_surprise_pick(mood="karnataka", veg_only=True, check_time="23:55")
        self.assertTrue(res["item"]["veg"])
        self.assertGreater(res["item"]["total"], 0)

    def test_smart_combo_stays_within_budget(self):
        from smart_features import build_smart_combo

        combo = build_smart_combo(budget=400, veg_only=True, check_time="23:55")
        self.assertEqual(len(combo["items"]), 3)
        self.assertTrue(combo["within_budget"])
        self.assertLessEqual(combo["total"], 400)
        for it in combo["items"]:
            self.assertTrue(it["veg"])

    def test_nutrition_estimate_returns_macros(self):
        from smart_features import estimate_nutrition

        n = estimate_nutrition("Ragi Mudde", "Karnataka")
        self.assertGreater(n["calories_kcal"], 0)
        self.assertIn("Approximate", n["note"])


class TestLocalTrainedAI(unittest.TestCase):
    def test_model_cv_accuracy_is_high(self):
        from local_ai import get_ai_status

        status = get_ai_status()
        self.assertGreaterEqual(status["training_examples"], 150)
        self.assertGreaterEqual(status["cv_accuracy_pct"], 85.0)

    def test_multilingual_intents_and_entities(self):
        from local_ai import parse_with_local_ai

        s1 = parse_with_local_ai("eradu chicken biryani, 400 olage")
        self.assertEqual(s1["intent"], "search")
        self.assertEqual(s1["quantity"], 2)
        self.assertEqual(s1["budget"], 400.0)
        self.assertEqual(s1["language"], "kanglish")

        r1 = parse_with_local_ai("ರಾಗಿ ಮುದ್ದೆ ಹೇಗೆ ಮಾಡುವುದು")
        self.assertEqual(r1["intent"], "recipe")
        self.assertEqual(r1["language"], "kannada")

        c1 = parse_with_local_ai("suggest a veg combo under 350")
        self.assertEqual(c1["intent"], "combo")
        self.assertEqual(c1["budget"], 350.0)

        p1 = parse_with_local_ai("surprise me with spicy food")
        self.assertEqual(p1["intent"], "surprise")

        n1 = parse_with_local_ai("calories in ragi mudde")
        self.assertEqual(n1["intent"], "nutrition")

        g1 = parse_with_local_ai("bore agtide time pass madona")
        self.assertEqual(g1["intent"], "casual_chat")

        o1 = parse_with_local_ai("write python code to sort array")
        self.assertEqual(o1["intent"], "off_topic")
        self.assertFalse(o1["is_food_request"])


class TestMealTwinEngine(unittest.TestCase):
    def test_timing_advisor_rain_increases_pressure(self):
        from mealtwin import get_timing_advisor

        clear = get_timing_advisor(check_time="15:30", weather="clear")
        rain = get_timing_advisor(check_time="15:30", weather="heavy_rain")
        self.assertGreater(rain["pressure_index"], clear["pressure_index"])
        self.assertGreater(rain["extra_eta_mins"], clear["extra_eta_mins"])

    def test_taste_dna_computes_five_axes(self):
        from mealtwin import compute_taste_dna

        dna = compute_taste_dna([
            {"item_name": "Jolada Rotti", "category": "Karnataka", "veg": True, "price": 120, "discount": 15, "delivery_time_mins": 20},
            {"item_name": "Chicken Biryani", "category": "Biryani", "veg": False, "price": 150, "discount": 30, "delivery_time_mins": 18},
        ])
        self.assertFalse(dna["empty"])
        self.assertEqual(len(dna["axes"]), 5)
        self.assertIn("persona", dna)

    def test_meal_impact_returns_burn_and_eco_grade(self):
        from mealtwin import get_meal_impact

        imp = get_meal_impact("Chicken Biryani", quantity=2, veg=False, category="Biryani")
        self.assertGreater(imp["burn"]["walk_mins"], imp["burn"]["jog_mins"])
        self.assertEqual(imp["eco"]["grade"], "B")
        self.assertIsNotNone(imp["eco"]["greener_swap"])


class TestMultilingualVoiceOrdering(unittest.TestCase):
    def test_detects_all_major_languages(self):
        from voice_engine import detect_voice_language

        samples = {
            "english": "I want to order one chicken biryani",
            "kannada": "ನನಗೆ ಒಂದು ಚಿಕನ್ ಬಿರಿಯಾನಿ ಬೇಕು",
            "hindi": "मुझे एक चिकन बिरयानी चाहिए",
            "tamil": "எனக்கு ஒரு சிக்கன் பிரியாணி வேண்டும்",
            "telugu": "నాకు ఒక చికెన్ బిర్యానీ కావాలి",
            "malayalam": "എനിക്ക് ഒരു ചിക്കൻ ബിരിയാണി വേണം",
            "marathi": "मला एक मसाला डोसा पाहिजे",
            "bengali": "আমার একটা চিকেন বিরিয়ানি চাই",
            "gujarati": "મારે એક મસાલા ઢોસા જોઈએ છે",
            "punjabi": "ਮੈਨੂੰ ਇੱਕ ਚਿਕਨ ਬਿਰਯਾਨੀ ਚਾਹੀਦੀ ਹੈ",
            "urdu": "مجھے ایک چکن بریانی چاہیے",
            "kanglish": "nange eradu chicken biryani beku",
        }
        for expected, text in samples.items():
            self.assertEqual(detect_voice_language(text), expected, f"Failed for {text}")

    def test_prompt_voice_examples_find_real_menu_items(self):
        from voice_engine import process_voice_command

        examples = [
            "I want to order one chicken biryani.",
            "ನನಗೆ ಒಂದು ಚಿಕನ್ ಬಿರಿಯಾನಿ ಬೇಕು.",
            "मुझे एक चिकन बिरयानी चाहिए।",
            "எனக்கு ஒரு சிக்கன் பிரியாணி வேண்டும்.",
            "నాకు ఒక చికెన్ బిర్యానీ కావాలి.",
        ]
        for msg in examples:
            res = process_voice_command(msg, check_time="13:00")
            self.assertEqual(res["action"], "search_food", msg)
            self.assertIsNotNone(res["best_match"], msg)
            self.assertIn("chicken biryani", res["best_match"]["item_name"].lower())
            self.assertTrue(res["ask_add_confirm"])

    def test_kannada_masala_dosa_voice_response_format(self):
        from voice_engine import process_voice_command

        res = process_voice_command("ನನಗೆ ಒಂದು ಮಸಾಲೆ ದೋಸೆ ಬೇಕು.", check_time="09:00")
        self.assertEqual(res["detected_language"], "kannada")
        self.assertEqual(res["speech_lang"], "kn-IN")
        self.assertIn("ಲಭ್ಯವಿದೆ", res["reply_text"])
        self.assertIn("Cart ಗೆ ಸೇರಿಸಬೇಕಾ?", res["reply_text"])
        self.assertGreater(res["best_match"]["price"], 0)

    def test_voice_cart_management_commands(self):
        from voice_engine import process_voice_command

        offer = process_voice_command("I want one chicken biryani", check_time="13:00")["best_match"]
        # Confirm yes adds item
        r_yes = process_voice_command("yes", last_item=offer, awaiting_add_confirm=True)
        self.assertEqual(r_yes["action"], "add_to_cart")

        cart = [{**offer, "quantity": 1}]
        self.assertEqual(process_voice_command("increase quantity", cart_items=cart)["action"], "increase_qty")
        self.assertEqual(process_voice_command("decrease quantity", cart_items=cart)["action"], "decrease_qty")
        self.assertEqual(process_voice_command("show my cart", cart_items=cart)["action"], "show_cart")
        r_tot = process_voice_command("tell me the total price", cart_items=cart)
        self.assertEqual(r_tot["action"], "total_price")
        self.assertGreater(r_tot["cart_summary"]["total"], 0)
        self.assertEqual(process_voice_command("proceed to checkout", cart_items=cart)["action"], "checkout")
        self.assertEqual(process_voice_command("remove this item", cart_items=cart)["action"], "remove_from_cart")
        self.assertEqual(process_voice_command("clear my cart", cart_items=cart)["action"], "clear_cart")


class TestFoodDigitalTwin(unittest.TestCase):
    def test_build_food_digital_twin_respects_veg_and_returns_top_matches(self):
        from digital_twin import build_food_digital_twin

        twin = build_food_digital_twin(
            veg_preference="veg",
            spice_level="spicy",
            budget_max=220,
            daily_calorie_goal=1800,
            favorite_cuisines=["Karnataka"],
            history_items=[{"item_name": "Jolada Rotti", "category": "Karnataka", "veg": True, "discount": 15}],
            check_time="13:00",
        )
        self.assertIn("persona", twin)
        self.assertGreater(len(twin["top_matches"]), 0)
        self.assertTrue(all(it["veg"] for it in twin["top_matches"]))
        self.assertIn("health_balance_score", twin["metrics"])

    def test_simulate_meal_twin_returns_current_and_better_swap(self):
        from digital_twin import simulate_meal_twin

        sim = simulate_meal_twin(
            dish="Chicken Biryani",
            quantity=1,
            veg_preference="any",
            spice_level="medium",
            budget_max=250,
            daily_calorie_goal=2000,
            check_time="13:00",
        )
        self.assertTrue(sim["found"])
        self.assertEqual(sim["current"]["item_name"], "Chicken Biryani")
        self.assertIn("nutrition", sim["current"])
        self.assertIn("burn", sim["current"])
        self.assertIn("eco", sim["current"])
        self.assertIsNotNone(sim["better_swap"])


class TestTrackingPartnerRestaurantAndRatings(unittest.TestCase):
    def test_delivery_partner_assignment_is_deterministic_demo(self):
        from order_tracking import assign_delivery_partner

        p1 = assign_delivery_partner("DUMMY-ABC123")
        p2 = assign_delivery_partner("DUMMY-ABC123")
        self.assertEqual(p1["name"], p2["name"])
        self.assertTrue(p1["is_demo_partner"])
        self.assertIn("vehicle", p1)
        self.assertIn("phone", p1)

    def test_tracking_stages_progress_correctly(self):
        from order_tracking import build_tracking_status

        s0 = build_tracking_status("DUMMY-1", "Meghana Foods", "Swiggy", "BTM Layout", elapsed_secs=2)
        s1 = build_tracking_status("DUMMY-1", "Meghana Foods", "Swiggy", "BTM Layout", elapsed_secs=18)
        s2 = build_tracking_status("DUMMY-1", "Meghana Foods", "Swiggy", "BTM Layout", elapsed_secs=35)
        s3 = build_tracking_status("DUMMY-1", "Meghana Foods", "Swiggy", "BTM Layout", elapsed_secs=60)
        self.assertEqual([s0["stage_index"], s1["stage_index"], s2["stage_index"], s3["stage_index"]], [0, 1, 2, 3])
        self.assertTrue(s3["is_delivered"])
        self.assertIsNotNone(s0["restaurant"])

    def test_restaurant_info_and_rating_roundtrip(self):
        import order_tracking as ot

        orig_file = ot.RATINGS_FILE
        tmp_file = orig_file.parent / "_test_ratings_tmp.json"
        ot.RATINGS_FILE = tmp_file
        try:
            saved = ot.submit_rating("DUMMY-T1", "Meghana Foods", "Swiggy", 5, 4, "Karthik R.", "Hot tasty biryani!", "Tester")
            self.assertTrue(saved["saved"])
            info = ot.get_restaurant_info("Meghana Foods", "Swiggy")
            self.assertIsNotNone(info)
            self.assertEqual(info["user_ratings"]["count"], 1)
            self.assertEqual(info["user_ratings"]["avg_food_rating"], 5.0)
            self.assertEqual(info["user_ratings"]["avg_delivery_rating"], 4.0)
        finally:
            ot.RATINGS_FILE = orig_file
            if tmp_file.exists():
                tmp_file.unlink()


class TestAuthAndSquadCart(unittest.TestCase):
    def test_auth_register_login_and_token(self):
        import squad_rooms as sr

        orig_u = sr.USERS_FILE
        tmp_u = orig_u.parent / "_test_users_tmp.json"
        sr.USERS_FILE = tmp_u
        try:
            reg = sr.register_account("Nithin", "nithin@test.local", "secret123", "9876543210")
            self.assertIn("token", reg)
            login = sr.login_account("nithin@test.local", "secret123")
            self.assertEqual(login["user"]["name"], "Nithin")
            verified = sr.verify_token(login["token"])
            self.assertIsNotNone(verified)
            self.assertEqual(verified["email"], "nithin@test.local")
            with self.assertRaises(ValueError):
                sr.login_account("nithin@test.local", "wrongpw")
        finally:
            sr.USERS_FILE = orig_u
            if tmp_u.exists():
                tmp_u.unlink()

    def test_multi_friend_squad_order_full_flow(self):
        import squad_rooms as sr

        orig_r = sr.ROOMS_FILE
        tmp_r = orig_r.parent / "_test_rooms_tmp.json"
        sr.ROOMS_FILE = tmp_r
        try:
            # 1. Host (Nithin) creates room
            room = sr.create_squad_room("Nithin", "U1", "Hostel Dinner", "BTM Layout")
            code = room["code"]
            # 2. Two friends join via invite code
            sr.join_squad_room(code, "Priya", "U2")
            sr.join_squad_room(code, "Arjun", "U3")
            # 3. Each friend picks their own real dish
            sr.add_squad_item(code, "U1", "Nithin", "Meghana Foods", "Swiggy", "Chicken Biryani", 1, note="extra spicy", check_time="13:00")
            sr.add_squad_item(code, "U2", "Priya", "Karnataka Mane Oota", "Swiggy", "Ragi Mudde", 1, check_time="13:00")
            r_add = sr.add_squad_item(code, "U3", "Arjun", "Meghana Foods", "Swiggy", "Gobi Manchurian", 1, check_time="13:00")
            # Test live qty +1 on Nithin's item
            nithin_entry = next(i["entry_id"] for i in r_add["items"] if i["added_by_id"] == "U1")
            r_qty = sr.update_squad_item_qty(code, nithin_entry, "U1", 1)
            self.assertEqual(next(i["quantity"] for i in r_qty["items"] if i["entry_id"] == nithin_entry), 2)
            # Test live chat & poll voting
            r_chat = sr.add_squad_chat_message(code, "U2", "Priya", "Add extra chutney please!")
            self.assertTrue(any("chutney" in m["text"] for m in r_chat["messages"]))
            sr.create_squad_poll(code, "Nithin", "Best hotel?", ["Meghana Foods", "Karnataka Mane Oota"])
            r_vote = sr.vote_squad_poll(code, "U2", 0)
            self.assertIn("U2", r_vote["poll"]["options"][0]["votes"])
            # Test live location edit by host
            r_loc = sr.update_squad_location(code, "U1", "Koramangala 4th Block")
            self.assertEqual(r_loc["location"], "Koramangala 4th Block")
            # 4. Friends mark Ready / OK
            sr.toggle_squad_ready(code, "U1", True)
            sr.toggle_squad_ready(code, "U2", True)
            r_ready = sr.toggle_squad_ready(code, "U3", True)
            self.assertTrue(r_ready["all_ready"])
            # 5. Host confirms "Yes" -> places shared ORD-XXXXXX order
            done = sr.place_squad_order(code, "U1", "BTM Layout", "Yes", check_time="13:00")
            # Wait — Udupi Upahar is closed at 13:00? Use 09:00 or open-all-day items:
            self.assertEqual(done["status"], "ordered")
            rec = done["order_receipt"]
            self.assertTrue(rec["order_id"].startswith("ORD-"))
            self.assertEqual(len(rec["per_friend_split"]), 3)
            self.assertIn("delivery_partner", rec)
        finally:
            sr.ROOMS_FILE = orig_r
            if tmp_r.exists():
                tmp_r.unlink()


if __name__ == "__main__":
    unittest.main(verbosity=2)
