# Research Plus: Multi-Agent Architecture, AI Roles, & MCP Integration

This document outlines the architecture, design principles, and implementation plan for **Research Plus**, a fact-based research system designed to deliver deep, unbiased research dossiers inside an Obsidian vault.

It addresses:
1. **AI Integration**: Specifying exactly where and how LLMs are used at each step.
2. **Multi-Agent Architecture**: Organizing specialized agents (Orchestrator, Proponent, Skeptic, and Fact-Checker) to reduce bias and evaluate conflicting data.
3. **MCP Integration**: Leveraging Model Context Protocol (MCP) servers to retrieve macroeconomic indicators, corporate finance metrics, and stock market datasets.
4. **Domain Focus**: Tailoring data sources and validation rubrics for **economics, business, and technology**.
5. **No Paid API Keys**: Running LLM inference entirely on your existing Google account plan via the Antigravity Python SDK. External data sources (e.g., FRED, Brave Search) may use free-tier API keys.

---

## 1. Multi-Agent Coordination Workflow

Rather than executing a single linear script, Research Plus uses a **multi-agent orchestration loop** to ensure diverse viewpoints are investigated.

```mermaid
graph TD
    User([User Prompt]) --> Orchestrator[Lead Research Orchestrator]
    
    Orchestrator -->|Deconstructs & Delegates| Plan[Research Plan]
    
    Plan -->|Task 1: Supporting Evidence| PropAgent[Proponent Agent]
    Plan -->|Task 2: Refuting/Alternative Evidence| SkepAgent[Skeptic Agent]
    
    PropAgent -->|Web Search & PDF Scrapers| SourcesProp[(Supporting Sources)]
    PropAgent -->|Macro/Finance MCPs| StatsProp[(Data Points)]
    
    SkepAgent -->|Counter-Search & Academic APIs| SourcesSkep[(Refuting Sources)]
    SkepAgent -->|Macro/Finance MCPs| StatsSkep[(Data Points)]
    
    SourcesProp --> FactChecker[Consensus Evaluator & Fact Checker]
    StatsProp --> FactChecker
    SourcesSkep --> FactChecker
    StatsSkep --> FactChecker
    
    FactChecker -->|Verified Claims & Conflicts| SynthesisAgent[Synthesis & Writer Agent]
    
    SynthesisAgent -->|Obsidian Wiki-linked Files| Obsidian[Obsidian Vault]
```

### Specialized Agent Roles
1.  **Lead Research Orchestrator (Orchestrator Agent)**:
    *   **Role**: Deconstructs the research topic into core hypotheses and sub-questions.
    *   **AI Function**: Formulates search scopes, coordinates worker agents, and monitors budget/tokens.
2.  **Proponent Researcher (Worker Agent)**:
    *   **Role**: Gathers evidence supporting the main trend, policy effectiveness, or company growth narrative.
    *   **AI Function**: Generates targeted, positive search queries, reads raw text/PDFs, and extracts claims validating the core hypothesis.
3.  **Skeptic / Opponent Researcher (Worker Agent)**:
    *   **Role**: Specifically seeks out downside risks, contrary data, market skepticism, and alternative explanations.
    *   **AI Function**: Formulates "anti-hypothesis" queries (e.g., searching for "limitations", "unintended consequences", or "bear case") to combat confirmation bias.
4.  **Consensus Evaluator & Fact Checker (Verifier Agent)**:
    *   **Role**: Cross-references claims, matches data points, and grades source reliability.
    *   **AI Function**: Highlights overlapping evidence, detects numeric or semantic contradictions, and assigns reliability scores using an economics-focused rubric.
5.  **Synthesis & Writer (Output Agent)**:
    *   **Role**: Builds the final Obsidian report and links individual pages.
    *   **AI Function**: Compiles the report using only grounded claims from the database, inserting inline citations.

---

## 2. Using the Antigravity Python SDK for LLM Access

To access the Gemini models through your existing Google subscription, we will use the `google-antigravity` Python SDK. It automatically interfaces with the local Antigravity runtime binary and uses the credentials you authorized when setting up the `agy` CLI. 

### Why No Paid API Keys are Needed
*   **Authentication**: The `google-antigravity` SDK communicates with your active Antigravity session. As long as the `agy` CLI is authenticated and working, the SDK works out-of-the-box — no paid LLM API keys required.
*   **Model Routing**: The SDK routes tasks to the default Gemini models provided by your plan (such as Gemini 1.5 Pro and Flash).
*   **Free-Tier Data Keys**: Some MCP data sources (e.g., FRED, Brave Search) require free API keys for access. These are documented in `config/settings.yaml`.
*   **Safety & Sandboxing**: Subagents created in code run in a controlled environment, respecting the capabilities we define (e.g., read-only access to specific folders).

### Code Example: Spawning Subagents in Python

Here is how we will initialize the Proponent, Skeptic, and Fact-Checking agents programmatically:

```python
import asyncio
from google.antigravity import Agent, LocalAgentConfig, CapabilitiesConfig

async def query_agent(system_instructions: str, prompt: str) -> str:
    # Spawn an agent using your local Gemini plan's model
    config = LocalAgentConfig(
        system_instructions=system_instructions,
        capabilities=CapabilitiesConfig(
            read_files=True,   # Allow it to read references/scraped cache
            write_files=False, # Keep it write-isolated for safety
        )
    )
    
    async with Agent(config) as agent:
        response = await agent.chat(prompt)
        
        # Read the full response string
        full_text = ""
        async for token in response:
            full_text += token
        return full_text
```

---

## 3. MCP (Model Context Protocol) Server Integration

MCP servers provide structured, real-time tool interfaces to access external data. Our Python engine will connect as an **MCP Client** to fetch external data and feed it directly into the agents.

```
+-------------------------------------------------------------+
|                     Research Plus Python CLI                |
|                                                             |
|  +------------------+                    +---------------+  |
|  |   MCP Client     |--[JSON-RPC tool]---|  FRED MCP     |  |
|  |                  |                    +---------------+  |
|  |                  |--[JSON-RPC tool]---|  YFinance MCP |  |
|  +------------------+                    +---------------+  |
|           |                                                 |
|           v (Structured Data Feed)                          |
|  +-------------------------------------------------------+  |
|  |             google-antigravity Agents                 |  |
|  |  (Orchestrator, Proponent, Skeptic, Fact-Checker)     |  |
|  +-------------------------------------------------------+  |
+-------------------------------------------------------------+
```

### Target MCP Servers for Economics & Business
1.  **FRED (Federal Reserve Economic Data) MCP**:
    *   *Data retrieved*: Interest Rates (Federal Funds Rate), GDP Growth, Inflation (CPI/PCE), unemployment rates.
2.  **Yahoo Finance / Alpha Vantage MCP**:
    *   *Data retrieved*: Financial multiples (P/E, EV/EBITDA), income statements, balance sheets, and stock price history.
3.  **SEC EDGAR / SEC Filings MCP**:
    *   *Data retrieved*: Form 10-K, 10-Q, and 8-K filings for public companies.
4.  **Brave Search / Google Search MCP**:
    *   *Data retrieved*: Live news, tech industry articles, press releases.

---

## 4. Specialized Focus: Economics, Business, and Tech

To maximize accuracy in these domains, the agents will utilize specific guidelines:

*   **Quantitative Grounding**: If a source mentions "rapid revenue growth", the extraction agent will seek the exact numerical percentage (e.g., "revenue grew by 24% year-over-year in Q3 2025").
*   **Time-Stamp Tracking**: Macroeconomic data and tech valuations shift rapidly. Every fact is strictly tagged with its "As of Date" to prevent stale comparisons (e.g., comparing 2023 inflation rates directly with 2026 valuations).
*   **Trust Tiering Rubric**:
    *   *Tier 1 (High)*: SEC filings, FRED (Federal Reserve), IMF, World Bank, peer-reviewed economics journals.
    *   *Tier 2 (Medium)*: Financial times, Bloomberg, Reuters, Wall Street Journal, reputable tech newsletters (e.g., Stratechery), equity research reports.
    *   *Tier 3 (Low)*: Generic blog posts, tech forums (Hacker News), social media threads, press releases.

---

## 5. Directory Structure of the Engine

The Python project will be set up in the workspace directory `/home/agag/Documents/Obsidian Vault/Projects/research-plus`. 

The `Project Documents` folder holds files that should not be overwritten or modified by the code generation scripts.

```
research-plus/
├── Project Documents/   # Local project documentation (this file, planning docs, notes)
│   └── Research_Plus_Implementation_Plan.md
├── config/              # Configuration (API keys, prompt templates, site trust lists)
│   └── settings.yaml
├── src/
│   ├── __init__.py
│   ├── main.py          # Command line entrypoint (CLI)
│   ├── planner.py       # Decomposes queries and drafts research plans
│   ├── search/          # Retrieval modules
│   │   ├── __init__.py
│   │   ├── web.py       # Google Search, Serper, or Tavily integration
│   │   ├── academic.py  # Semantic Scholar, arXiv, PubMed
│   │   └── reference.py # Wikipedia/Wikidata
│   ├── scraper.py       # BeautifulSoup/Playwright/Reader API web scraper
│   ├── extractor.py     # Structured claim and fact extraction
│   ├── validator.py     # Cross-referencing, verification, and conflict checking
│   └── writer.py        # Generates Obsidian vault folder structure and files
├── tests/               # Unit and integration tests
├── requirements.txt     # Dependencies
└── README.md            # Setup and usage guide
```

---

## 6. Implementation Phases

*   **Phase 1: Environment & Config**: Set up the Python virtual environment and dependencies. Install the `google-antigravity` and `mcp` client libraries.
*   **Phase 2: Lead Orchestrator & Multi-Agent Agent Scaffold**: Write the Agent class and the orchestration pipeline that spawns the Orchestrator, Proponent, and Skeptic roles using `google-antigravity`.
*   **Phase 3: MCP Client Connector**: Build the Python MCP client to connect to local or public MCP servers, querying FRED, Yahoo Finance, and Search.
*   **Phase 4: Structured Extractor & Validator**: Build the prompt pipelines for atomic claim extraction and consensus evaluation (detecting contradictions) using LLM calls.
*   **Phase 5: Obsidian Writer**: Code the output generator to construct the wiki-linked vault structure.
*   **Phase 6: CLI & Validation**: Run test reports on specific business/macro topics and verify the results.
