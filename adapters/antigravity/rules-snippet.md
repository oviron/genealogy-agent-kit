# Antigravity Workspace Rule Snippet (`.agents/rules/genealogy.md`)

Drop this rule into your genealogy research workspace (or install this repo as an Antigravity plugin):

```markdown
# Genealogy Workspace Rules

- Treat `data/` as the sole canonical store. Never hand-edit `tree.ged`, `tree.html`, `people.md`, `sources.md`, `BOARD.md`, or `sources/README.md`; run `genkit build` after canonical updates.
- Run `genkit next` before each research block and rotate lines when `current_block_minutes` exceeds the timebox.
- Keep raw archival frames out of the primary orchestrator context: delegate browser navigation to the `browser` subagent, delegate blind strip reading to a cheaper subagent model, and open only zoomed single-entry crops (`*_crop.jpg`) for adjudication.
- Use a second model (e.g., Codex via `codex exec resume`, Claude CLI via `claude -p --resume`, any custom CLI via `adapters/generic/partner-run.sh`, or a clean-context subagent) to verify `parentage`, `identity`, `death`, and `negative_search` hypotheses (`verified_by != found_by`) before acceptance.
- Run `genkit validate` and `genkit build` before committing; use `genkit build --public --out-dir ./public` for external sharing.
```
