# Research Plus

Research Plus is a fact-based research engine that uses a multi-agent system to deliver deep, unbiased research dossiers. It connects to Model Context Protocol (MCP) data sources and uses the Antigravity Python SDK for model access.

---

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [Getting Started](#getting-started)
   - [Automated Setup](#automated-setup)
   - [Manual Setup](#manual-setup)
3. [Configuration](#configuration)
   - [Global Settings](#global-settings)
   - [API Keys & Environment Variables](#api-keys--environment-variables)
4. [Running the Research Pipeline](#running-the-research-pipeline)
5. [Running Tests](#running-tests)
6. [Development Philosophy](#development-philosophy)
7. [Key Project Documents](#key-project-documents)
8. [Research Outputs](#research-outputs)

---

## Prerequisites

- **Python**: Version 3.10 or higher.
- **Google Account**: Used by the Antigravity Python SDK for model access. Inference runs entirely on your existing account quota.
- **Data Source API Keys** (Optional but highly recommended):
  - **Brave Search API Key**: For web search queries.
  - **Jina Reader API Key**: For full webpage text content extraction (falls back to search snippets if not provided).
  - **FRED API Key**: For Federal Reserve Economic Data.

---

## Getting Started

You can set up the environment automatically using our setup scripts, or configure it manually.

### Automated Setup

**On Linux/macOS:**
```bash
./setup.sh
```

**On Windows:**
Double-click `setup.bat` or run it in Command Prompt:
```cmd
setup.bat
```

### Manual Setup

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd research-plus
   ```

2. **Create and activate a virtual environment:**
   - **Linux/macOS:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```
   - **Windows (Command Prompt):**
     ```cmd
     python -m venv .venv
     call .venv\Scripts\activate.bat
     ```

3. **Install dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Copy the configuration template:**
   ```bash
   cp config/settings.yaml.example config/settings.yaml
   ```

---

## Configuration

All local configurations are specified in `config/settings.yaml`. This file is excluded from Git to prevent exposing credentials and local-specific paths.

### Global Settings

Open [config/settings.yaml](file:///home/agag/Documents/research-plus/config/settings.yaml) and adjust the parameters:

- **`budget`**:
  - `global_token_limit` (default: `250000`): Maximum tokens allowed for a single research run to prevent runaway costs.
- **`output`**:
  - `directory` (default: `"output"`): The local or absolute directory path where final reports, logs, and claims will be saved. Can also be overridden by setting the `RESEARCH_OUTPUT_DIR` environment variable.
- **`cache`**:
  - `enabled` (default: `true`): Enable or disable local caching of web requests.
  - `directory` (default: `"cache/"`): Where cached requests are stored.

### API Keys & Environment Variables

You can supply credentials by setting the following environment variables or configuring them via your environment:

| Variable Name | Purpose | How to Get |
|---|---|---|
| `BRAVE_API_KEY` | Enable Brave web search | [Brave Search API Portal](https://brave.com/search/api/) |
| `TAVILY_API_KEY` | Enable Tavily web search | [Tavily Search API Portal](https://tavily.com/) |
| `JINA_API_KEY` | Extract full webpage markdown content | [Jina Reader API Portal](https://jina.ai/) (Free tier available) |
| `FRED_API_KEY` | Access Federal Reserve Economic Data | [FRED API Portal](https://fred.stlouisfed.org/legal/api.html) |
| `RESEARCH_OUTPUT_DIR` | Override the default output folder | N/A (Specify folder path) |

---

## Running the Research Pipeline

Make sure your virtual environment is active:
```bash
# Linux/macOS
source .venv/bin/activate
# Windows
call .venv\Scripts\activate.bat
```

### 1. Run a new research query
Provide a topic query:
```bash
python -m src.main --topic "Artificial Intelligence in Healthcare 2026"
```

### 2. Run with constraints/overrides
Set a specific token budget limit:
```bash
python -m src.main --topic "Quantum Computing" --budget 150000
```

Bypass local cache:
```bash
python -m src.main --topic "Latest Federal Reserve Policies" --no-cache
```

### 3. Regenerate marketing outputs from an existing run
If you already completed a research run and want to refine the blog or LinkedIn posts without re-running the entire research retrieval pipeline:
```bash
python -m src.main --rewrite-marketing "output/your-topic-folder/timestamp"
```

### 4. Blog Post Header Image Generation & Review Step
Generate image draft options for review without attaching them to the blog post directly:
```bash
python -m src.main --generate-images "output/your-topic-folder/timestamp"
```

After reviewing the generated image options in the research output folder, attach the approved image option to `blogpost.md`:
```bash
python -m src.main --approve-image "header_option_1.png" --output-dir "output/your-topic-folder/timestamp"
```


---

## Running Tests

To verify everything is working correctly, run the test suite:
```bash
python -m pytest
```

---

## Development Philosophy

This project is built **iteratively**. The approach is:

1.  **Ship the simplest working pipeline first.** Get a basic end-to-end run producing a research report before adding complexity.
2.  **Instrument heavily.** Every run produces structured logs (`run_log.json`) and a human-readable terminal summary showing token usage, source success rates, claim distributions, and timing. This observability is built into Phase 1, not bolted on later.
3.  **Let real data drive decisions.** Features like depth control, advanced fallback chains, chart generation, and pipeline resumption are deferred until run log data shows they're needed. Budget allocation percentages are tracked, not enforced. Real usage patterns will reveal what to constrain.
4.  **All outputs are drafts.** The detailed report, blog post, and LinkedIn post are intended for human review before publishing.

---

## Key Project Documents

*   [AI Agent Guidelines](AGENTS.md): Mandatory workflow guidelines for AI assistants/agents running research tasks in this repo.
*   [Phase 1 Implementation Plan](planning-docs/phase1-plan.md): Detailed specification for Phase 1 code-generation and agent design.
*   [Phase 1 Tasks Checklist](planning-docs/phase1-tasks.md): Step-by-step implementation tasks and dependencies.
*   [Implementation Plan (v3)](planning-docs/draft-plan-v3.md): Current simplified active plan focusing on iterative development, Phase 1 MVP, and diagnostic run logging.
*   [v2 Critique](planning-docs/draft-plan-v2-critique.md): Review of v2 through an iterative development lens, outlining what to build, what to defer, and what to observe.
*   [Implementation Plan (v2)](planning-docs/draft-plan-v2.md): Previous version of the implementation plan.
*   [Implementation Plan (v1)](planning-docs/draft-plan-v1.md): Previous plan version.
*   [v1 Critique](planning-docs/draft-plan-v1-critique.md): Review that drove the v1 → v2 revision.
*   [Initial Draft Plan (v0)](planning-docs/draft-plan-v0.md): Reference design and initial concept.

---

## Research Outputs

The system generates three distinct files in standard formats for each research query under the `output/` directory:

1.  **Detailed Research Report** (`detailed_report.md`): Structured, grounded research dossier with full references, citations, and quantitative data.
2.  **Website Blog Post** (`blogpost.md` or `.html`): Narrative-driven, reader-friendly version optimized for [www.ankur-aggarwal.com](http://www.ankur-aggarwal.com).
3.  **LinkedIn Promotional Post** (`linkedin_post.md`): Highly engaging post designed to capture attention and direct readers to the blog post.

Additionally, raw data is saved in CSV or HTML tables inside the `data/` subdirectory, and any generated charts are saved in the `images/` subdirectory.

Each run also produces:

*   **`claims.json`**: Structured claim store with every extracted fact, its source, verification status, and confidence score.
*   **`run_log.json`**: Per-stage metrics including token usage, timing, source success rates, and claim distributions for post-run analysis.
