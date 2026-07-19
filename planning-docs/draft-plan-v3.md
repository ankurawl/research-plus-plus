# Research Plus: Implementation Plan (v3)

This is the active implementation plan for **Research Plus**, a fact-based research engine that uses a multi-agent system to deliver deep, unbiased research dossiers. It replaces [draft-plan-v2](draft-plan-v2.md) with a simplified, iterative approach.

### How This Plan Is Organized

The plan is split into two parts:

1.  **Phase 1** is specified in full detail. It is the minimum viable pipeline: an end-to-end system you can run on day one that produces all three outputs and logs everything needed to guide future improvements.
2.  **Future Phases** are outlined as a menu of improvements, not a fixed roadmap. Each one is driven by specific signals from Phase 1's run data.

### Design Principles

1.  **Iterative development**: Ship the simplest working pipeline first. Let real usage data drive what to build next.
2.  **Observability over planning**: Instrument heavily. Every run produces structured metrics and logs that reveal what's working and what's not.
3.  **Track everything, enforce almost nothing**: Log per-agent tokens, source success rates, claim distributions, and cache ages. Only enforce the global token budget ceiling. Let the data tell you what to constrain.
4.  **No paid API keys**: LLM inference runs on your existing Google plan via the Antigravity Python SDK. External data sources (e.g., FRED, Brave Search) may use free-tier API keys.
5.  **All outputs are drafts**: The detailed report, blog post, and LinkedIn post are intended for human review before publishing.

---

# Part 1: Phase 1 (Minimum Viable Pipeline)

## 1. Pipeline Overview

Phase 1 is a sequential, four-agent pipeline. The user provides a topic, and the system produces three text outputs plus full run diagnostics.

```mermaid
graph TD
    User([User Prompt]) --> Orchestrator[Orchestrator]

    Orchestrator -->|Research Plan JSON| Proponent[Proponent Agent]
    Orchestrator -->|Research Plan JSON| Skeptic[Skeptic Agent]

    Proponent -->|Structured Claims| ClaimStore[(claims.json)]
    Skeptic -->|Structured Claims| ClaimStore

    ClaimStore --> DataVerifier[Data Verifier]
    DataVerifier -->|Verified Claims| ClaimStore

    ClaimStore --> Writer[Writer Agent]

    Writer --> Report[detailed_report.md]
    Writer --> Blog[blogpost.md]
    Writer --> LinkedIn[linkedin_post.md]

    subgraph Observability
        RunLog[(run_log.json)]
        LogFile[(run.log)]
    end

    Orchestrator -.->|logs| RunLog
    Proponent -.->|logs| RunLog
    Skeptic -.->|logs| RunLog
    DataVerifier -.->|logs| RunLog
    Writer -.->|logs| RunLog
```

### What Phase 1 Includes

*   4 agents: Orchestrator, Proponent, Skeptic, Data Verifier, Writer.
*   Sequential execution (no parallelism).
*   Structured Claim Store (`claims.json`) as the inter-agent contract.
*   Structured run log (`run_log.json`) with per-agent metrics.
*   Human-readable log file (`run.log`) for debugging.
*   Post-run CLI summary printed to terminal.
*   Web search via Brave Search MCP + Jina Reader API for full-text extraction.
*   MCP client for FRED and Yahoo Finance (Data Verifier uses these independently).
*   Basic cache (cache or don't, with `--no-cache` flag).
*   Global token budget with user-pause at ceiling.
*   Three outputs: detailed report, blog post, LinkedIn post.
*   Timestamped output directories.
*   External prompt templates.

### What Phase 1 Does NOT Include

These are explicitly deferred to future phases:

*   Coherence Evaluator agent (review contradictions manually via `claims.json` first).
*   Chart/visualization generation.
*   `--resume` flag for pipeline recovery.
*   Per-domain `source_access.yaml` configuration.
*   Multi-level source fallback chains (Phase 1 uses: try reader API → fall back to search snippet → log failure).
*   Per-agent budget caps.
*   SEC EDGAR MCP or academic APIs (Semantic Scholar, arXiv).
*   Cache staleness warnings or auto-expiry.

---

## 2. Agent Roles (Phase 1)

### 2a. Orchestrator

*   **Input**: User's topic string.
*   **Output**: A Research Plan JSON object.
*   **Behavior**: Decomposes the topic into a thesis and a capped set of sub-questions. Defines scope boundaries.

Research Plan schema:

```json
{
  "thesis": "NVIDIA's dominance in AI accelerators is sustainable in the medium term.",
  "sub_questions": [
    "What is NVIDIA's current market share in data center GPUs?",
    "What competitive threats exist from AMD, Intel, and custom silicon?",
    "How durable is the CUDA software ecosystem moat?",
    "What are the key risks to NVIDIA's pricing power?"
  ],
  "scope": "Focus on data center / AI training market. Exclude gaming, automotive, and consumer GPUs.",
  "proponent_directive": "Find evidence supporting NVIDIA's continued dominance.",
  "skeptic_directive": "Find evidence of competitive threats, market risks, and weaknesses."
}
```

*   `sub_questions` is capped at **5** for Phase 1.
*   The Orchestrator's prompt template instructs it to always produce this JSON format.
*   The full research plan is logged in `run_log.json` for post-run review.

### 2b. Proponent Agent

*   **Input**: Research Plan JSON (thesis, sub_questions, proponent_directive).
*   **Output**: Structured claims written to `claims.json`.
*   **Behavior**: Generates targeted search queries, retrieves source content via web search + reader API, extracts structured claims supporting the thesis.
*   Each claim follows the Claim schema (see §3).

### 2c. Skeptic Agent

*   **Input**: Research Plan JSON (thesis, sub_questions, skeptic_directive).
*   **Output**: Structured claims written to `claims.json`.
*   **Behavior**: Same as Proponent but formulates "anti-hypothesis" queries. Searches for limitations, risks, contrary data, and alternative explanations.

### 2d. Data Verifier

*   **Input**: All claims from `claims.json`.
*   **Output**: Updated `claims.json` with verification status on each claim.
*   **Behavior**: Iterates through claims. For quantitative claims, independently queries MCP servers (FRED, Yahoo Finance) to check numbers. Tags each claim as:
    *   `verified`: confirmed against authoritative source.
    *   `corrected`: number was wrong; authoritative value attached.
    *   `unverifiable`: no structured data source available to check.
    *   `contradicted`: authoritative source directly contradicts the claim.
*   Qualitative claims are tagged `unverifiable` in Phase 1. (Future phases may add source corroboration.)

### 2e. Writer Agent

*   **Input**: Verified `claims.json`.
*   **Output**: Three files: `detailed_report.md`, `blogpost.md`, and `linkedin_post.md`.
*   **Behavior**: Three sequential LLM calls, each with its own prompt template and tone:
    1.  **Report**: Long-form, structured sections, numbered footnote citations. Includes an "Inaccessible Sources" appendix and "Open Questions" section for contradicted claims.
    2.  **Blog post**: Conversational, first-person, inline hyperlinks, 1,000–2,500 words.
    3.  **LinkedIn post**: Hook-driven, professional, 150–300 words, CTA linking to the blog.
*   The Writer uses **only** claims from `claims.json`. It does not fabricate content to fill gaps.

---

## 3. Claim Store Schema

All agents communicate through `claims.json`, a structured JSON file saved to the run's output directory. The Claim Store is written to disk after each agent completes, creating a checkpoint.

```json
{
  "run_id": "nvidia-ai-strategy-20260716-1530",
  "topic": "NVIDIA's AI chip dominance and competitive threats",
  "research_plan": {
    "thesis": "...",
    "sub_questions": ["..."],
    "scope": "...",
    "proponent_directive": "...",
    "skeptic_directive": "..."
  },
  "created_at": "2026-07-16T15:30:00-05:00",
  "claims": [
    {
      "id": "claim-001",
      "text": "NVIDIA's data center revenue grew 122% year-over-year in Q1 FY2026.",
      "source_url": "https://investor.nvidia.com/...",
      "source_title": "NVIDIA Q1 FY2026 Earnings Release",
      "source_tier": 1,
      "as_of_date": "2025-05-28",
      "submitted_by": "proponent",
      "claim_type": "quantitative",
      "verification_status": "pending",
      "verifier_note": null,
      "authoritative_value": null
    }
  ],
  "inaccessible_sources": [
    {
      "url": "https://www.bloomberg.com/...",
      "reason": "paywall",
      "fallback_used": "search_snippet",
      "snippet": "Bloomberg reports NVIDIA faces increasing..."
    }
  ]
}
```

**Design decisions**:

*   JSON files, one per run. Simple, portable, easy to inspect.
*   The `research_plan` is embedded in the Claim Store so every run is self-contained. You can review any historical run without needing separate files.
*   `verification_status` starts as `pending` when the Proponent/Skeptic writes the claim. The Data Verifier updates it.
*   `claims.json` is the audit trail: every claim traces back to who submitted it, what source it came from, and what the verifier found.

---

## 4. Observability

Observability is a Phase 1 core feature, not an add-on. Every run produces three observability artifacts.

### 4a. Structured Run Log (`run_log.json`)

Machine-readable metrics for post-run analysis and cross-run comparison.

```json
{
  "run_id": "nvidia-ai-strategy-20260716-1530",
  "topic": "NVIDIA's AI chip dominance and competitive threats",
  "started_at": "2026-07-16T15:30:00-05:00",
  "completed_at": "2026-07-16T15:41:20-05:00",
  "status": "completed",
  "stages": [
    {
      "agent": "orchestrator",
      "status": "completed",
      "started_at": "2026-07-16T15:30:00-05:00",
      "completed_at": "2026-07-16T15:30:12-05:00",
      "duration_seconds": 12,
      "tokens_in": 850,
      "tokens_out": 1200
    },
    {
      "agent": "proponent",
      "status": "completed",
      "started_at": "2026-07-16T15:30:12-05:00",
      "completed_at": "2026-07-16T15:33:45-05:00",
      "duration_seconds": 213,
      "tokens_in": 32000,
      "tokens_out": 8500,
      "sources_attempted": 14,
      "sources_succeeded": 9,
      "sources_failed": 5,
      "claims_extracted": 18
    },
    {
      "agent": "skeptic",
      "status": "completed",
      "duration_seconds": 198,
      "tokens_in": 29000,
      "tokens_out": 7800,
      "sources_attempted": 12,
      "sources_succeeded": 8,
      "sources_failed": 4,
      "claims_extracted": 16
    },
    {
      "agent": "data_verifier",
      "status": "completed",
      "duration_seconds": 85,
      "tokens_in": 18000,
      "tokens_out": 5200,
      "claims_verified": 12,
      "claims_corrected": 1,
      "claims_unverifiable": 18,
      "claims_contradicted": 3
    },
    {
      "agent": "writer",
      "status": "completed",
      "duration_seconds": 172,
      "tokens_in": 22000,
      "tokens_out": 16000,
      "outputs_generated": ["detailed_report.md", "blogpost.md", "linkedin_post.md"]
    }
  ],
  "totals": {
    "duration_seconds": 680,
    "total_tokens_in": 101850,
    "total_tokens_out": 38700,
    "total_tokens": 140550,
    "budget_used_pct": 56.2,
    "total_claims": 34,
    "total_sources_attempted": 26,
    "total_sources_succeeded": 17,
    "source_success_rate_pct": 65.4
  },
  "cache_stats": {
    "hits": 3,
    "misses": 23,
    "oldest_hit_age_days": 0
  }
}
```

### 4b. Human-Readable Log (`run.log`)

A timestamped, line-by-line log file using Python's `logging` module with JSON-formatted entries. Every significant action is logged:

*   Agent start/stop events.
*   Each search query executed and its result count.
*   Each URL fetch attempt and its outcome (success, paywall, timeout, error).
*   Each claim extracted (summary, not full text).
*   Each verification check and its result.
*   Each Writer output generated.
*   Token usage per LLM call.
*   Budget warnings.

This is the file you open when something looks wrong in the final report and you want to trace what happened.

### 4c. Post-Run CLI Summary

Printed to the terminal immediately after each run:

```
══════════════════════════════════════════════
  Research Plus: Run Complete
  Topic: NVIDIA AI chip strategy
  Run ID: nvidia-ai-strategy-20260716-1530
──────────────────────────────────────────────
  Duration:       11m 20s
  Total Tokens:   140,550
  Budget Used:    56.2% (of 250,000)
──────────────────────────────────────────────
  Sources:        17 succeeded / 26 attempted (65.4%)
  Claims:         34 extracted
    Verified: 12  |  Unverifiable: 18  |  Contradicted: 3  |  Corrected: 1
  Inaccessible:   5 sources (see report appendix)
──────────────────────────────────────────────
  Outputs:
    ✔ detailed_report.md   (3,842 words, 22 citations)
    ✔ blogpost.md           (1,650 words)
    ✔ linkedin_post.md      (210 words)
    ✔ claims.json
    ✔ run_log.json
    ✔ run.log
══════════════════════════════════════════════
```

### What the Observability Data Tells You

After 5–10 runs, the run logs answer the critical questions for future phases:

| Question | Where to Find the Answer |
|---|---|
| Are the budget allocation percentages reasonable? | Compare per-agent `tokens_in + tokens_out` across runs in `run_log.json`. |
| Is the Data Verifier worth its token cost? | Check `claims_verified` vs. `claims_unverifiable`. If 90% are unverifiable, consider deferring verification for some topic types. |
| Which sources reliably work vs. fail? | Aggregate `sources_attempted` / `sources_succeeded` and review `inaccessible_sources` in `claims.json`. |
| Does the Proponent/Skeptic split work for all topics? | Review `claims.json` to see if the Skeptic produces useful claims for exploratory topics, or forced contrarian filler? |
| Is the cache helping or hiding stale data? | Check `cache_stats.oldest_hit_age_days` across runs. |
| Are prompts producing good output? | Read the generated reports and trace weak sections back to specific claims in `claims.json`. |

---

## 5. Source Retrieval (Phase 1)

Phase 1 uses a simple two-step retrieval strategy for all web sources. No per-domain configuration.

### Retrieval Flow

1.  **Search**: Agent generates search queries → Brave Search MCP returns URLs and snippets.
2.  **Full-text extraction**: For each promising URL, try Jina Reader API. If it fails (paywall, timeout), keep the search snippet as a low-confidence source.
3.  **Log everything**: Every URL attempt and its outcome is logged in `run.log` and counted in `run_log.json`.

### MCP Servers (Phase 1)

| Server | Purpose | Used By | Required |
|---|---|---|---|
| Brave Search MCP | Web search | Proponent, Skeptic | Yes (free-tier key) |
| FRED MCP | Macroeconomic data | Data Verifier | Optional (if not configured, quantitative macro claims are marked `unverifiable`) |
| Yahoo Finance MCP | Financial data | Data Verifier | Optional (shares the same graceful fallback) |

If an MCP server is not configured or unreachable, the pipeline continues. Affected claims are marked `unverifiable` and the run log records the failure. The system is functional with only the Brave Search MCP configured.

### Reader API

*   Jina Reader API (free tier) for full-text extraction from URLs.
*   If Jina fails for a URL, the system falls back to the search snippet. The URL is logged in `inaccessible_sources`.
*   No BeautifulSoup scraper in Phase 1; add it in a future phase if run logs show Jina's failure rate is too high for specific source types.

---

## 6. Token Budget (Phase 1)

### How It Works

*   The global token budget is set in `config/settings.yaml` (default: 250,000 tokens).
*   The orchestrator pipeline tracks cumulative token usage across all agent calls.
*   At **100% of budget**, the pipeline **pauses** and prompts the user:
    *   Shows current usage and what stages remain.
    *   User can: (a) increase the budget and continue, or (b) stop and generate a partial report from collected claims.
*   Per-agent usage is **tracked in run_log.json but not enforced**. No per-agent caps.

### settings.yaml (Phase 1)

```yaml
budget:
  global_token_limit: 250000

mcp_servers:
  brave_search:
    enabled: true
    # API key set via environment variable BRAVE_API_KEY
  fred:
    enabled: false
    # API key set via environment variable FRED_API_KEY
  yahoo_finance:
    enabled: false

reader_api:
  provider: "jina"
  # Free tier, no key required for moderate usage

cache:
  enabled: true
  directory: "cache/"
```

---

## 7. Error Handling (Phase 1)

Simple rule: **no single failure kills the pipeline**. Every agent can degrade gracefully.

| Agent | Failure Mode | Response |
|---|---|---|
| Orchestrator | Cannot decompose topic | Halt: prompt user to refine the topic. This is the only hard failure. |
| Proponent | Returns zero claims | Log warning. Continue with Skeptic claims only. Report notes the gap. |
| Skeptic | Returns zero claims | Log warning. Continue with Proponent claims only. Report notes the gap. |
| Data Verifier | MCP server unreachable | Mark all affected claims `unverifiable`. Continue. Log the failure. |
| Writer | Insufficient claims | Generate shorter report with "gaps in coverage" sections. Never fabricate. |

The Claim Store is saved to disk after each agent completes. If the pipeline crashes, `claims.json` contains whatever was collected up to that point. Manual recovery is possible by re-running with the partial data. (`--resume` is deferred to a future phase.)

---

## 8. Output Specification (Phase 1)

### 8a. Detailed Research Report (`detailed_report.md`)

*   Long-form markdown with structured sections.
*   **Citation style**: Numbered footnotes at the bottom (academic style).
*   **Required sections**: Executive Summary, Background, Supporting Evidence, Counter-Evidence & Risks, Data Verification Summary, Open Questions, Conclusion, References, Inaccessible Sources Appendix.
*   No charts in Phase 1.

### 8b. Blog Post (`blogpost.md`)

*   Narrative markdown optimized for [www.ankur-aggarwal.com](http://www.ankur-aggarwal.com).
*   Conversational, first-person, inline hyperlinks, 1,000–2,500 words.

### 8c. LinkedIn Post (`linkedin_post.md`)

*   Plain text, professional, hook-driven opening, 150–300 words.
*   Includes a call-to-action linking to the blog post.

### Output Directory Structure

```
output/
└── nvidia-ai-strategy/
    └── 2026-07-16_1530/
        ├── claims.json           # Structured claim store (inter-agent contract + audit trail)
        ├── run_log.json          # Structured per-stage metrics
        ├── run.log               # Human-readable timestamped log
        ├── detailed_report.md    # Research report with footnote citations
        ├── blogpost.md           # Blog post draft
        └── linkedin_post.md     # LinkedIn post draft
```

---

## 9. Domain Focus

The system's primary research domains are economics, business, and technology. **"Tech" is defined broadly**: it encompasses not only technical topics (e.g., chip architectures, AI model benchmarks) but also technology product building, product management, product strategy, go-to-market analysis, and the business dynamics of technology companies. This reflects the perspective of a product manager at a technology company whose interests span the full stack from engineering fundamentals to market positioning.

### Domain Guidelines

*   **Quantitative Grounding**: If a source mentions "rapid revenue growth", the extraction agent will seek the exact numerical percentage (e.g., "revenue grew by 24% year-over-year in Q3 2025").
*   **Time-Stamp Tracking**: Every fact is tagged with its `as_of_date` to prevent stale comparisons.
*   **Trust Tiering Rubric**:
    *   *Tier 1 (High)*: SEC filings, FRED (Federal Reserve), IMF, World Bank, peer-reviewed journals.
    *   *Tier 2 (Medium)*: Financial Times, Bloomberg, Reuters, WSJ, reputable tech/product newsletters (Stratechery, Lenny's Newsletter), equity research reports, industry analyst reports (Gartner, Forrester).
    *   *Tier 3 (Low)*: Generic blog posts, tech forums (Hacker News), social media threads, press releases, company marketing blogs.

> **Note**: This rubric is a starting point. After 5–10 runs, review `claims.json` to see which sources appear and whether the tiers need expansion or adjustment, particularly for product and technology sources.

---

## 10. Prompt Templates

Agent behavior is driven by system prompt templates stored in `config/prompts/`. This allows iterating on prompt quality without changing code.

```
config/
├── settings.yaml
└── prompts/
    ├── orchestrator.md
    ├── proponent.md
    ├── skeptic.md
    ├── data_verifier.md
    ├── writer_report.md
    ├── writer_blog.md
    └── writer_linkedin.md
```

---

## 11. Directory Structure (Phase 1)

```
research-plus/
├── planning-docs/           # Project documentation and plans
│   ├── draft-plan-v0.md
│   ├── draft-plan-v1.md
│   ├── draft-plan-v1-critique.md
│   ├── draft-plan-v2.md
│   ├── draft-plan-v2-critique.md
│   └── draft-plan-v3.md     # This document
├── config/
│   ├── settings.yaml        # Global settings, MCP config, budget
│   └── prompts/             # Agent system prompt templates
├── src/
│   ├── __init__.py
│   ├── main.py              # CLI entrypoint (argparse)
│   ├── pipeline.py          # Sequential pipeline loop + budget enforcement
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base.py          # Base agent class (wraps google-antigravity SDK)
│   │   ├── orchestrator.py  # Research Plan generation
│   │   ├── proponent.py     # Supporting evidence researcher
│   │   ├── skeptic.py       # Counter-evidence researcher
│   │   ├── data_verifier.py # Quantitative claim verifier (MCP access)
│   │   └── writer.py        # Report, blog, LinkedIn generation
│   ├── retrieval.py         # Brave Search + Jina Reader API (single file for Phase 1)
│   ├── mcp_client.py        # MCP client connector (FRED, YFinance)
│   ├── claim_store.py       # Claim Store read/write/validation
│   ├── run_logger.py        # run_log.json builder + post-run CLI summary
│   └── cache.py             # Simple URL → content cache
├── output/                  # Generated output files (timestamped subdirectories)
├── cache/                   # Cached web content, MCP results, search results
├── tests/
│   ├── test_claim_store.py  # Schema validation
│   └── test_run_logger.py   # Run log structure validation
├── requirements.txt
└── README.md
```

**Key simplifications from v2**:

*   `retrieval/` package collapsed to a single `retrieval.py` (no academic.py, reader.py, scraper.py split until needed).
*   `budget.py` merged into `pipeline.py` (budget tracking is simple enough to be part of the pipeline loop).
*   No `source_access.yaml` (hardcoded two-step retrieval: search → reader API → fallback to snippet).
*   No `charts.py`.
*   `orchestrator.py` moved from a standalone pipeline controller to an agent in `agents/`. Pipeline control lives in `pipeline.py`.
*   `run_logger.py` is new; it owns the `run_log.json` structure and the post-run CLI summary.

---

## 12. Phase 1 Build Steps

These are the concrete implementation steps for Phase 1, in build order.

### Step 1: Project Setup
*   Create Python virtual environment.
*   Install dependencies: `google-antigravity`, `mcp`, `beautifulsoup4`, `pyyaml`, `httpx`.
*   Create `config/settings.yaml` with defaults.
*   Create stub prompt templates in `config/prompts/`.

### Step 2: Core Infrastructure
*   Implement `claim_store.py` (JSON read/write with schema validation).
*   Implement `run_logger.py` (accumulates per-stage metrics, writes `run_log.json`, and prints the CLI summary).
*   Implement `cache.py` (SHA-256 keyed file cache with timestamps).

### Step 3: Agent Base + Orchestrator
*   Implement `agents/base.py` wrapping the `google-antigravity` SDK. Every agent call returns token counts.
*   Implement `agents/orchestrator.py` (produces the Research Plan JSON).
*   Test: run the Orchestrator on a sample topic, verify the Research Plan JSON is valid and logged.

### Step 4: Retrieval + Proponent/Skeptic
*   Implement `retrieval.py` (Brave Search MCP for queries, Jina Reader for full-text, and snippet fallback).
*   Implement `agents/proponent.py` (uses retrieval to search, extract, and write claims to the Claim Store).
*   Implement `agents/skeptic.py` (uses the same structure for counter-hypothesis queries).
*   Test: run Proponent and Skeptic on a sample Research Plan, verify claims appear in `claims.json`.

### Step 5: Data Verifier + MCP Client
*   Implement `mcp_client.py` (connects to FRED and Yahoo Finance MCP servers, both optional).
*   Implement `agents/data_verifier.py` (reads claims from the Claim Store, queries MCP for quantitative claims, and updates verification status).
*   Test: feed known quantitative claims (correct and incorrect) through the verifier.

### Step 6: Writer + Pipeline Assembly
*   Implement `agents/writer.py` (three sequential calls using separate prompt templates).
*   Implement `pipeline.py` (wires all agents in sequence, tracks the budget, writes the Claim Store after each stage, and calls `run_logger`).
*   Implement `main.py` (the CLI entrypoint with argparse parameters: `--topic`, `--no-cache`, `--budget`).
*   Test: full end-to-end run on a real topic.

### Step 7: Test + Iterate on Prompts
*   Run 3–5 end-to-end research topics.
*   Review outputs and `claims.json` manually.
*   Iterate on prompt templates based on output quality.
*   Review run logs to establish baseline metrics.

---

# Part 2: Future Phases (Data-Driven)

These are not a fixed roadmap. Each item is triggered by specific signals from Phase 1 run data. The order and priority will be determined by what the observability data reveals.

### Coherence Evaluator Agent

*   **Trigger**: After reviewing 5–10 runs, if `claims.json` frequently contains contradictions between Proponent and Skeptic claims that the report presents uncritically.
*   **What to build**: A new agent between Data Verifier and Writer that flags logical contradictions, assigns confidence scores, and marks "open questions."
*   **Signal to watch**: Manually review reports for contradictions that should have been caught.

### Chart & Visualization Generation

*   **Trigger**: When multiple runs produce good quantitative data (FRED time-series, revenue trends) that would clearly benefit from charts.
*   **What to build**: `charts.py`, where the Writer produces matplotlib specs and the pipeline renders PNGs.
*   **Signal to watch**: Count of `quantitative` + `verified` claims per run in `run_log.json`.

### BeautifulSoup Scraper Fallback

*   **Trigger**: If `run_log.json` shows Jina Reader fails for >30% of source URLs across several runs.
*   **What to build**: Add BeautifulSoup direct scraping as a fallback between Jina Reader and the search snippet fallback.
*   **Signal to watch**: `sources_failed / sources_attempted` ratio in `run_log.json`.

### Per-Domain Source Access Configuration

*   **Trigger**: If specific domains consistently fail or succeed, and you want to route them differently.
*   **What to build**: `config/source_access.yaml` with domain → retrieval strategy mappings.
*   **Signal to watch**: Aggregate `inaccessible_sources` across runs to identify patterns.

### Pipeline Resume (`--resume`)

*   **Trigger**: If pipeline crashes become frequent enough that re-running from scratch wastes significant time/tokens.
*   **What to build**: Add `pipeline_state` tracking to `claims.json`, implement `--resume <run-id>` flag.
*   **Signal to watch**: How often runs fail mid-pipeline (visible in `run_log.json` status fields).

### Depth Control (`--depth`)

*   **Trigger**: When you have enough run data to know what "quick" vs. "deep" looks like in terms of source count, token usage, and output length.
*   **What to build**: A `--depth` CLI parameter (quick/standard/deep) that configures source limits, verification thoroughness, and output length targets.
*   **Signal to watch**: Variance in run duration and token usage across different topic complexities.

### Alternative Research Strategies (Non-Thesis Topics)

*   **Trigger**: After several runs, if the Skeptic consistently produces low-quality or forced contrarian claims for exploratory/descriptive topics.
*   **What to build**: Allow the Orchestrator to select a research strategy (thesis-driven, exploratory, descriptive) based on topic type.
*   **Signal to watch**: Review `claims.json` for runs where Skeptic claims feel artificial. Note the topic types.

### Qualitative Claim Corroboration

*   **Trigger**: If >70% of claims across runs are marked `unverifiable` because they're qualitative.
*   **What to build**: Extend the Data Verifier to run corroboration searches for qualitative claims, checking if multiple independent sources make similar assertions.
*   **Signal to watch**: `claims_unverifiable / total_claims` ratio in `run_log.json`.

### SEC EDGAR and Academic Source Integration

*   **Trigger**: When research topics frequently involve public company filings or academic literature that web search alone doesn't surface well.
*   **What to build**: SEC EDGAR MCP integration, Semantic Scholar / arXiv API integration in `retrieval.py`.
*   **Signal to watch**: Manual observation to check if reports are missing important SEC filings or academic papers that you know exist.

---

## Appendix: Changes from v2

| Area | v2 | v3 |
|---|---|---|
| Overall approach | Full system designed upfront across 6 phases | Phase 1 fully specified; future phases data-driven |
| Agents in Phase 1 | 6 (incl. Coherence Evaluator) | 4 + Writer (Coherence Evaluator deferred) |
| Observability | Not addressed | Core feature: `run_log.json`, `run.log`, CLI summary |
| Orchestrator output | Underspecified | Explicit Research Plan JSON schema with capped sub-questions |
| Source retrieval | Multi-level fallback chain per domain | Simple two-step: Jina Reader → search snippet. Log failures. |
| Budget enforcement | Per-agent percentage caps | Global ceiling only. Per-agent usage tracked, not enforced. |
| Directory structure | 16 source files across nested packages | 10 source files, flatter layout |
| Charts | Phase 5 | Deferred (data quality must be proven first) |
| `--resume` | Phase 5 | Deferred (crash frequency must justify the engineering) |
| `source_access.yaml` | Phase 1 | Deferred (hardcoded two-step retrieval until per-domain patterns emerge) |
| Future phases | Fixed 6-phase roadmap | Menu of improvements, each with explicit trigger conditions |
