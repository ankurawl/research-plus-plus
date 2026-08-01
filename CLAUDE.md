# CLAUDE.md - AI Agent Instructions

Refer to [AGENTS.md](file:///home/agag/Documents/research-plus/AGENTS.md) for full AI agent guidelines.

## Quick Summary for AI Agents:

1. **Always use the repository's research pipeline to conduct research:**
   ```bash
   python -m src.main --topic "<User Topic or Prompt>"
   ```
2. **Never generate off-repo manual research dossiers.** All outputs must be created by running `src.main` and saved to `output/<topic-slug>/`.
3. **Git & Branching Protocol:**
   - Never make changes directly to `main`; always work on a dedicated branch.
   - Make periodic commits with proper, clear commit messages.
   - Suggest merging to `main` upon reaching logical work completion, but **never merge without explicit user confirmation**.
   - Push changes to remote repository (e.g. GitHub) when requested by user or after merging to `main`.

4. **Outputs to verify and link:**
   - `output/<topic-slug>/detailed_report.md`
   - `output/<topic-slug>/blogpost.md`
   - `output/<topic-slug>/linkedin_post.md`
   - `output/<topic-slug>/claims.json`
   - `output/<topic-slug>/run_log.json`

