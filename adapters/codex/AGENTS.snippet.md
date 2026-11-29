# Codex Workspace Snippet (`AGENTS.md`)

Drop this section into the `AGENTS.md` of your genealogy research workspace when using **Codex** as the primary agent (or as Partner):

```markdown
## Genealogy Workspace Discipline

- Canonical data lives in `data/`; NEVER hand-edit `tree.ged`, `tree.html`, `people.md`, `sources.md`, `BOARD.md`, or `sources/README.md`. Always mutate via `genkit` and regenerate with `genkit build`.
- Before starting a block or after compaction, run `genkit next` and read `BOARD.md`.
- Keep raw images out of the main thread: stage frames with `genkit intake --make-strips`, delegate blind reading to a cheap vision model or local HTR, and inspect only zoomed single-entry crops (`*_crop.jpg`).
- For independent verification (`verified_by != found_by`), invoke your configured partner CLI (e.g., `claude`, `kimi`, `qwen`, `opencode` via `adapters/generic/partner-run.sh`, or a fresh clean-context pass) before accepting `parentage`, `identity`, `death`, or `negative_search` hypotheses.
- Run `genkit validate` before every commit, and `genkit build --public --out-dir ./public` before sharing externally.
```
