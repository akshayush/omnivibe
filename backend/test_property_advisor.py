import unittest

from fastapi.testclient import TestClient

from backend.main import app
from backend.property_advisor import CustomerProfile, recommend_areas


class PropertyAdvisorEngineTests(unittest.TestCase):
    def test_buy_recommendations_are_personalised_by_name_and_budget(self):
        family = recommend_areas(
            CustomerProfile(
                customer_name="Priya Shah",
                intent="buy",
                life_stage="upsizing_family",
                budget_min=250_000,
                budget_max=450_000,
                bedrooms_min=3,
                household_size=4,
                priorities=["schools", "green_space", "low_crime"],
                garden_required=True,
                preferred_regions=["South East", "East of England"],
            ),
            use_llm=False,
        )
        investor = recommend_areas(
            CustomerProfile(
                customer_name="James Cole",
                intent="buy",
                life_stage="investor",
                budget_max=300_000,
                priorities=["growth", "affordability"],
                property_types=["Flat", "Terraced"],
            ),
            use_llm=False,
        )

        self.assertIn("Priya Shah", family["summary"])
        self.assertIn("James Cole", investor["summary"])
        self.assertGreaterEqual(len(family["recommendations"]), 1)
        self.assertGreaterEqual(len(investor["recommendations"]), 1)
        self.assertNotEqual(
            family["recommendations"][0]["town_city"],
            investor["recommendations"][0]["town_city"],
        )

    def test_sell_recommendations_include_liquidity_signals(self):
        result = recommend_areas(
            CustomerProfile(
                customer_name="Helen Brooks",
                intent="sell",
                life_stage="downsizer",
                current_town="Manchester",
                current_property_type="Terraced",
                current_bedrooms=3,
                timeline="asap",
            ),
            use_llm=False,
        )
        self.assertIn("Helen Brooks", result["summary"])
        top = result["recommendations"][0]
        self.assertEqual(top["recommended_action"], "sell")
        self.assertTrue(top["why_this_customer"])


class PropertyAdvisorApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_options_endpoint(self):
        response = self.client.get("/api/demo/property-advisor/options")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("London", payload["towns"])
        self.assertGreater(payload["sample_size"], 100)

    def test_recommend_endpoint(self):
        response = self.client.post(
            "/api/demo/property-advisor/recommend",
            json={
                "customer_name": "Aisha Khan",
                "intent": "both",
                "life_stage": "first_time_buyer",
                "budget_max": 320000,
                "bedrooms_min": 2,
                "priorities": ["affordability", "transport"],
                "preferred_cities": ["Manchester", "Leeds", "Birmingham"],
                "use_llm": False,
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("Aisha Khan", payload["summary"])
        self.assertTrue(payload["recommendations"])
        self.assertIn(payload["recommendations"][0]["town_city"], {"Manchester", "Leeds", "Birmingham"})


if __name__ == "__main__":
    unittest.main()
