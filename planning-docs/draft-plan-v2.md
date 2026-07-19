# Research Plus: Architecture, AI Roles, & MCP Integration (v2)

This document outlines the architecture, design principles, and implementation plan for **Research Plus**, a fact-based research system that delivers deep, unbiased research dossiers using standard file formats. It is a revision of [draft-plan-v1](draft-plan-v1.md) incorporating all issues raised in the [v1 critique](draft-plan-v1-critique.md).

### Design Principles

1. **AI Integration**: Specifying exactly where and how LLMs are used at each step.
2. **Multi-Agent Architecture**: Organizing specialized agents (Orchestrator, Proponent, Skeptic, Data Verifier, Coherence Evaluator, and Writer) to reduce bias and evaluate conflicting data.
3. **MCP Integration**: Leveraging Model Context Protocol (MCP) servers to retrieve macroeconomic indicators, corporate finance metrics, and stock market datasets.
4. **Domain Focus**: Tailoring data sources and validation rubrics for **economics, business, and technology** — where technology includes not only technical topics but also product building, product strategy, and the business of technology.
5. **No Paid API Keys**: Running LLM inference entirely on your existing Google account plan via the Antigravity Python SDK. External data sources (e.g., FRED, Brave Search) may use free-tier API keys, documented in `config/settings.yaml`.
6. **Standard Output Formats**: Exporting reports to portable markdown, HTML, CSV, and image files without proprietary vault dependencies.
7. **Resilient Execution**: Graceful degradation at every pipeline stage, with structured intermediate state for auditability and recoverability.

---

## 1. Multi-Agent Coordination Workflow

Research Plus uses a **multi-agent orchestration loop** to ensure diverse viewpoints are investigated. Agents execute **sequentially** in v1 for simplicity and debuggability.

```mermaid
graph TD
    User([User Prompt]) --> Orchestrator[Lead Research Orchestrator]

    Orchestrator -->|Deconstructs & Delegates| Plan[Research Plan]

    Plan -->|Task 1: Supporting Evidence| PropAgent[Proponent Agent]
    Plan -->|Task 2: Refuting/Alternative Evidence| SkepAgent[Skeptic Agent]

    PropAgent -->|Web Search & Reader APIs| SourcesProp[(Supporting Sources)]
    PropAgent -->|Macro/Finance MCPs| StatsProp[(Data Points)]

    SkepAgent -->|Counter-Search & Academic APIs| SourcesSkep[(Refuting Sources)]
    SkepAgent -->|Macro/Finance MCPs| StatsSkep[(Data Points)]

    SourcesProp --> ClaimStore[(Claim Store — JSON)]
    StatsProp --> ClaimStore
    SourcesSkep --> ClaimStore
    StatsSkep --> ClaimStore

    ClaimStore --> DataVerifier[Data Verifier Agent]
    DataVerifier -->|Independent MCP Queries| MCPCheck[(FRED / YFinance Validation)]
    MCPCheck --> VerifiedStore[(Verified Claim Store)]

    VerifiedStore --> CoherenceEval[Coherence Evaluator Agent]
    CoherenceEval -->|Resolved Claims & Flagged Conflicts| SynthesisAgent[Synthesis & Writer Agent]

    SynthesisAgent -->|Generate Outputs| Outputs[Output Directory]
    Outputs --> DetailedReport[a. Detailed Research Report]
    Outputs --> BlogPost[b. Personal Blog Post]
    Outputs --> LinkedInPost[c. LinkedIn Post]
    Outputs --> Charts[d. Charts & Visualizations]
```

### Specialized Agent Roles

1.  **Lead Research Orchestrator (Orchestrator Agent)**:
    *   **Role**: Deconstructs the research topic into core hypotheses and sub-questions. Manages the token budget and decides when to pause for user approval.
    *   **AI Function**: Formulates search scopes, coordinates worker agents, enforces the token budget (see §3), and monitors pipeline health.
2.  **Proponent Researcher (Worker Agent)**:
    *   **Role**: Gathers evidence supporting the main trend, policy effectiveness, or company growth narrative.
    *   **AI Function**: Generates targeted, positive search queries, reads raw text/PDFs via reader APIs, and extracts structured claims (see §4) validating the core hypothesis.
3.  **Skeptic / Opponent Researcher (Worker Agent)**:
    *   **Role**: Specifically seeks out downside risks, contrary data, market skepticism, and alternative explanations.
    *   **AI Function**: Formulates "anti-hypothesis" queries (e.g., searching for "limitations", "unintended consequences", or "bear case") to combat confirmation bias. Outputs structured claims.
4.  **Data Verifier (Verifier Agent)**:
    *   **Role**: Takes quantitative claims from the Claim Store and independently checks them against authoritative MCP data sources (FRED, Yahoo Finance).
    *   **AI Function**: Queries MCP servers directly to verify specific numbers (e.g., "Is unemployment really 3.8%?"). Tags each claim as `verified`, `corrected`, `unverifiable`, or `contradicted`. Attaches the authoritative value when a correction is needed.
5.  **Coherence Evaluator (Evaluator Agent)**:
    *   **Role**: Reviews the full set of verified claims for logical consistency, semantic contradictions, and narrative coherence.
    *   **AI Function**: Detects when the Proponent and Skeptic present irreconcilable evidence. Flags contradictions for the Writer to present as "open questions" rather than silently picking a side. Assigns confidence scores to claim clusters.
6.  **Synthesis & Writer (Output Agent)**:
    *   **Role**: Builds all three output deliverables plus charts.
    *   **AI Function**: Compiles the report using only grounded claims from the Verified Claim Store, inserting numbered footnote citations. Generates the blog post and LinkedIn post with appropriate tone for each format. Produces matplotlib chart specifications for quantitative data.

---

## 2. Using the Antigravity Python SDK for LLM Access

To access the Gemini models through your existing Google subscription, we will use the `google-antigravity` Python SDK. It automatically interfaces with the local Antigravity runtime binary and uses the credentials you authorized when setting up the `agy` CLI.

### Why No Paid API Keys are Needed
*   **Authentication**: The `google-antigravity` SDK communicates with your active Antigravity session. As long as the `agy` CLI is authenticated and working, the SDK works out-of-the-box — no paid LLM API keys required.
*   **Model Routing**: The SDK routes tasks to the default Gemini models provided by your plan (such as Gemini 1.5 Pro and Flash).
*   **Free-Tier Data Keys**: Some MCP data sources (e.g., FRED, Brave Search) require free API keys for access. These are documented in `config/settings.yaml`.
*   **Safety & Sandboxing**: Subagents created in code run in a controlled environment, respecting the capabilities we define (e.g., read-only access to specific folders).

### Code Example: Spawning Subagents in Python

```python
import asyncio
from google.antigravity import Agent, LocalAgentConfig, CapabilitiesConfig

async def query_agent(system_instructions: str, prompt: str) -> str:
    config = LocalAgentConfig(
        system_instructions=system_instructions,
        capabilities=CapabilitiesConfig(
            read_files=True,
            write_files=False,
        )
    )

    async with Agent(config) as agent:
        response = await agent.chat(prompt)
        full_text = ""
        async for token in response:
            full_text += token
        return full_text
```

---

## 3. Token Budget & Cost Control

Each research run operates under a **global token budget** managed by the Orchestrator. When the budget threshold is reached, the system **pauses and prompts the user** to approve continuing (spending more tokens) or stopping with a partial report.

### Budget Allocation Model

| Agent | Estimated Share | Notes |
|---|---|---|
| Orchestrator | ~5% | Planning and coordination overhead |
| Proponent | ~25% | Search, scrape, extract claims |
| Skeptic | ~25% | Counter-search, scrape, extract claims |
| Data Verifier | ~15% | MCP queries + verification prompts |
| Coherence Evaluator | ~10% | Cross-claim analysis |
| Synthesis & Writer | ~20% | Report, blog post, LinkedIn post, charts |

### Budget Enforcement

*   The Orchestrator tracks cumulative token usage across all agent calls.
*   A **warning threshold** (e.g., 80% of budget) triggers a log entry.
*   At **100% of budget**, the pipeline **pauses** and prompts the user with:
    *   Current token usage summary.
    *   What stages remain.
    *   Option to: (a) increase the budget and continue, or (b) stop and generate a partial report from whatever claims have been collected so far.
*   Token counts are logged per-step in the run's JSON state file for post-run analysis.

---

## 4. Structured Claim Data Model

All agents communicate through a shared **Claim Store** — a structured JSON file per research run. This is the contract between every agent in the pipeline.

### Claim Schema

```json
{
  "run_id": "nvidia-ai-strategy-20260716-1530",
  "topic": "NVIDIA's AI chip dominance and competitive threats",
  "created_at": "2026-07-16T15:30:00-05:00",
  "token_usage": {
    "orchestrator": 1200,
    "proponent": 48000,
    "skeptic": 45000,
    "data_verifier": 28000,
    "coherence_evaluator": 18000,
    "writer": 38000,
    "total": 178200
  },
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
      "verification_status": "verified",
      "verifier_note": "Confirmed against SEC 10-Q filing.",
      "authoritative_value": null,
      "confidence_score": 0.95,
      "coherence_flags": []
    },
    {
      "id": "claim-002",
      "text": "AMD's MI300X is closing the performance gap with NVIDIA's H100.",
      "source_url": "https://www.anandtech.com/...",
      "source_title": "AnandTech MI300X Review",
      "source_tier": 2,
      "as_of_date": "2025-03-15",
      "submitted_by": "skeptic",
      "claim_type": "qualitative",
      "verification_status": "unverifiable",
      "verifier_note": "No structured MCP data available to verify benchmark claims.",
      "authoritative_value": null,
      "confidence_score": 0.60,
      "coherence_flags": ["conflicts_with:claim-001-context"]
    }
  ],
  "inaccessible_sources": [
    {
      "url": "https://www.bloomberg.com/...",
      "reason": "paywall",
      "fallback_used": "search_snippet",
      "fallback_content": "Bloomberg reports NVIDIA faces increasing..."
    }
  ]
}
```

### Key Design Decisions

*   **JSON files over SQLite** for v1: simpler, portable, easy to inspect and version-control. One file per run at `output/<topic-id>/<timestamp>/claims.json`.
*   **Schema migration path**: The schema is designed so a future SQLite migration would map each claim to a row, with the run metadata as a parent table.
*   **Audit trail**: Every claim records which agent submitted it, which agent verified it, and what the verification outcome was. This makes it possible to trace any conclusion in the final report back to its source.

---

## 5. Source Retrieval & Scraping Strategy

Web scraping is handled through a **tiered fallback strategy**, not a single monolithic scraper. When primary access fails, the system tries fallback methods before giving up. All failures are logged in the Claim Store's `inaccessible_sources` array and flagged in the final report.

### Source Access Strategy

| Source Type | Primary Method | Fallback 1 | Fallback 2 | Notes |
|---|---|---|---|---|
| Tier 1: SEC filings | SEC EDGAR MCP (structured API) | Direct EDGAR URL fetch | — | Always accessible, public data |
| Tier 1: FRED data | FRED MCP (structured API) | FRED website scrape | — | Free API key required |
| Tier 2: Major news (WSJ, Bloomberg, FT) | Reader API (Jina/Firecrawl) | Search engine snippet | Flag as inaccessible | Paywalled; reader APIs may or may not succeed |
| Tier 2: Reuters, tech press | Reader API | BeautifulSoup direct scrape | Search snippet | Usually accessible |
| Tier 3: Blogs, forums | BeautifulSoup direct scrape | — | — | Rarely blocked |
| Academic: arXiv, Semantic Scholar | API (structured) | Direct PDF fetch | — | Open access |
| Live news/search | Brave Search MCP | Google Search MCP | — | Free-tier key required |

### Source Access Config

Stored in `config/source_access.yaml`:

```yaml
source_strategies:
  - domain: "*.sec.gov"
    primary: "edgar_mcp"
    fallback: ["direct_fetch"]
    tier: 1
  - domain: "*.bloomberg.com"
    primary: "reader_api"
    fallback: ["search_snippet"]
    tier: 2
    notes: "Paywalled — reader API success rate ~40%"
  - domain: "*.wsj.com"
    primary: "reader_api"
    fallback: ["search_snippet"]
    tier: 2
  # ... additional entries

reader_api:
  provider: "jina"  # or "firecrawl"
  # Jina Reader is free for moderate usage

rate_limits:
  default_delay_ms: 1000
  per_domain_overrides:
    "sec.gov": 500
    "fred.stlouisfed.org": 200
```

### Failure Handling

When a source cannot be accessed by any method:
1.  Log the URL, failure reason, and any partial content (e.g., search snippet) in `inaccessible_sources`.
2.  If a search snippet was obtained, include it as a low-confidence claim with `source_tier` downgraded by one level.
3.  The Writer agent includes an **"Inaccessible Sources"** appendix in the detailed report listing what could not be retrieved.

---

## 6. Error Handling & Graceful Degradation

Every agent in the pipeline can fail. The system is designed to produce the best possible output with whatever data it successfully collects, rather than failing entirely.

### Agent-Level Degradation

| Agent | Failure Mode | System Response |
|---|---|---|
| Orchestrator | Cannot decompose topic | Halt — the topic is likely too vague. Prompt user to refine. |
| Proponent | Returns zero claims | Log warning. Skeptic results alone feed into verification. Report notes "limited supporting evidence found." |
| Skeptic | Returns zero claims | Log warning. Proponent results alone feed into verification. Report notes "no significant counter-evidence identified." |
| Data Verifier | MCP server unreachable | Mark affected claims as `unverifiable` instead of `verified`. Continue pipeline. Report notes which data sources were unavailable. |
| Coherence Evaluator | Cannot reconcile contradictions | Flag contradictions as "open questions" and pass both sides to the Writer. |
| Writer | Insufficient verified claims | Generate a shorter report with explicit "gaps in coverage" sections. Never fabricate content to fill gaps. |

### Pipeline-Level Recovery

*   The Claim Store JSON is written to disk after each agent completes. If the pipeline crashes mid-run, the next invocation can detect the partial state and resume from the last completed stage.
*   The CLI provides a `--resume <run-id>` flag to re-enter the pipeline at the appropriate stage.

---

## 7. MCP (Model Context Protocol) Server Integration

MCP servers provide structured, real-time tool interfaces to access external data. The Python engine connects as an **MCP Client** to fetch external data and feed it directly into the agents. Critically, the **Data Verifier agent also has independent MCP access** to validate claims submitted by the Proponent and Skeptic.

```
+-----------------------------------------------------------------------+
|                     Research Plus Python CLI                           |
|                                                                       |
|  +-----------------+                           +------------------+   |
|  |   MCP Client    |---[JSON-RPC tool call]----|  FRED MCP        |   |
|  |                 |                           +------------------+   |
|  |                 |---[JSON-RPC tool call]----|  YFinance MCP    |   |
|  |                 |                           +------------------+   |
|  |                 |---[JSON-RPC tool call]----|  SEC EDGAR MCP   |   |
|  |                 |                           +------------------+   |
|  |                 |---[JSON-RPC tool call]----|  Brave Search MCP|   |
|  +-----------------+                           +------------------+   |
|        |         |                                                    |
|        |         +---> Data Verifier (independent verification)       |
|        v                                                              |
|  +------------------------------------------------------------------+ |
|  |             google-antigravity Agents                             | |
|  |  (Orchestrator, Proponent, Skeptic, Coherence Eval, Writer)       | |
|  +------------------------------------------------------------------+ |
+-----------------------------------------------------------------------+
```

### Target MCP Servers for Economics & Business

1.  **FRED (Federal Reserve Economic Data) MCP**:
    *   *Data retrieved*: Interest Rates (Federal Funds Rate), GDP Growth, Inflation (CPI/PCE), unemployment rates.
    *   *Used by*: Proponent, Skeptic, **Data Verifier**.
    *   *Key required*: Free-tier API key.
2.  **Yahoo Finance / Alpha Vantage MCP**:
    *   *Data retrieved*: Financial multiples (P/E, EV/EBITDA), income statements, balance sheets, and stock price history.
    *   *Used by*: Proponent, Skeptic, **Data Verifier**.
3.  **SEC EDGAR / SEC Filings MCP**:
    *   *Data retrieved*: Form 10-K, 10-Q, and 8-K filings for public companies.
    *   *Used by*: Proponent, Skeptic.
4.  **Brave Search / Google Search MCP**:
    *   *Data retrieved*: Live news, tech industry articles, press releases.
    *   *Used by*: Proponent, Skeptic.
    *   *Key required*: Free-tier API key.

---

## 8. Specialized Focus: Economics, Business, and Tech

The system's primary research domains are economics, business, and technology. **"Tech" is defined broadly**: it encompasses not only technical topics (e.g., chip architectures, AI model benchmarks) but also technology product building, product management, product strategy, go-to-market analysis, and the business dynamics of technology companies. This reflects the perspective of a product manager at a technology company whose interests span the full stack from engineering fundamentals to market positioning.

To maximize accuracy in these domains, the agents will utilize specific guidelines:

*   **Quantitative Grounding**: If a source mentions "rapid revenue growth", the extraction agent will seek the exact numerical percentage (e.g., "revenue grew by 24% year-over-year in Q3 2025").
*   **Time-Stamp Tracking**: Macroeconomic data and tech valuations shift rapidly. Every fact is strictly tagged with its `as_of_date` to prevent stale comparisons.
*   **Trust Tiering Rubric**:
    *   *Tier 1 (High)*: SEC filings, FRED (Federal Reserve), IMF, World Bank, peer-reviewed economics journals.
    *   *Tier 2 (Medium)*: Financial Times, Bloomberg, Reuters, Wall Street Journal, reputable tech newsletters (e.g., Stratechery), equity research reports.
    *   *Tier 3 (Low)*: Generic blog posts, tech forums (Hacker News), social media threads, press releases.

---

## 9. Output Specification

All three outputs are generated for every research run. Each is a distinct writing task with its own system prompt and tone.

### 9a. Detailed Research Report (`detailed_report.md`)

*   **Format**: Long-form markdown with structured sections.
*   **Citation style**: Numbered footnotes at the bottom of the document (academic style). Example: `...grew by 122% year-over-year[1]...` with `[1]: NVIDIA Q1 FY2026 Earnings Release, https://...` at the bottom.
*   **Required sections**: Executive Summary, Background, Supporting Evidence, Counter-Evidence & Risks, Data Verification Summary, Open Questions, Conclusion, References, Inaccessible Sources Appendix.
*   **Charts**: Embedded as image references (`![Chart Title](images/chart_name.png)`). Generated via matplotlib from quantitative Claim Store data when the data supports visualization (e.g., time-series from FRED, revenue trends).

### 9b. Blog Post (`blogpost.md`)

*   **Format**: Narrative-driven markdown optimized for [www.ankur-aggarwal.com](http://www.ankur-aggarwal.com).
*   **Tone**: Conversational but informed. First-person perspective. Accessible to a general audience.
*   **Citation style**: Inline hyperlinks to sources within the text.
*   **Length**: 1,000–2,500 words.

### 9c. LinkedIn Post (`linkedin_post.md`)

*   **Format**: Plain text optimized for LinkedIn's feed algorithm.
*   **Tone**: Professional, engaging, hook-driven opening line.
*   **Length**: 150–300 words. Includes a call-to-action linking to the blog post.

### 9d. Charts & Visualizations (`images/`)

*   Generated by the Writer agent producing matplotlib Python code, which the pipeline executes to render PNG files.
*   Only generated when the Claim Store contains structured quantitative data that naturally lends itself to visualization (e.g., FRED time-series, company revenue trends, market comparisons).
*   Chart generation is opportunistic, not forced — if there's no good data for a chart, none is produced.

---

## 10. Caching Strategy

To reduce cost and latency on repeated or related research topics, the system caches scraped content and API results.

### What is Cached

| Data Type | Cache Location | Cache Key |
|---|---|---|
| Web page content (scraped/reader API) | `cache/web/<url-hash>.json` | SHA-256 of normalized URL |
| MCP query results (FRED, YFinance) | `cache/mcp/<server>/<query-hash>.json` | SHA-256 of query parameters |
| Search results (Brave/Google) | `cache/search/<query-hash>.json` | SHA-256 of search query string |

### Cache Behavior

*   **Default expiry**: No automatic expiry. Cached data is reused on subsequent runs for the same or related topics.
*   **Manual invalidation**: The CLI provides a `--no-cache` flag to bypass the cache and fetch fresh data for a specific run. A `--clear-cache` flag wipes the entire cache directory.
*   **Cache metadata**: Each cached entry stores the retrieval timestamp so the user can assess freshness.

---

## 11. Output Versioning

Re-running a research topic creates a **new timestamped subdirectory** rather than overwriting previous results.

```
output/
├── nvidia-ai-strategy/
│   ├── 2026-07-16_1530/
│   │   ├── claims.json
│   │   ├── detailed_report.md
│   │   ├── blogpost.md
│   │   ├── linkedin_post.md
│   │   ├── data/
│   │   └── images/
│   └── 2026-07-20_0900/
│       ├── claims.json
│       ├── detailed_report.md
│       └── ...
└── fed-rate-impact-housing/
    └── 2026-07-18_1100/
        └── ...
```

This preserves a history of how research evolves over time and allows comparison between runs.

---

## 12. Prompt Templates

Agent behavior is driven by system prompt templates stored in `config/prompts/`, not hardcoded in Python. This allows iterating on prompt quality without changing code.

```
config/
├── settings.yaml           # Global settings, API keys, budget defaults
├── source_access.yaml      # Source retrieval strategies (§5)
└── prompts/
    ├── orchestrator.md      # Orchestrator system prompt
    ├── proponent.md         # Proponent system prompt
    ├── skeptic.md           # Skeptic system prompt
    ├── data_verifier.md     # Data Verifier system prompt
    ├── coherence_eval.md    # Coherence Evaluator system prompt
    ├── writer_report.md     # Writer: detailed report system prompt
    ├── writer_blog.md       # Writer: blog post system prompt
    └── writer_linkedin.md   # Writer: LinkedIn post system prompt
```

---

## 13. Directory Structure of the Engine

```
research-plus/
├── planning-docs/           # Project documentation and plans
│   ├── draft-plan-v0.md
│   ├── draft-plan-v1.md
│   ├── draft-plan-v1-critique.md
│   └── draft-plan-v2.md     # This document
├── config/
│   ├── settings.yaml        # Global settings, free-tier API keys, token budget
│   ├── source_access.yaml   # Per-domain source retrieval strategies
│   └── prompts/             # Agent system prompt templates (see §12)
├── src/
│   ├── __init__.py
│   ├── main.py              # CLI entrypoint (argparse)
│   ├── orchestrator.py      # Orchestration loop, budget enforcement, pipeline control
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base.py          # Base agent class (wraps google-antigravity SDK)
│   │   ├── proponent.py     # Proponent researcher agent
│   │   ├── skeptic.py       # Skeptic researcher agent
│   │   ├── data_verifier.py # Data Verifier agent (independent MCP access)
│   │   ├── coherence.py     # Coherence Evaluator agent
│   │   └── writer.py        # Synthesis & Writer agent (report, blog, LinkedIn)
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── web.py           # Search API integration (Brave, Google)
│   │   ├── academic.py      # Semantic Scholar, arXiv
│   │   ├── reader.py        # Reader API wrapper (Jina/Firecrawl)
│   │   └── scraper.py       # Direct BeautifulSoup scraper (fallback)
│   ├── mcp_client.py        # MCP client connector (FRED, YFinance, EDGAR, Search)
│   ├── claim_store.py       # Claim Store read/write operations and schema validation
│   ├── cache.py             # Caching layer for web content, MCP results, search results
│   ├── budget.py            # Token budget tracking and enforcement
│   └── charts.py            # Matplotlib chart generation from claim data
├── output/                  # Generated output files (timestamped subdirectories)
├── cache/                   # Cached web content, MCP results, search results
├── tests/
│   ├── test_claim_store.py  # Claim schema validation tests
│   ├── test_budget.py       # Token budget enforcement tests
│   ├── test_cache.py        # Cache read/write/expiry tests
│   └── test_retrieval.py    # Source retrieval mock tests
├── requirements.txt
└── README.md
```

---

## 14. Implementation Phases

### Phase 1: Foundation (Environment, Config, Data Model)
*   Set up the Python virtual environment and install dependencies (`google-antigravity`, `mcp`, `matplotlib`, `beautifulsoup4`, `pyyaml`).
*   Define the Claim Store JSON schema and implement `claim_store.py` with read/write/validation.
*   Create `config/settings.yaml` with token budget defaults and free-tier API key placeholders.
*   Create `config/source_access.yaml` with initial domain-to-strategy mappings.
*   Implement `budget.py` for token tracking.
*   Implement `cache.py` for caching layer.

### Phase 2: Agent Scaffold & Orchestration
*   Write `agents/base.py` wrapping the `google-antigravity` SDK.
*   Implement `orchestrator.py` with the sequential pipeline loop: Plan → Proponent → Skeptic → Data Verifier → Coherence Evaluator → Writer.
*   Implement budget enforcement and the user-pause mechanism at budget threshold.
*   Create prompt template stubs in `config/prompts/`.

### Phase 3: Source Retrieval & MCP Client
*   Build `mcp_client.py` to connect to FRED, Yahoo Finance, SEC EDGAR, and Brave Search MCP servers.
*   Build `retrieval/web.py` (search APIs), `retrieval/reader.py` (Jina/Firecrawl), and `retrieval/scraper.py` (BeautifulSoup fallback).
*   Implement the tiered fallback strategy from `source_access.yaml`.
*   Wire retrieval into the Proponent and Skeptic agents.

### Phase 4: Verification Pipeline
*   Implement `agents/data_verifier.py` with independent MCP access for quantitative claim verification.
*   Implement `agents/coherence.py` for cross-claim logical analysis.
*   Test verification with known-good and known-bad claims.

### Phase 5: Output Writer & Charts
*   Implement `agents/writer.py` with three distinct sub-routines (report, blog, LinkedIn), each loading its own prompt template.
*   Implement numbered footnote citation generation for the report.
*   Implement `charts.py` for matplotlib chart generation from structured Claim Store data.
*   Build the `--resume` CLI flag for pipeline recovery.

### Phase 6: Testing & Validation
*   Write unit tests for Claim Store, budget enforcement, cache, and retrieval mocking.
*   Run end-to-end test reports on 2–3 specific topics (e.g., "Federal Reserve rate policy impact on housing", "NVIDIA AI chip market share", "Impact of EU AI Act on tech companies").
*   Validate output quality: citation accuracy, chart correctness, tone consistency across formats.
*   Iterate on prompt templates based on output quality.

---

## Appendix: Changes from v1

| Area | v1 | v2 |
|---|---|---|
| Fact Checker | Single monolithic agent | Split into Data Verifier + Coherence Evaluator |
| Data model | Implicit (text blobs between agents) | Explicit Claim Store JSON schema |
| Token budget | Mentioned but undesigned | Full budget allocation model with user-pause at limit |
| Scraping | Single `scraper.py` | Tiered fallback strategy with `source_access.yaml` config |
| Error handling | Not addressed | Per-agent degradation table + pipeline-level resume |
| Output citation | Unspecified | Numbered footnotes (academic style) |
| Charts | Directory existed but no generation plan | Matplotlib generation from structured claim data |
| Caching | Not addressed | Full caching layer with `--no-cache` override |
| Output versioning | Implicit overwrite | Timestamped subdirectories |
| Prompt management | Hardcoded | External template files in `config/prompts/` |
| Agent concurrency | Not addressed | Sequential for v1 (explicit decision for debuggability) |
| API keys | "No External API Keys" (inaccurate) | "No Paid API Keys" with free-tier keys documented |
