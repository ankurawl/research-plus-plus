# Review & Critique of Research Plus — draft-plan-v1

This document focuses on identifying blind spots, structural risks, and implementation challenges not addressed in the primary plan.

---

## 1. Rate Limits, Token Budgets, and Cost Explosion
*   **The Risk**: The current plan mentions "monitoring budget/tokens" but lacks any design. A multi-agent loop with scraper inputs can easily exceed token limits or run up high costs quickly.
*   **Recommendation**: Implement a programmatic token budget system. Define ceilings per agent per run, with the Lead Orchestrator acting as a gatekeeper. Log usage dynamically at each step.

---

## 2. Web Scraping Complexity
*   **The Risk**: Relegating web scraping to a single `scraper.py` file overlooks significant real-world friction: paywalls on key financial outlets (Bloomberg, WSJ), JavaScript rendering on dynamic data portals, rate limits, and raw HTML sanitization.
*   **Recommendation**: Accept that some Tier 2 paywalled sources will be inaccessible in v1. Lean on search API snippets and specialized reader APIs (e.g., Jina Reader, Firecrawl) rather than writing custom general-purpose DOM scrapers.

---

## 3. Error Handling and Graceful Degradation
*   **The Risk**: There is no fallback behavior for missing/unreliable MCP servers, scrape failures, or irreconcilable contradictions between the Proponent and Skeptic agents.
*   **Recommendation**: Specify a degradation model. Allow the Orchestrator to output reports with highlighted "information gaps" or lower confidence scores rather than throwing critical errors.

---

## 4. Fact-Checker Scope Overload
*   **The Risk**: The Verifier Agent is expected to match semantic claims, detect numeric contradictions, and score source reliability in a single LLM pass. LLMs are notoriously unreliable at math and factual consistency checks in isolation.
*   **Recommendation**: Split verification into:
    *   A **Data Verifier** tool that cross-checks quantitative claims directly against structured MCP data (e.g. FRED).
    *   A **Coherence Evaluator** that resolves semantic and logic gaps between opposing viewpoints.

---

## 5. Lack of Intermediate Data Model
*   **The Risk**: The current flow passes unstructured text blobs directly from workers to the fact-checker. This makes incremental runs impossible, drives up token costs, and leaves no clean audit trail of how conclusions were reached.
*   **Recommendation**: Define a structured `Claim` schema in JSON or a local SQLite db (e.g., fields for text, source URL, source tier, date, verification status). This serves as the source of truth for the output writer.

---

## 6. Output Formatting details (The "Last Mile")
*   **The Risk**: The plan lacks execution details for generating visual charts (in the `images/` directory) and handling inline citation mappings correctly across three different text styles (Report, Blog, LinkedIn).
*   **Recommendation**: Handle visual generation using a dedicated script (e.g., matplotlib via LLM-generated specs or a charting helper) and define a consistent citation standard (e.g., markdown footnotes).

---

## 7. Clarification on "No Paid API Keys"
*   **The Risk**: The initial "No External API Keys" constraint was too restrictive, as FRED and search engines require API keys even on their free tiers.
*   **Recommendation**: Frame this principle as **"No Paid API Keys"** (using local Antigravity runtime for LLM access). Document the setup of free-tier keys for data sources in `config/settings.yaml`.
