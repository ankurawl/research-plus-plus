from urllib.parse import urlparse
from typing import Optional

# Tier 1 (High): SEC, FRED/Fed, IMF, World Bank, Academic Journals/Databases
TIER_1_DOMAINS = {
    "sec.gov",
    "fred.stlouisfed.org",
    "stlouisfed.org",
    "federalreserve.gov",
    "imf.org",
    "worldbank.org",
    "arxiv.org",
    "scholar.google.com",
    "researchgate.net",
    "nature.com",
    "sciencedirect.com",
    "jstor.org",
    "springer.com",
    "ieee.org",
    "nih.gov",
    "ncbi.nlm.nih.gov",
}

# Tier 2 (Medium): Reputable news, established industry / equity research reports, PM newsletters
TIER_2_DOMAINS = {
    "ft.com",
    "bloomberg.com",
    "reuters.com",
    "wsj.com",
    "nytimes.com",
    "economist.com",
    "cnbc.com",
    "marketwatch.com",
    "forbes.com",
    "fortune.com",
    "businessinsider.com",
    "hbr.org",
    "wired.com",
    "techcrunch.com",
    "venturebeat.com",
    "stratechery.com",
    "lennysnewsletter.com",
    "newsletter.lennysnewsletter.com",
    "gartner.com",
    "forrester.com",
    "mckinsey.com",
    "bcg.com",
    "bain.com",
    "idc.com",
}

# Tier 3 (Low/Speculative): Social media, forums, press release distribution, company marketing blogs
TIER_3_DOMAINS = {
    "reddit.com",
    "news.ycombinator.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "medium.com",
    "substack.com",
    "github.com",
    "youtube.com",
    "quora.com",
    "prnewswire.com",
    "businesswire.com",
    "globenewswire.com",
}

def get_domain_from_url(url: str) -> str:
    """Helper to extract the base/registered domain or netloc from a URL."""
    try:
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return netloc
    except Exception:
        return ""

def determine_source_tier(url: str, llm_suggested_tier: Optional[int] = None) -> int:
    """
    Determines the source tier (1, 2, or 3) for a given URL based on the domain.
    If the domain is not explicitly recognized in our lists, it falls back to:
    1. A generic rule (e.g. .gov -> Tier 1, .edu -> Tier 2)
    2. The LLM's suggested tier (clamped to 1-3)
    3. Tier 3 as a safe default
    """
    if not url:
        if llm_suggested_tier in [1, 2, 3]:
            return llm_suggested_tier
        return 3

    domain = get_domain_from_url(url)
    if not domain:
        if llm_suggested_tier in [1, 2, 3]:
            return llm_suggested_tier
        return 3

    def matches_domain_set(domain: str, domain_set: set) -> bool:
        if domain in domain_set:
            return True
        for d in domain_set:
            if domain.endswith("." + d):
                return True
        return False

    if matches_domain_set(domain, TIER_1_DOMAINS):
        return 1
    if matches_domain_set(domain, TIER_2_DOMAINS):
        return 2
    if matches_domain_set(domain, TIER_3_DOMAINS):
        return 3

    # Check for general patterns
    if domain.endswith(".gov") or domain.endswith(".gov.uk") or domain.endswith(".gov.au") or domain.endswith(".gov.sg"):
        return 1
    if domain.endswith(".edu"):
        return 2

    # Fallback to LLM suggestion if valid, otherwise Tier 3 (conservative)
    if llm_suggested_tier in [1, 2, 3]:
        return llm_suggested_tier

    return 3
