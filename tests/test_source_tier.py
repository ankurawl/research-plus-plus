import unittest
from src.source_tier import determine_source_tier

class TestSourceTier(unittest.TestCase):
    def test_tier_1_domains(self):
        # SEC filings
        self.assertEqual(determine_source_tier("https://www.sec.gov/Archives/edgar/data/123/456.txt"), 1)
        # FRED database
        self.assertEqual(determine_source_tier("https://fred.stlouisfed.org/series/GDPC1"), 1)
        # Government domains
        self.assertEqual(determine_source_tier("https://www.dol.gov/newsroom"), 1)
        self.assertEqual(determine_source_tier("https://example.gov.uk/data"), 1)

    def test_tier_2_domains(self):
        # Major news
        self.assertEqual(determine_source_tier("https://www.ft.com/content/123"), 2)
        self.assertEqual(determine_source_tier("https://bloomberg.com/news"), 2)
        # established newsletters
        self.assertEqual(determine_source_tier("https://stratechery.com/2026/article"), 2)
        # established industry reports
        self.assertEqual(determine_source_tier("https://www.gartner.com/en/documents"), 2)
        # generic edu pages
        self.assertEqual(determine_source_tier("https://cs.stanford.edu/people"), 2)

    def test_tier_3_domains(self):
        # Social media & forums
        self.assertEqual(determine_source_tier("https://reddit.com/r/technology"), 3)
        self.assertEqual(determine_source_tier("https://news.ycombinator.com/item?id=123"), 3)
        self.assertEqual(determine_source_tier("https://twitter.com/user/status/123"), 3)
        # generic blogs / substack / medium
        self.assertEqual(determine_source_tier("https://some-random-person.substack.com/post"), 3)
        self.assertEqual(determine_source_tier("https://medium.com/@author/title"), 3)

    def test_fallback_and_invalid(self):
        # unknown domains fallback to LLM suggested tier
        self.assertEqual(determine_source_tier("https://unknown-site.xyz/post", llm_suggested_tier=2), 2)
        self.assertEqual(determine_source_tier("https://unknown-site.xyz/post", llm_suggested_tier=1), 1)
        self.assertEqual(determine_source_tier("https://unknown-site.xyz/post", llm_suggested_tier=3), 3)
        # invalid suggestions fall back to 3
        self.assertEqual(determine_source_tier("https://unknown-site.xyz/post", llm_suggested_tier=5), 3)
        self.assertEqual(determine_source_tier(""), 3)

if __name__ == "__main__":
    unittest.main()
