import os
import json
import tempfile
import unittest
from src.run_logger import RunLogger
from src.claim_store import ClaimStore

class TestRunLogger(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.logger = RunLogger(
            output_dir=self.temp_dir.name,
            run_id="test-run",
            topic="Test Topic",
            global_token_limit=100000
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_logger_stages(self):
        self.logger.start_stage("proponent")
        self.logger.end_stage("proponent", status="completed", tokens_in=5000, tokens_out=1500, claims_extracted=5)
        
        self.assertEqual(len(self.logger.run_log_data["stages"]), 1)
        self.assertEqual(self.logger.run_log_data["stages"][0]["agent"], "proponent")
        self.assertEqual(self.logger.run_log_data["stages"][0]["tokens_in"], 5000)
        self.assertEqual(self.logger.run_log_data["stages"][0]["tokens_out"], 1500)
        self.assertEqual(self.logger.run_log_data["stages"][0]["claims_extracted"], 5)

    def test_logger_finalize(self):
        self.logger.start_stage("orchestrator")
        self.logger.end_stage("orchestrator", status="completed", tokens_in=1000, tokens_out=200)
        
        self.logger.start_stage("proponent")
        self.logger.end_stage("proponent", status="completed", tokens_in=4000, tokens_out=800, sources_attempted=5, sources_succeeded=4, claims_extracted=6)
        
        self.logger.record_cache_hit()
        self.logger.record_cache_miss()
        
        store_filepath = os.path.join(self.temp_dir.name, "claims.json")
        store = ClaimStore(store_filepath)
        plan = {"thesis": "T", "sub_questions": [], "scope": "", "proponent_directive": "", "skeptic_directive": ""}
        store.initialize_run("test-run", "Test Topic", plan)
        store.add_claim("Claim 1", "url", "title", 2, "2026-01-01", "proponent", "quantitative")
        
        self.logger.finalize(status="completed", claim_store=store)
        
        totals = self.logger.run_log_data["totals"]
        self.assertEqual(totals["total_tokens_in"], 5000)
        self.assertEqual(totals["total_tokens_out"], 1000)
        self.assertEqual(totals["total_tokens"], 6000)
        self.assertEqual(totals["budget_used_pct"], 6.0)
        self.assertEqual(totals["total_claims"], 6)
        self.assertEqual(totals["total_sources_attempted"], 5)
        self.assertEqual(totals["total_sources_succeeded"], 4)
        self.assertEqual(totals["source_success_rate_pct"], 80.0)
        self.assertEqual(self.logger.run_log_data["cache_stats"]["hits"], 1)
        self.assertEqual(self.logger.run_log_data["cache_stats"]["misses"], 1)

if __name__ == "__main__":
    unittest.main()
