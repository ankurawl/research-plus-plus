import os
import tempfile
import unittest
from src.claim_store import ClaimStore

class TestThesisRelevance(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.filepath = os.path.join(self.temp_dir.name, "claims.json")
        self.store = ClaimStore(self.filepath)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_thesis_sync_and_relevance_gate(self):
        # 1. Initialize run with initial developer productivity thesis
        initial_plan = {
            "thesis": "Developer productivity tools and PR cycle times",
            "sub_questions": ["PR cycle time metrics"],
            "scope": "Dev tools",
            "proponent_directive": "find PR velocity",
            "skeptic_directive": "find review fatigue"
        }
        self.store.initialize_run("run-1", "Dev Productivity", initial_plan, core_thesis="Developer productivity tools and PR cycle times")

        # 2. Add claims under original thesis
        c1 = self.store.add_claim(
            text="PR cycle times dropped to sub 8 hours",
            source_url="https://example.com/pr",
            source_title="PR Study",
            source_tier=2,
            as_of_date="2026-01-01",
            submitted_by="proponent",
            claim_type="quantitative"
        )
        c2 = self.store.add_claim(
            text="Teams suffer from build trap by focusing on outputs rather than business outcomes",
            source_url="https://example.com/build-trap",
            source_title="Build Trap Study",
            source_tier=2,
            as_of_date="2026-01-01",
            submitted_by="proponent",
            claim_type="qualitative"
        )

        active_before = self.store.get_active_claims()
        self.assertEqual(len(active_before), 2)

        # 3. Synchronize thesis to new core thesis ("Build trap: outcomes over outputs")
        new_thesis = "Build trap: technology industry focuses on outputs rather than customer outcomes"
        self.store.sync_thesis(new_thesis)

        # 4. Check active claims - PR claim (zero keyword overlap) should be marked out_of_scope
        active_after = self.store.get_active_claims()
        active_texts = [c["text"] for c in active_after]
        
        self.assertIn("Teams suffer from build trap by focusing on outputs rather than business outcomes", active_texts)
        self.assertNotIn("PR cycle times dropped to sub 8 hours", active_texts)
        
        # Verify out_of_scope claim status
        for claim in self.store.data["claims"]:
            if "PR cycle times" in claim["text"]:
                self.assertEqual(claim["verification_status"], "out_of_scope")

if __name__ == "__main__":
    unittest.main()
