import unittest
from unittest.mock import patch

from backend.llm import enrich_property_brief
from backend.property_advisor import apply_llm_enrichment


class OpenRouterEnrichmentTests(unittest.TestCase):
    def test_returns_none_without_api_key(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(enrich_property_brief({"customer": {}, "recommendations": []}))

    def test_apply_enrichment_overlays_summary_and_area_copy(self):
        result = {
            "customer": {"name": "Priya Shah"},
            "summary": "Rule summary",
            "advisor_tips": ["Old tip"],
            "recommendations": [
                {
                    "town_city": "Reading",
                    "headline": "Old headline",
                    "why_this_customer": ["Old reason"],
                }
            ],
            "meta": {"llm_used": False, "llm_model": None, "engine": "rules"},
        }
        fake = {
            "summary": "For Priya Shah, lead with Reading.",
            "advisor_tips": ["Talk schools first"],
            "area_narratives": [
                {
                    "town_city": "Reading",
                    "headline": "Reading suits Priya's family brief",
                    "why_this_customer": ["School quality aligns with the upsizing brief"],
                }
            ],
            "model": "openai/gpt-4o-mini",
        }
        with patch("backend.llm.llm_configured", return_value=True), patch(
            "backend.llm.enrich_property_brief", return_value=fake
        ):
            enriched = apply_llm_enrichment(result)

        self.assertTrue(enriched["meta"]["llm_used"])
        self.assertEqual(enriched["summary"], "For Priya Shah, lead with Reading.")
        self.assertEqual(enriched["recommendations"][0]["headline"], "Reading suits Priya's family brief")


if __name__ == "__main__":
    unittest.main()
