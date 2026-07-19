import os
import json
import tempfile
import unittest
from src.claim_store import ClaimStore

class TestClaimStore(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.filepath = os.path.join(self.temp_dir.name, "claims.json")
        self.store = ClaimStore(self.filepath)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_initialize_run(self):
        plan = {
            "thesis": "Test thesis",
            "sub_questions": ["Q1", "Q2"],
            "scope": "Test scope",
            "proponent_directive": "find support",
            "skeptic_directive": "find doubt"
        }
        self.store.initialize_run("test-run-123", "Test topic", plan)
        
        self.assertEqual(self.store.data["run_id"], "test-run-123")
        self.assertEqual(self.store.data["topic"], "Test topic")
        self.assertEqual(self.store.data["research_plan"]["thesis"], "Test thesis")
        self.assertTrue(os.path.exists(self.filepath))

    def test_add_claim(self):
        plan = {"thesis": "T", "sub_questions": [], "scope": "", "proponent_directive": "", "skeptic_directive": ""}
        self.store.initialize_run("test-run-123", "Test topic", plan)
        
        claim_id = self.store.add_claim(
            text="Revenue increased 10%",
            source_url="https://example.com/report",
            source_title="Report",
            source_tier=1,
            as_of_date="2026-01-01",
            submitted_by="proponent",
            claim_type="quantitative"
        )
        
        self.assertEqual(claim_id, "claim-001")
        self.assertEqual(len(self.store.data["claims"]), 1)
        self.assertEqual(self.store.data["claims"][0]["text"], "Revenue increased 10%")
        self.assertEqual(self.store.data["claims"][0]["verification_status"], "pending")

    def test_update_verification(self):
        plan = {"thesis": "T", "sub_questions": [], "scope": "", "proponent_directive": "", "skeptic_directive": ""}
        self.store.initialize_run("test-run-123", "Test topic", plan)
        
        claim_id = self.store.add_claim(
            text="Revenue increased 10%",
            source_url="https://example.com/report",
            source_title="Report",
            source_tier=1,
            as_of_date="2026-01-01",
            submitted_by="proponent",
            claim_type="quantitative"
        )
        
        success = self.store.update_verification(claim_id, "verified", "Matches SEC filing exactly", None)
        self.assertTrue(success)
        self.assertEqual(self.store.data["claims"][0]["verification_status"], "verified")
        self.assertEqual(self.store.data["claims"][0]["verifier_note"], "Matches SEC filing exactly")

    def test_add_inaccessible_source(self):
        self.store.add_inaccessible_source(
            url="https://paywall.com",
            reason="paywall",
            fallback_used="snippet",
            snippet="Paywalled news article."
        )
        self.assertEqual(len(self.store.data["inaccessible_sources"]), 1)
        self.assertEqual(self.store.data["inaccessible_sources"][0]["url"], "https://paywall.com")

if __name__ == "__main__":
    unittest.main()
