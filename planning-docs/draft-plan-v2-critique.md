# Review & Critique of Research Plus: draft-plan-v2 (Revised)

This critique evaluates [draft-plan-v2](draft-plan-v2.md) through the lens of **iterative development**: build the simplest working pipeline first, instrument it heavily, and let real usage data drive what to improve next. The goal is not to plan every edge case upfront, but to make the system observable enough that problems reveal themselves.

---

## What v2 Gets Right

- The Claim Store JSON schema (§4) is the single strongest addition; it gives the pipeline a concrete contract and serves as a natural audit log.
- Splitting the Fact Checker into Data Verifier + Coherence Evaluator was the right call.
- The source access strategy table (§5) is realistic about paywalled sources.
- Externalizing prompt templates (§12) enables fast iteration without code changes.

---

## Critique Through an Iterative Lens

The v2 plan is well-structured but **over-engineered for a project that has never run once**. Several sections design for problems we haven't encountered yet. The highest-value critique is not "add more features" but "what should you defer, and what should you instrument so you know what to build next?"

---

### 1. 🔴 Build Observability Before Building Features

The plan has zero mention of logging, run metrics, or diagnostics. This is the single biggest gap when building iteratively, because without observability you can't answer basic questions after a run:

- How long did each agent take?
- How many tokens did each agent actually use? (The budget percentages in §3 are guesswork; you need real data.)
- How many sources were attempted vs. succeeded vs. failed?
- How many claims were extracted, and how many survived verification?
- What percentage of claims were qualitative vs. quantitative? How many were marked `unverifiable`?

**Recommendation**: Add a first-class **run log** (`run_log.json`) to every output directory that captures per-stage metrics automatically:

```json
{
  "run_id": "nvidia-ai-strategy-20260716-1530",
  "stages": [
    {
      "agent": "orchestrator",
      "status": "completed",
      "started_at": "2026-07-16T15:30:00-05:00",
      "completed_at": "2026-07-16T15:30:12-05:00",
      "duration_seconds": 12,
      "tokens_in": 850,
      "tokens_out": 1200,
      "sub_questions_generated": 4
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
    "total_tokens": 178200,
    "total_claims": 34,
    "claims_verified": 12,
    "claims_unverifiable": 18,
    "claims_contradicted": 4,
    "sources_attempted": 28,
    "sources_succeeded": 19
  }
}
```

This run log is how you'll know whether the budget percentages are right, whether the Data Verifier is worth its token cost, and which sources reliably work. **Build this in Phase 1, not as an afterthought.**

Additionally, implement structured logging (`logging` module with JSON-formatted output) throughout the pipeline so every agent action is traceable in a `run.log` file. This is the readable, human-friendly companion to the structured `run_log.json`.

---

### 2. 🔴 Defer Complexity: Ship a Simpler v1 Pipeline

Several v2 features are designed for problems that haven't occurred yet. For an iterative build, defer these and add them only when run log data shows they're needed:

| v2 Feature                             | Defer?              | Why                                                                                                                                                                                                                                                                  |
| -------------------------------------- | ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Per-agent budget caps (§3 percentages) | **Yes, defer**     | Track per-agent token usage in the run log, but enforce only the global ceiling. The percentages are guesswork; real data from the first 5–10 runs will tell you if any agent is disproportionately expensive.                                                       |
| Tiered source fallback chain (§5)      | **Partially defer** | Implement primary method + one fallback. Skip the full 3-level fallback chain until you know which sources actually fail. The run log will show you.                                                                                                                 |
| `--resume` flag (§6)                   | **Yes, defer**     | Pipeline resumption is complex (needs pipeline state tracking, research plan persistence). For now, just ensure the Claim Store is saved after each stage so manual recovery is possible. Add `--resume` when you've seen enough crashes to justify the engineering. |
| Chart generation (§9d)                 | **Yes, defer**     | Get the text pipeline working first. Charts are high-effort, low-priority until you know the claim data quality is good enough to visualize.                                                                                                                         |

**Recommendation**: Redefine Phase 1 as a **minimum viable pipeline**: Orchestrator → Proponent → Skeptic → Data Verifier → Writer (report only). Blog post and LinkedIn post can use the same Writer with different prompt templates; ship them, but accept they'll need iteration. Charts and `--resume` come later, driven by what the run logs reveal.

---

### 3. 🔴 The Orchestrator's Output Needs a Schema (But Keep It Simple)

The Orchestrator "decomposes into hypotheses" but the plan never defines what it actually produces. This is a real gap even in a simplified build, because this output is the input to every downstream agent.

But the fix doesn't need to be elaborate. Define a minimal Research Plan that the Orchestrator outputs:

```json
{
  "thesis": "NVIDIA's dominance in AI accelerators is sustainable in the medium term.",
  "sub_questions": [
    "What is NVIDIA's current market share in data center GPUs?",
    "What competitive threats exist from AMD, Intel, and custom chips?",
    "How durable is the CUDA software ecosystem moat?"
  ],
  "scope": "Focus on data center / AI training. Exclude gaming and automotive."
}
```

Cap `sub_questions` at 5 for now. Log the research plan in `run_log.json` so you can review it after the run and see whether the Orchestrator is scoping well or poorly.

---

### 4. 🟡 Defer Solving the Proponent/Skeptic Mismatch: Observe It Instead

The previous critique noted that the Proponent/Skeptic split doesn't fit all topic types (exploratory, descriptive). This is a real issue, but **don't design multiple research strategies upfront**. Instead:

- Ship with the Proponent/Skeptic split for all topics.
- Log the Orchestrator's thesis and sub-questions in the run log.
- After 5–10 runs, review: were there topics where the Skeptic produced low-quality or forced contrarian claims? What did those topics look like?
- Then build alternative strategies based on real examples, not theory.

The run log makes this possible without code changes. Just review the claims and their `submitted_by` field to see if the Skeptic is pulling its weight.

---

### 5. 🟡 Add a Post-Run Summary to the CLI Output

After each run, the CLI should print a **human-readable summary** to the terminal (in addition to writing `run_log.json`). This is the fastest feedback loop: you see the results immediately without opening files:

```
══════════════════════════════════════════════
  Research Plus: Run Complete
  Topic: NVIDIA AI chip strategy
  Run ID: nvidia-ai-strategy-20260716-1530
──────────────────────────────────────────────
  Duration:       11m 20s
  Total Tokens:   178,200
  Budget Used:    71.3% (of 250,000)
──────────────────────────────────────────────
  Sources:        19 succeeded / 28 attempted (67.9%)
  Claims:         34 extracted
    Verified:     12  |  Unverifiable: 18  |  Contradicted: 4
  Inaccessible:   5 sources (see report appendix)
──────────────────────────────────────────────
  Outputs:
    ✔ detailed_report.md  (3,842 words, 22 citations)
    ✔ blogpost.md          (1,650 words)
    ✔ linkedin_post.md     (210 words)
    ✔ run_log.json
    ✔ claims.json
══════════════════════════════════════════════
```

This summary is the primary tool for iterative improvement. At a glance, you can see if the source success rate is too low, if too many claims are unverifiable, or if the token budget is way off.

---

### 6. 🟡 Cache Staleness Is a Logging Problem, Not a Feature Problem

The previous critique flagged that caching without expiry could silently produce stale reports. The iterative solution is not to build auto-expiry, but to **log cache hit age** in the run log:

```json
{
  "cache_stats": {
    "hits": 8,
    "misses": 20,
    "oldest_hit_age_days": 45,
    "avg_hit_age_days": 12
  }
}
```

If `oldest_hit_age_days` shows up as 90+ in the post-run summary, you'll know to re-run with `--no-cache`. No need to build auto-expiry until you've seen how often this actually matters.

---

### 7. 🟡 Token Budget Percentages → Monitoring, Not Enforcement

The v2 plan's per-agent budget percentages (Proponent 25%, Skeptic 25%, etc.) are guesswork. Don't enforce them. Instead:

- Track actual per-agent usage in `run_log.json`.
- After 5–10 runs, review the data. You'll see the real distribution.
- If one agent is consistently expensive, that's when you tune its prompt or add constraints.

The only hard enforcement should be the **global budget ceiling** with user-pause, which is already designed in v2.

---

### 8. 🟢 Trust Tiering and Qualitative Verification: Iterate With Data

The previous critique flagged that the Trust Tiering Rubric doesn't cover product/tech sources, and that qualitative claims are largely unverifiable. Both are real gaps, but both are best addressed after you have real run data:

- Run 3–5 research topics. Review `claims.json` manually.
- Note which sources appear that don't fit the current tiers.
- Note what percentage of claims are `unverifiable`: if it's 80%, the Data Verifier may need a corroboration strategy. If it's 30%, it's probably fine.

**Don't expand the rubric or redesign verification until you've seen real claim distributions.**

---

### 9. 🟢 All Outputs Are Drafts: Document This

The pipeline generates a blog post and LinkedIn post, but these should never be published without human review. Add a brief note to the plan and README stating that all outputs are drafts. This isn't a code change; it is a one-line expectation-setter.

---

## Summary: Iterative Build Priorities

| Priority | Action | Why |
|---|---|---|
| 1 | **Build `run_log.json` and structured logging into Phase 1** | This is how you learn what to improve. Without it, you're flying blind. |
| 2 | **Defer `--resume`, charts, Coherence Evaluator, and multi-level fallbacks** | Ship the simplest pipeline that produces a report. Add complexity when run data shows it's needed. |
| 3 | **Define a minimal Orchestrator output schema** | Without this, downstream agents get inconsistent input. Keep it simple: thesis + 5 capped sub-questions + scope. |
| 4 | **Print a post-run summary to the terminal** | Fastest feedback loop. You see token usage, source success rate, and claim distribution at a glance. |
| 5 | **Track everything, enforce almost nothing** | Log per-agent tokens, cache ages, claim types. Only enforce the global budget ceiling. Let the data tell you what to constrain. |
