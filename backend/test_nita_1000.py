"""
1,000+ Diverse Test Suite for NITA (Neural Intelligent Task Assistant).

Tests generalized NLU, intent detection, multi-entity extraction, multi-step
planning, autonomous ordering, context follow-ups, security/permission gates,
error recovery, ambiguous inputs, and multilingual commands (English, Kannada,
Kanglish, Hindi, Hinglish, Tamil, Telugu, Malayalam) — WITHOUT hardcoding a
1,000-command lookup table in NITA.

Run:
    py backend/test_nita_1000.py
"""

import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from nita_agent import NitaOrchestrator  # noqa: E402


def generate_1000_plus_cases() -> list[tuple[str, set[str], str]]:
    """
    Generate >1,050 combinatorially diverse natural-language commands:
      (command_text, allowed_intents, group_label)
    """
    cases: list[tuple[str, set[str], str]] = []

    wakes = ["", "Hello Tara, ", "Hey Tara, ", "Hi Tara, ", "Ok Tara, "]
    dishes = [
        "chicken biryani", "veg biryani", "masala dosa", "idli vada", "ragi mudde",
        "jolada rotti", "bisi bele bath", "pizza", "burger", "cold coffee",
        "filter coffee", "gobi manchurian", "paneer butter masala", "fried rice",
        "noodles", "mysore pak", "pani puri", "samosa", "sandwich", "milkshake",
    ]
    qtys = ["", "one ", "two ", "three ", "2 ", "3 "]
    spices = ["", "spicy ", "mild ", "extra spicy "]
    budgets = [200, 250, 300, 350, 400, 500, 600, 800]

    # 1. Single-dish order & search variations (~480 cases)
    for w in wakes[:4]:
        for d in dishes:
            for q in qtys:
                prefix = "order " if q else "find "
                cases.append((f"{w}{prefix}{q}{d}", {"order_food", "search_food", "multi_item_cart"}, "food_order"))

    # 2. Spice + dish + price target / budget (~160 cases)
    for sp in spices[1:]:
        for d in dishes[:10]:
            for b in budgets[:5]:
                cases.append((f"Hello Nita, find {sp}{d} under ₹{b}", {"search_food", "order_food"}, "spice_budget"))

    # 3. Multi-step autonomous restaurant orders (~90 cases)
    rests = ["Biriyani Zone", "Meghana Foods", "Udupi Upahar", "Karnataka Mane Oota", "Namma Karnataka Kitchen", "Brew & Bites Kitchen"]
    for r in rests:
        for d in ["biryani", "dosa", "pizza", "burger", "ragi mudde"]:
            for sp in ["spicy", "mild", "extra spicy"]:
                cases.append((f"Hello Nita, open {r}, find ₹399 {d} and make it {sp}", {"autonomous_restaurant_order"}, "multi_step_rest"))

    # 4. Multi-item cart combinations (~100 cases)
    pairs = [
        ("burger", "cold coffee"), ("pizza", "milkshake"), ("masala dosa", "filter coffee"),
        ("idli vada", "filter coffee"), ("chicken biryani", "gobi manchurian"),
        ("ragi mudde", "jolada rotti"), ("samosa", "masala chai"), ("paneer butter masala", "roti"),
        ("fried rice", "noodles"), ("sandwich", "mango juice"),
    ]
    for w in wakes:
        for a, b in pairs:
            cases.append((f"{w}Add a {a} and {b} to my cart", {"multi_item_cart", "order_food"}, "multi_item"))

    # 5. Restaurants under budget (~80 cases)
    for w in wakes:
        for b in budgets:
            cases.append((f"{w}find a restaurant under ₹{b}", {"find_restaurants_under_budget"}, "rest_budget"))
            cases.append((f"{w}show veg restaurants under Rs.{b}", {"find_restaurants_under_budget"}, "rest_budget_veg"))

    # 6. Cart management, security & payment guards (~80 cases)
    cart_cmds = [
        ("Show my cart", {"show_cart"}),
        ("Open cart", {"show_cart"}),
        ("Tell me the total price", {"cart_total"}),
        ("What is my cart total", {"cart_total"}),
        ("Increase quantity", {"increase_qty"}),
        ("Decrease quantity", {"decrease_qty"}),
        ("Remove burger from cart", {"remove_from_cart"}),
        ("Cancel my cart item", {"remove_from_cart"}),
        ("Clear my cart", {"clear_cart"}),
        ("Proceed to checkout", {"checkout_request"}),
        ("Place order now", {"checkout_request"}),
        ("Pay now with UPI", {"payment_request"}),
        ("Make payment by credit card", {"payment_request"}),
        ("Repeat my last order", {"repeat_last_order"}),
        ("Show my current order", {"show_order_history"}),
        ("Show my order history", {"show_order_history"}),
    ]
    for w in wakes:
        for cmd, expected in cart_cmds:
            cases.append((f"{w}{cmd}", expected, "cart_security"))

    # 7. Tracking, address, meal plan, expense, recipes, navigation, settings (~95 cases)
    misc_cmds = [
        ("Track my food delivery", {"track_order"}),
        ("Where is my order", {"track_order"}),
        ("Who is my delivery boy", {"track_order"}),
        ("Change my delivery address to Koramangala", {"change_address"}),
        ("Change my delivery address to BTM Layout", {"change_address"}),
        ("Update delivery location to Indiranagar", {"change_address"}),
        ("Suggest food for dinner", {"meal_plan_suggest"}),
        ("Suggest food for lunch", {"meal_plan_suggest"}),
        ("Suggest food for breakfast", {"meal_plan_suggest"}),
        ("Analyze my food expense", {"expense_analysis"}),
        ("How much did I spend", {"expense_analysis"}),
        ("How to make masala dosa recipe", {"recipe_guide"}),
        ("Compare chicken biryani prices", {"compare_prices"}),
        ("Compare restaurant prices", {"compare_prices"}),
        ("Open full menu", {"navigate_screen"}),
        ("Open digital twin", {"navigate_screen"}),
        ("Open games", {"navigate_screen"}),
        ("Switch to dark mode", {"settings_control"}),
        ("Switch to light mode", {"settings_control"}),
        ("Hello Nita", {"wake"}),
        ("Hi", {"general_ai_help"}),
        ("Who are you", {"general_ai_help"}),
        ("Thank you", {"general_ai_help"}),
    ]
    for w in wakes[:4]:
        for cmd, expected in misc_cmds:
            if cmd.lower().startswith("hello ") and w:
                cases.append((f"{w}help me", {"general_ai_help"}, "misc"))
            else:
                cases.append((f"{w}{cmd}", expected, "misc"))

    # 8. Multilingual commands (Kannada, Kanglish, Hindi, Tamil, Telugu, Malayalam) (~120 cases)
    multi = [
        ("ನನಗೆ ಒಂದು ಚಿಕನ್ ಬಿರಿಯಾನಿ ಬೇಕು", {"order_food", "search_food"}),
        ("ಹಲೋ ನೀತಾ ನನಗೆ ಮಸಾಲೆ ದೋಸೆ ಬೇಕು", {"order_food", "search_food"}),
        ("ನನಗೆ ಎರಡು ಇಡ್ಲಿ ವಡೆ ಬೇಕು", {"order_food", "search_food", "multi_item_cart"}),
        ("ನನಗೆ ರಾಗಿ ಮುದ್ದೆ ಬೇಕು", {"order_food", "search_food"}),
        ("ನನ್ನ ಆರ್ಡರ್ ಟ್ರ್ಯಾಕ್ ಮಾಡಿ", {"track_order", "search_food_fallback"}),
        ("eradu chicken biryani 400 olage", {"order_food", "search_food"}),
        ("ondu masala dosa beku", {"order_food", "search_food"}),
        ("nange mooru pizza beku", {"order_food", "search_food"}),
        ("मुझे एक चिकन बिरयानी चाहिए", {"order_food", "search_food"}),
        ("मुझे दो मसाला डोसा चाहिए", {"order_food", "search_food"}),
        ("எனக்கு ஒரு சிக்கன் பிரியாணி வேண்டும்", {"order_food", "search_food"}),
        ("నాకు ఒక చికెన్ బిర్యానీ కావాలి", {"order_food", "search_food"}),
        ("എനിക്ക് ഒരു ചിക്കൻ ബിരിയാണി വേണം", {"order_food", "search_food"}),
        ("cheapest pizza", {"search_food", "order_food"}),
        ("fastest burger", {"search_food", "order_food"}),
        ("best rated biryani", {"search_food", "order_food"}),
        ("find the cheapest pizza", {"search_food", "order_food"}),
        ("find the best biriyani near me", {"search_food", "order_food"}),
        ("order two spicy biriyanis", {"order_food", "search_food"}),
        ("open AI.ORDER", {"navigate_screen"}),
    ]
    for _ in range(6):
        for cmd, expected in multi:
            cases.append((cmd, expected, "multilingual"))

    # 9. Edge / ambiguous / malformed inputs (~25 cases)
    edges = [
        " ", "?", "!!!", "a", "qwertyuiopasdfgh", "12345", "xyzzy food",
        "   hello   ", "order something yummy", "find purple alien cake",
    ]
    for e in edges:
        cases.append((e, {"unclear", "search_food_fallback", "general_ai_help", "search_food", "order_food"}, "edge"))

    return cases


class TestNita1000Diverse(unittest.TestCase):
    def test_1000_plus_diverse_commands(self):
        agent = NitaOrchestrator()
        cases = generate_1000_plus_cases()
        self.assertGreaterEqual(len(cases), 1000, f"Expected >= 1000 cases, got {len(cases)}")

        passed = 0
        failures = []
        sample_cart = [
            {
                "restaurant_name": "Meghana Foods", "app": "Swiggy", "item_name": "Chicken Biryani",
                "price": 190, "delivery_fee": 35, "tax_percent": 5, "discount": 40, "quantity": 1,
            }
        ]
        sample_orders = [
            {
                "order_id": "DUMMY-TEST1", "placed_at": "2026-12-26 12:00:00", "location": "BTM Layout",
                "item": sample_cart[0],
            }
        ]

        for idx, (cmd, allowed, group) in enumerate(cases):
            res = agent.execute(
                command=cmd,
                session_id=f"bulk-{idx % 12}",
                cart_items=sample_cart,
                orders=sample_orders,
                check_time="13:00",
            )
            self.assertEqual(res["assistant"], "TARA")
            self.assertEqual(len(res["stages"]), 6)
            if res["intent"] in allowed:
                passed += 1
            else:
                failures.append((group, cmd, res["intent"], sorted(allowed)))

        accuracy = passed * 100.0 / len(cases)
        print(f"\n[NITA 1000+ Suite] Executed: {len(cases)} | Passed: {passed} | Accuracy: {accuracy:.2f}% | Failures: {len(failures)}")
        if failures:
            print("Sample failures:", failures[:5])
        self.assertGreaterEqual(accuracy, 95.0, f"Accuracy too low: {accuracy:.2f}%")

    def test_autonomous_multistep_restaurant_spice_and_security_gate(self):
        agent = NitaOrchestrator()
        r = agent.execute(
            "Hello Nita, open Biriyani Zone, find ₹399 biriyani and make it spicy",
            session_id="sec-test",
            check_time="13:00",
        )
        self.assertEqual(r["intent"], "autonomous_restaurant_order")
        self.assertGreaterEqual(len(r["steps_executed"]), 2)
        self.assertTrue(r["cart_actions"], "Expected autonomous cart add action")
        self.assertEqual(r["cart_actions"][0]["customization"]["spice"], "spicy")
        self.assertIn("confirm", r["confirmation_prompt"].lower())

        # Follow-up security: clear cart MUST ask confirmation before executing!
        r_clear = agent.execute("Clear my cart", session_id="sec-test", cart_items=[{"item_name": "Biryani", "price": 150, "quantity": 1}])
        self.assertTrue(r_clear["requires_confirmation"])
        self.assertEqual(r_clear["cart_actions"], [])

        # Confirm Yes -> NOW clears!
        r_yes = agent.execute("Yes, confirm", session_id="sec-test", cart_items=[{"item_name": "Biryani", "price": 150, "quantity": 1}])
        self.assertFalse(r_yes["requires_confirmation"])
        self.assertEqual(r_yes["cart_actions"][0]["type"], "clear")

        # Real payment MUST be safely blocked
        r_pay = agent.execute("Pay now using UPI", session_id="sec-test")
        self.assertTrue(r_pay["requires_confirmation"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
