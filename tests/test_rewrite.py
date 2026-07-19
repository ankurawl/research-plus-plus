import os
import json
import tempfile
import unittest
from unittest.mock import patch
from src.pipeline import PipelineRunner

class TestRewriteMarketing(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        
        # Create a dummy claims.json inside the temp directory
        self.claims_path = os.path.join(self.temp_dir.name, "claims.json")
        self.dummy_data = {
            "run_id": "test-run-slug-1234",
            "topic": "artificial intelligence impact",
            "research_plan": {
                "thesis": "AI is changing software development.",
                "proponent_directive": "Find developer productivity improvements",
                "skeptic_directive": "Find training cost hurdles",
                "sub_questions": ["Is AI coding faster?", "What are the errors?"]
            },
            "created_at": "2026-07-18T13:56:00",
            "claims": [
                {
                    "id": "claim-001",
                    "text": "Developers are 55% faster with coding assistants.",
                    "source_url": "https://github.com/blog",
                    "source_title": "GitHub Blog",
                    "source_tier": 3,
                    "as_of_date": "2026-01-01",
                    "submitted_by": "proponent",
                    "claim_type": "quantitative",
                    "verification_status": "verified",
                    "verifier_note": "Matches report.",
                    "authoritative_value": None
                }
            ],
            "inaccessible_sources": []
        }
        with open(self.claims_path, "w", encoding="utf-8") as f:
            json.dump(self.dummy_data, f, indent=2)

        # Place a dummy detailed_report.md to verify it is NOT overwritten
        self.report_path = os.path.join(self.temp_dir.name, "detailed_report.md")
        with open(self.report_path, "w", encoding="utf-8") as f:
            f.write("Original Detailed Report Content")

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch.dict(os.environ, {"MOCK_MODE": "true"})
    def test_rewrite_marketing_posts(self):
        runner = PipelineRunner(use_cache=True)
        
        # Ensure we run in async
        import asyncio
        asyncio.run(runner.rewrite_marketing_posts(self.temp_dir.name))

        # Check if blogpost.md and linkedin_post.md are created
        blog_path = os.path.join(self.temp_dir.name, "blogpost.md")
        linkedin_path = os.path.join(self.temp_dir.name, "linkedin_post.md")
        
        self.assertTrue(os.path.exists(blog_path), "blogpost.md was not created.")
        self.assertTrue(os.path.exists(linkedin_path), "linkedin_post.md was not created.")
        
        # Verify detailed_report.md was NOT overwritten (remains with original content)
        with open(self.report_path, "r", encoding="utf-8") as f:
            report_content = f.read()
        self.assertEqual(report_content, "Original Detailed Report Content")

        # Verify that mock content got written (from config/mock_responses.json)
        with open(blog_path, "r", encoding="utf-8") as f:
            blog_content = f.read()
        self.assertIn("Mac Mini", blog_content)

if __name__ == "__main__":
    unittest.main()
