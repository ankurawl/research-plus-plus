# Research Plus

Research Plus is a fact-based research engine that uses a multi-agent system to deliver deep, unbiased research dossiers. It connects to Model Context Protocol (MCP) data sources and uses the Antigravity Python SDK for model access.

## Development Philosophy

This project is built **iteratively**. The approach is:

1.  **Ship the simplest working pipeline first.** Get a basic end-to-end run producing a research report before adding complexity.
2.  **Instrument heavily.** Every run produces structured logs (`run_log.json`) and a human-readable terminal summary showing token usage, source success rates, claim distributions, and timing. This observability is built into Phase 1, not bolted on later.
3.  **Let real data drive decisions.** Features like depth control, advanced fallback chains, chart generation, and pipeline resumption are deferred until run log data shows they're needed. Budget allocation percentages are tracked, not enforced. Real usage patterns will reveal what to constrain.
4.  **All outputs are drafts.** The detailed report, blog post, and LinkedIn post are intended for human review before publishing.

## Key Project Documents

*   [Phase 1 Implementation Plan](planning-docs/phase1-plan.md): Detailed specification for Phase 1 code-generation and agent design.
*   [Phase 1 Tasks Checklist](planning-docs/phase1-tasks.md): Step-by-step implementation tasks and dependencies.
*   [Implementation Plan (v3)](planning-docs/draft-plan-v3.md): Current simplified active plan focusing on iterative development, Phase 1 MVP, and diagnostic run logging.
*   [v2 Critique](planning-docs/draft-plan-v2-critique.md): Review of v2 through an iterative development lens, outlining what to build, what to defer, and what to observe.
*   [Implementation Plan (v2)](planning-docs/draft-plan-v2.md): Previous version of the implementation plan.
*   [Implementation Plan (v1)](planning-docs/draft-plan-v1.md): Previous plan version.
*   [v1 Critique](planning-docs/draft-plan-v1-critique.md): Review that drove the v1 → v2 revision.
*   [Initial Draft Plan (v0)](planning-docs/draft-plan-v0.md): Reference design and initial concept.

## Research Outputs

The system generates three distinct files in standard formats for each research query under the `output/` directory:

1.  **Detailed Research Report** (`detailed_report.md`): Structured, grounded research dossier with full references, citations, and quantitative data.
2.  **Website Blog Post** (`blogpost.md` or `.html`): Narrative-driven, reader-friendly version optimized for [www.ankur-aggarwal.com](http://www.ankur-aggarwal.com).
3.  **LinkedIn Promotional Post** (`linkedin_post.md`): Highly engaging post designed to capture attention and direct readers to the blog post.

Additionally, raw data is saved in CSV or HTML tables inside the `data/` subdirectory, and any generated charts are saved in the `images/` subdirectory.

Each run also produces:

*   **`claims.json`**: Structured claim store with every extracted fact, its source, verification status, and confidence score.
*   **`run_log.json`**: Per-stage metrics including token usage, timing, source success rates, and claim distributions for post-run analysis.
