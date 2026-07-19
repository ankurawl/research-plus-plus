/# Research Plus: Phase 1 Implementation Plan

This document details the architecture, schemas, and agent behaviors for Phase 1 of Research Plus. It serves as the specification for code-generation models to implement the codebase.

---

## 1. System Architecture and Flow

Phase 1 implements a sequential, single-threaded pipeline consisting of four research/verification agents and one writer agent. There is no parallel agent execution. The pipeline saves state to disk after each stage.

### Sequential Processing Flow
1. **User input**: A topic string is passed to the CLI.
2. **Orchestrator**: Generates a research plan JSON, defining the thesis, scope, and up to five sub-questions.
3. **Proponent**: Generates web queries, performs Brave searches, retrieves full text via the Jina Reader API, extracts supporting claims, and writes them to the claim store.
4. **Skeptic**: Generates counter-hypothesis queries, searches, retrieves text, extracts counter-claims, and appends them to the claim store.
5. **Data Verifier**: Iterates over all quantitative claims, queries the FRED and Yahoo Finance MCP servers, verifies the claims, updates their verification status, and saves changes.
6. **Writer**: Runs three sequential LLM calls to generate the detailed research report, website blog post, and LinkedIn promotional post using only verified and qualified claims.

```
[User Input] 
     │
     ▼
[Orchestrator] ──(Research Plan JSON)
     │
     ▼
[Proponent] ──(Extracts Supporting Claims)──► [claims.json]
     │                                            ▲
     ▼                                            │
[Skeptic] ──(Extracts Counter-Claims)─────────────┤
     │                                            │
     ▼                                            │
[Data Verifier] ──(Queries FRED/Yahoo MCP)────────┤
     │                                            │
     ▼                                            ▼
[Writer] ◄────────────────────────────────────────┘
     ├──► detailed_report.md
     ├──► blogpost.md
     └──► linkedin_post.md
```

---

## 2. Directory Structure

The project uses the following directory layout:

```
research-plus/
├── planning-docs/           # Planning and task documents
│   ├── draft-plan-v3.md
│   ├── phase1-plan.md       # This file
│   └── phase1-tasks.md      # Tasks checklist
├── config/
│   ├── settings.yaml        # Configuration parameters
│   └── prompts/             # Agent prompt templates
│       ├── orchestrator.md
│       ├── proponent.md
│       ├── skeptic.md
│       ├── data_verifier.md
│       ├── writer_report.md
│       ├── writer_blog.md
│       └── writer_linkedin.md
├── src/
│   ├── __init__.py
│   ├── main.py              # CLI entry point
│   ├── pipeline.py          # Pipeline runner and budget manager
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base.py          # Base agent class using google-antigravity SDK
│   │   ├── orchestrator.py  # Orchestrator agent class
│   │   ├── proponent.py     # Proponent agent class
│   │   ├── skeptic.py       # Skeptic agent class
│   │   ├── data_verifier.py # Data Verifier agent class
│   │   └── writer.py        # Writer agent class
│   ├── retrieval.py         # Brave Search and Jina Reader retriever
│   ├── mcp_client.py        # Model Context Protocol client
│   ├── claim_store.py       # Claim storage manager
│   ├── run_logger.py        # Observability and run metrics logging
│   └── cache.py             # File system cache for web and MCP results
├── output/                  # Timestamped output folders
├── cache/                   # Cache storage directory
├── tests/
│   ├── test_claim_store.py
│   └── test_run_logger.py
├── requirements.txt
└── README.md
```

---

## 3. Configuration Schema: settings.yaml

The system uses `config/settings.yaml` to define global parameters:

```yaml
budget:
  global_token_limit: 250000

mcp_servers:
  brave_search:
    enabled: true
    # BRAVE_API_KEY environment variable provides the key
  fred:
    enabled: false
    # FRED_API_KEY environment variable provides the key
  yahoo_finance:
    enabled: false

reader_api:
  provider: "jina"
  # Free tier, no token required for moderate usage

cache:
  enabled: true
  directory: "cache/"
```

---

## 4. Claim Store Schema: claims.json

The Claim Store acts as the data interface between stages. It is a single JSON file written to the run directory after every stage.

```json
{
  "run_id": "nvidia-ai-strategy-20260716-1530",
  "topic": "NVIDIA's AI chip dominance and competitive threats",
  "research_plan": {
    "thesis": "NVIDIA's dominance in AI accelerators is sustainable in the medium term.",
    "sub_questions": [
      "What is NVIDIA's current market share in data center GPUs?",
      "What competitive threats exist from AMD, Intel, and custom silicon?"
    ],
    "scope": "Focus on data center / AI training market. Exclude gaming, consumer GPUs.",
    "proponent_directive": "Find evidence supporting NVIDIA's continued dominance.",
    "skeptic_directive": "Find evidence of competitive threats and market risks."
  },
  "created_at": "2026-07-16T15:30:00-05:00",
  "claims": [
    {
      "id": "claim-001",
      "text": "NVIDIA's data center revenue grew 122% year-over-year in Q1 FY2026.",
      "source_url": "https://investor.nvidia.com/press-release",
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
      "url": "https://www.bloomberg.com/premium-article",
      "reason": "paywall",
      "fallback_used": "search_snippet",
      "snippet": "Bloomberg reports NVIDIA faces increasing raw material constraints."
    }
  ]
}
```

---

## 5. Structured Run Log Schema: run_log.json

The run log tracks performance and execution metrics for analysis:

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
    }
  ],
  "totals": {
    "duration_seconds": 680,
    "total_tokens_in": 32850,
    "total_tokens_out": 9700,
    "total_tokens": 42550,
    "budget_used_pct": 17.0,
    "total_claims": 18,
    "total_sources_attempted": 14,
    "total_sources_succeeded": 9,
    "source_success_rate_pct": 64.2
  },
  "cache_stats": {
    "hits": 3,
    "misses": 11,
    "oldest_hit_age_days": 0
  }
}
```

---

## 6. Agent Technical Specifications

### 6a. Base Agent class (`src/agents/base.py`)
All agents inherit from the `BaseAgent` class. It manages the `google-antigravity` `Agent` context, processes chat generation, and captures token usage metadata.

```python
import asyncio
from google.antigravity import Agent, LocalAgentConfig, CapabilitiesConfig

class BaseAgent:
    def __init__(self, system_instructions: str, write_access: bool = False):
        self.system_instructions = system_instructions
        self.config = LocalAgentConfig(
            system_instructions=system_instructions,
            capabilities=CapabilitiesConfig(
                read_files=True,
                write_files=write_access
            )
        )
        self.last_run_prompt_tokens = 0
        self.last_run_candidate_tokens = 0

    async def generate(self, prompt: str) -> str:
        async with Agent(self.config) as agent:
            response = await agent.chat(prompt)
            full_text = ""
            async for token in response:
                full_text += token
            
            # Extract token metrics from response metadata
            if hasattr(response, "usage_metadata") and response.usage_metadata:
                self.last_run_prompt_tokens = getattr(response.usage_metadata, "prompt_token_count", 0)
                self.last_run_candidate_tokens = getattr(response.usage_metadata, "candidates_token_count", 0)
            
            return full_text
```

### 6b. Orchestrator Agent (`src/agents/orchestrator.py`)
*   **System Instructions File**: `config/prompts/orchestrator.md`
*   **Input**: User's topic string.
*   **Output**: A Research Plan JSON object matching the JSON schema.
*   **Behavior**: Instructs the model to generate a strict JSON output. Decomposes the topic into a thesis, boundaries (scope), up to five sub-questions, and specific directives for the proponent and skeptic.

### 6c. Proponent Agent (`src/agents/proponent.py`)
*   **System Instructions File**: `config/prompts/proponent.md`
*   **Input**: Research Plan JSON (thesis, sub_questions, proponent_directive).
*   **Output**: Extracted claims appended to `claims.json` with status `pending`.
*   **Behavior**:
    1. Generates 3 to 5 targeted search queries.
    2. Runs Brave Search MCP for each query to gather source URLs.
    3. Retrieves full webpage content via `src/retrieval.py` (which queries the Jina Reader API). If retrieval fails, it logs the failure and falls back to Brave Search snippets.
    4. Evaluates the retrieved text against the thesis and sub-questions.
    5. Extracts structured claims that include text, URL, publication date, source tier (Tier 1 to 3), and claim type (quantitative or qualitative).

### 6d. Skeptic Agent (`src/agents/skeptic.py`)
*   **System Instructions File**: `config/prompts/skeptic.md`
*   **Input**: Research Plan JSON (thesis, sub_questions, skeptic_directive).
*   **Output**: Extracted counter-claims appended to `claims.json` with status `pending`.
*   **Behavior**: Operates identically to the Proponent Agent, but generates queries designed to seek contrary evidence, risks, limitations, and anti-thesis support.

### 6e. Data Verifier Agent (`src/agents/data_verifier.py`)
*   **System Instructions File**: `config/prompts/data_verifier.md`
*   **Input**: Current `claims.json` data.
*   **Output**: Updated `claims.json` containing verification statuses and verifier notes.
*   **Behavior**:
    1. Identifies quantitative claims.
    2. Connects to FRED and Yahoo Finance MCP servers (as configured in settings).
    3. Searches for the exact statistical series or financial reports that match the claim.
    4. Updates the claim status using these enum values:
       *   `verified`: The claim is correct when compared to the authoritative source.
       *   `corrected`: The value was incorrect; the verifier supplies the true value in `authoritative_value`.
       *   `unverifiable`: No matching authoritative series is available. (All qualitative claims are marked as `unverifiable` in Phase 1.)
       *   `contradicted`: The authoritative source directly contradicts the claim.

### 6f. Writer Agent (`src/agents/writer.py`)
*   **System Instructions Files**: 
    *   `config/prompts/writer_report.md`
    *   `config/prompts/writer_blog.md`
    *   `config/prompts/writer_linkedin.md`
*   **Input**: Verified `claims.json` content.
*   **Output**: Three distinct draft files written to the output directory:
    *   `detailed_report.md`: Structured markdown report including academic-style numbered footnotes, an executive summary, risks, verified metrics, open questions (contradicted claims), and an appendix listing inaccessible sources.
    *   `blogpost.md`: Narrative, conversational article between 1,000 and 2,500 words with inline hyperlinks.
    *   `linkedin_post.md`: Short, engaging hook-driven post of 150 to 300 words with a call-to-action link pointing to the blog post.
*   **Behavior**: Executes three sequential LLM calls, passing the system instructions for each output format. Enforces strict compliance: the model must write using only the factual content found in the claim store. It must not generate hallucinated facts or fill gaps.

---

## 7. Web Retrieval and Caching

### Web Retrieval (`src/retrieval.py`)
*   Provides a clean retrieval function: `fetch_url(url: str, use_cache: bool = True) -> dict`
*   First checks the local file cache. If cached data is present and valid, it returns the cache file contents.
*   If not cached, it calls Jina Reader: `https://r.jina.ai/{url}` using `httpx`.
*   If Jina Reader returns a status code other than 200 or times out, it falls back to the search snippet provided by the Brave Search tool.
*   Logs failures to `run.log` and records the URL under the `inaccessible_sources` section of the claim store.

### Caching (`src/cache.py`)
*   Saves cache files in a flat structure under `cache/`.
*   File name is the SHA-256 hash of the URL or the query string.
*   Cache entry contains:
    ```json
    {
      "url_or_query": "...",
      "timestamp": "2026-07-17T18:00:00-05:00",
      "content": "..."
    }
    ```
*   Provides a command-line parameter `--no-cache` to bypass cache reads.

---

## 8. Token Budget Enforcement

The pipeline manager in `src/pipeline.py` maintains a running counter of total input and output tokens consumed across all agent calls in the session.
*   The system reads the maximum token ceiling from `settings.yaml` (default: 250,000).
*   During pipeline execution, after each agent call, the system adds the prompt and candidate token counts to the total.
*   If the cumulative token count reaches or exceeds 100% of the ceiling, execution halts.
*   The pipeline prints the current status, listing completed stages, the current token count, and the stages remaining.
*   The system prompts the user in the terminal:
    *   Option 1: Increase the token budget ceiling by a user-specified amount and resume execution.
    *   Option 2: Terminate execution immediately, skip remaining stages, and route the current claim store directly to the Writer agent to synthesize a partial report using the gathered claims.

---

## 9. Observability and Human Diagnostics

Each pipeline run writes logs and reports to a timestamped folder: `output/{topic-slug}/{YYYY-MM-DD_HHMM}/`

1. **`run.log`**: A human-readable text file managed by the Python logging module. All events use standard logging levels. The layout uses JSON formatting per line to ensure clear programmatic parsing:
   ```json
   {"timestamp": "2026-07-17T18:15:30-05:00", "level": "INFO", "agent": "proponent", "message": "Executing Brave Search query: NVIDIA market share data center GPU"}
   ```
2. **`run_log.json`**: A structured file containing stage durations, token counts, retrieval counts, cache hit metrics, and verification totals.
3. **CLI Summary**: Printed directly to the terminal when the execution finishes, showing execution duration, tokens consumed, budget percentage, and count of claims sorted by verification status.

---

## 10. Error Handling and Degradation Policies

The pipeline degrades gracefully:

*   **Orchestrator failure**: If the orchestrator fails to generate a valid Research Plan JSON, the pipeline halts immediately. The user receives a request to refine the input query.
*   **Proponent or Skeptic failure**: If an extraction agent returns zero claims, a warning is logged. The pipeline continues, passing the empty list to the next stage.
*   **Data Verifier failure**: If the FRED or Yahoo Finance MCP servers are down, quantitative claims are flagged as `unverifiable`. A warning is logged, and the execution proceeds.
*   **Writer failure**: If claims are scarce, the writer outputs a shorter report outlining the coverage gaps. It must not generate placeholder data.
