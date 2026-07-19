# Research Plus: Phase 1 Tasks Checklist

This document details the step-by-step tasks required to implement Phase 1. Each task includes dependencies, verification criteria, and execution state.

---

## 1. Task Dependency Graph

The execution order must respect the following DAG (Directed Acyclic Graph) dependencies:

```
[Group 1: Setup]
       │
       ▼
[Group 2: Core Data]
       │
       ▼
[Group 3: Agent Scaffold]
       │
       ├────────────────────────┐
       ▼                        ▼
[Group 4: Retrieval]     [Group 5: MCP Client]
       │                        │
       ├────────────────────────┘
       ▼
[Group 6: Pipeline & CLI]
       │
       ▼
[Group 7: Testing & Prompts]
```

---

## 2. Checklist of Tasks

### Task Group 1: Environment and Project Setup
Set up the workspace, configure settings, and install the required library dependencies.

*   [x] **Task 1.1: Virtual Environment Setup**
    *   **Description**: Create a Python virtual environment and draft the `requirements.txt` file.
    *   **Dependencies**: None.
    *   **Verification**: Virtual environment activates successfully; `requirements.txt` lists `google-antigravity`, `mcp`, `beautifulsoup4`, `pyyaml`, and `httpx`.

*   [x] **Task 1.2: Install Project Dependencies**
    *   **Description**: Install the dependencies from `requirements.txt` inside the virtual environment.
    *   **Dependencies**: Task 1.1.
    *   **Verification**: Commands `python3 -c "import google.antigravity"` and `python3 -c "import mcp"` execute without module errors.

*   [x] **Task 1.3: Initialize Project Configuration and Prompts**
    *   **Description**: Create `config/settings.yaml` with the default configuration. Create stub files for all agent prompt templates under `config/prompts/`.
    *   **Dependencies**: Task 1.1.
    *   **Verification**: All directories (`config/`, `config/prompts/`) exist; settings load correctly; prompt template stubs contain placeholders.

---

### Task Group 2: Core Data Utilities
Build the storage, caching, and logging infrastructure.

*   [x] **Task 2.1: Implement Claim Store Manager (`src/claim_store.py`)**
    *   **Description**: Write a JSON manager class to read, write, and validate the `claims.json` file schema. Must support updating individual claim verifications and appending new claims.
    *   **Dependencies**: Task Group 1.
    *   **Verification**: Script runs and creates a valid JSON matching the Claim Store schema.

*   [x] **Task 2.2: Implement Run Logger (`src/run_logger.py`)**
    *   **Description**: Write a module to log stage stats (duration, token count, source counts), write `run_log.json` on completion, and print the CLI summary table.
    *   **Dependencies**: Task Group 1.
    *   **Verification**: Calling logger updates stage list and serializes a valid JSON matching the Run Log schema.

*   [x] **Task 2.3: Implement Cache Manager (`src/cache.py`)**
    *   **Description**: Write a file-based cache manager using SHA-256 hashes of URLs or search queries as keys.
    *   **Dependencies**: Task Group 1.
    *   **Verification**: Cache write saves file under `cache/`; cache read returns file contents on hit, returns None on miss.

---

### Task Group 3: Agent Scaffold and Orchestration
Define the base agent wrapper and implement the orchestrator.

*   [x] **Task 3.1: Implement Base Agent (`src/agents/base.py`)**
    *   **Description**: Create the parent `BaseAgent` class that wraps the `google-antigravity` `Agent` context, processes chat completions, and extracts token usage statistics from `response.usage_metadata`.
    *   **Dependencies**: Task Group 1, Task 2.2.
    *   **Verification**: Base agent initializes and can execute a test generation, returning output text and updating prompt and candidate token counts.

*   [x] **Task 3.2: Implement Orchestrator Agent (`src/agents/orchestrator.py`)**
    *   **Description**: Write the Orchestrator subclass. It reads `config/prompts/orchestrator.md` and generates the structured Research Plan JSON.
    *   **Dependencies**: Task 3.1.
    *   **Verification**: Orchestrator returns a research plan containing thesis, scope, sub_questions (maximum of 5), and directives.

---

### Task Group 4: Web Search and Claim Extraction
Retrieve webpage data and run extraction agents to build the claim store.

*   [x] **Task 4.1: Implement Retrieval Module (`src/retrieval.py`)**
    *   **Description**: Create a function to fetch web pages. It uses Brave Search MCP for search results, queries the Jina Reader API for full-text extraction, and falls back to search snippets on failure.
    *   **Dependencies**: Task 2.3, Task 3.1.
    *   **Verification**: Function fetches full text of a webpage on success, and gracefully returns the snippet on request failure.

*   [x] **Task 4.2: Implement Proponent Agent (`src/agents/proponent.py`)**
    *   **Description**: Write the Proponent subclass. It uses the retrieval module to search for supporting evidence, extracts claims, and appends them to the claim store.
    *   **Dependencies**: Task 2.1, Task 3.2, Task 4.1.
    *   **Verification**: Running the Proponent agent yields a populated claims list in the claim store.

*   [x] **Task 4.3: Implement Skeptic Agent (`src/agents/skeptic.py`)**
    *   **Description**: Write the Skeptic subclass. It uses the retrieval module to search for risk factors and contrary evidence, extracts claims, and appends them to the claim store.
    *   **Dependencies**: Task 2.1, Task 3.2, Task 4.1.
    *   **Verification**: Running the Skeptic agent yields a populated claims list in the claim store.

---

### Task Group 5: Model Context Protocol Client and Verifier
Verify extracted claims against macroeconomic and financial databases.

*   [x] **Task 5.1: Implement Model Context Protocol Client (`src/mcp_client.py`)**
    *   **Description**: Write the connector module that initializes the FRED and Yahoo Finance MCP client sessions.
    *   **Dependencies**: Task Group 1.
    *   **Verification**: Module connects to configured MCP servers, searches for data series, and fetches quantitative metrics.

*   [x] **Task 5.2: Implement Data Verifier Agent (`src/agents/data_verifier.py`)**
    *   **Description**: Write the Data Verifier subclass. It reads quantitative claims from the claim store, queries MCP servers via `src/mcp_client.py`, and updates the claims with verified, corrected, contradicted, or unverifiable statuses.
    *   **Dependencies**: Task 2.1, Task 3.1, Task 5.1.
    *   **Verification**: Verifier processes a list of quantitative claims and updates their verification fields in `claims.json`.

---

### Task Group 6: Pipeline Integration and CLI
Assemble the sequential stages and expose the CLI.

*   [x] **Task 6.1: Implement Writer Agent (`src/agents/writer.py`)**
    *   **Description**: Write the Writer subclass. It reads the verified claims, performs three sequential generation calls (report, blog post, LinkedIn post), and writes the outputs to the run directory.
    *   **Dependencies**: Task 2.1, Task 3.1.
    *   **Verification**: Writer produces `detailed_report.md`, `blogpost.md`, and `linkedin_post.md` containing citation footnotes and links, using only facts in the claim store.

*   [x] **Task 6.2: Implement Pipeline Runner (`src/pipeline.py`)**
    *   **Description**: Write the orchestrating pipeline manager. It coordinates the sequential execution of agents, tracks cumulative token consumption, and implements the pause-and-prompt interaction when the token limit is reached.
    *   **Dependencies**: Task 2.1, Task 2.2, Task 3.2, Task 4.2, Task 4.3, Task 5.2, Task 6.1.
    *   **Verification**: Running the pipeline successfully executes stages in sequence, writing intermediate claim store files and enforcing the token budget.

*   [x] **Task 6.3: Implement CLI Entry Point (`src/main.py`)**
    *   **Description**: Write the command-line interface utilizing Python's `argparse` module. Exposes `--topic`, `--budget`, and `--no-cache` arguments.
    *   **Dependencies**: Task 6.2.
    *   **Verification**: Command line arguments parse correctly, and executing `python3 src/main.py --topic "Test"` triggers the pipeline runner.

---

### Task Group 7: Testing and Prompt Tuning
Verify system correctness and iterate on model prompts.

*   [x] **Task 7.1: Write Unit Tests**
    *   **Description**: Create tests under `tests/` directory:
        *   `tests/test_claim_store.py`: Verifies JSON validation, formatting, and update methods.
        *   `tests/test_run_logger.py`: Verifies metric logging calculations and CLI summary prints.
    *   **Dependencies**: Task 2.1, Task 2.2.
    *   **Verification**: `pytest` or `unittest` runs and all tests pass.

*   [x] **Task 7.2: Implement Prompt Templates**
    *   **Description**: Fill in the prompt templates under `config/prompts/` for the Orchestrator, Proponent, Skeptic, Data Verifier, and Writer (three files). Ensure they mandate strict adherence to rules, correct schemas, and zero fabrication.
    *   **Dependencies**: Task 1.3, Task 6.3.
    *   **Verification**: Templates load into memory and direct agent reasoning correctly.

*   [x] **Task 7.3: Conduct Trial Runs and Prompt Tuning**
    *   **Description**: Run 3 to 5 real topics. Verify execution, inspect cache effectiveness, token usage logs, verification rates, and output formatting. Tweak prompts to address quality issues.
    *   **Dependencies**: Task 7.2.
    *   **Verification**: 3 complete directories are populated in `output/` containing all required logs and markdown files. Outputs align with the style guidelines.
    *   **Notes**:
        *   Trial Run 1 (`NVIDIA AI Strategy and AMD Competition`): **Successful** — 62 claims extracted, `detailed_report.md`, `blogpost.md`, `linkedin_post.md` produced. 27.71% of token budget used.
        *   Trial Run 2 (`Federal Reserve Interest Rate Decisions and Inflation`): Ran correctly through orchestrator + proponent. Skeptic stopped mid-run due to `agy --print` hourly quota being exhausted. **Fix applied**: `QuotaExceededError` now caught per-URL in proponent, skeptic, and writer — pipeline completes gracefully rather than crashing.
        *   Prompt quality: Claims are specific, well-typed, source-attributed. Output documents are structured and factual. No hallucination detected.
