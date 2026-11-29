# Genealogy Agent Kit

An **open-source, model-agnostic, country-agnostic** toolkit for running rigorous, evidence-first genealogical research with AI agents.

Born from a real 16-hour multi-agent archival investigation (audited from raw telemetry: 7,800+ flagship turns, 37 context compactions, 1 GB of context images, and 10 hours of tunnel vision), this kit replaces fragile prose habits with **mechanical guardrails**, a **zero-dependency deterministic CLI (`genkit`)**, modular **Agent Skills**, and **extensible regional archive packs**.

---

## Why This Exists

Long-running AI genealogy sessions fail in predictable ways when left to free-form chat:
1. **Pixel-buffer blowup:** the orchestrator reads hundreds of archival scans directly → 30+ context compactions and massive token waste.
2. **Single-line tunnel vision:** once one archive film starts yielding hits, other family branches stall for 10+ hours.
3. **Six-file drift:** manually updating `people.md`, `STATUS.md`, `sources.md`, `tree.ged`, `tree.html`, and scan indexes causes broken references, invalid GEDCOM, and stale claims.
4. **Amnesiac one-way delegation:** spawning one-off partner runs without shared hypotheses misses errors that independent peer verification catches immediately.

`genealogy-agent-kit` fixes all four structurally — regardless of which AI model, CLI, or country you work with.

---

## Universal by Design

- **Any AI client or model:** works with **Claude Code, Codex, Antigravity, Kimi, Qwen, DeepSeek, OpenCode, Cursor, Gemini CLI**, or any agent that can read Markdown and run shell commands.
- **Any teamwork topology:**
  - Single model (clean-context review pass for independent verification),
  - Claude primary + Codex partner,
  - Codex primary + Claude partner,
  - Kimi + Qwen / DeepSeek / local models — coordinated via plain files (`BOARD.md`, `data/hypotheses/`, `team/tasks/`) and optional `adapters/generic/partner-run.sh`.
- **Any country, language, calendar, or naming culture:** core methodology and schema support Gregorian, Julian, Hebrew, Hijri, French Republican, or custom calendars; patronymics, double surnames, maiden/married names, and orthographic variants; arbitrary historical jurisdiction hierarchies (`parish`, `county`, `tehsil`, `district`, `uyezd`, `volost`, etc.).
- **Regional packs (`packs/`):** load only the pack for your ancestors' region. Ships with battle-tested packs for **Imperial Russia (`ru-empire`)**, **20th-Century Russia/USSR (`ru-soviet`)**, and **Estonia/Narva (`estonia`)**, plus `PACK_TEMPLATE.md` for contributing any other region.
- **Zero mandatory Python dependencies:** `genkit` runs on **Python 3.10+ stdlib alone** (uses `ffmpeg` only if you ask for image strips/crops).

---

## Architecture

```text
genealogy-agent-kit/
├── skills/
│   ├── genealogy-research/       # Core GPS research methodology (≤120 lines) + reference/ + packs/
│   ├── genealogy-records/        # Canonical schema + deterministic `genkit` CLI workflow
│   └── research-team/            # Domain-agnostic multi-model blackboard & verification protocol
├── src/genealogy_kit/            # Zero-dependency Python 3.10+ CLI (`genkit`)
├── adapters/
│   ├── generic/partner-run.sh    # Universal read-only partner thread runner (codex/claude/custom)
│   ├── claude-code/              # Optional Claude Code hooks (context firewall, derived-file lock, compact board) & pinned-model agents
│   ├── codex/                    # Optional Codex AGENTS.md snippet
│   └── antigravity/              # Optional Antigravity rules snippet
├── examples/synthetic-family/    # Synthetic demo workspace (zero real PII)
└── tests/                        # stdlib unittest suite (pytest-compatible)
```

---

## Quick Start

### 1. Install the CLI (`genkit`)

```sh
# Install from a local clone (Python 3.10+, zero external deps)
pip install -e .
# or globally as an isolated CLI tool with uv:
uv tool install .

# Or run directly without installation:
PYTHONPATH=src python3 -m genealogy_kit --help
```

### 2. Install the Skills in Your AI Client

- **Universal Agent Skills (`~/.agents/skills/` — Antigravity, Kimi, OpenCode, `skills.sh`):**
  Copy or symlink `skills/genealogy-research`, `skills/genealogy-records`, and `skills/research-team` into `~/.agents/skills/` (or install from GitHub once published via `npx skills add <your-github-user>/genealogy-agent-kit`).
- **Claude Code / Claude Desktop:**
  - Skills only: symlink `skills/*` into `~/.claude/skills/` (or `.claude/skills/` in a workspace).
  - **Claude Desktop & Code (recommended — no `--plugin-dir` needed):** run `genkit install-adapter --client claude-code --project /path/to/your-tree` (merges the 3 guard hooks into `.claude/settings.local.json` and installs pinned-model subagents into `.claude/agents/`), then verify with `genkit doctor --project /path/to/your-tree`.
  - Temporary CLI plugin session: `claude --plugin-dir /path/to/genealogy-agent-kit`.
- **Codex:** symlink `skills/*` into `~/.agents/skills/` or `~/.codex/skills/`, and add `adapters/codex/AGENTS.snippet.md` to your workspace `AGENTS.md`.
- **Antigravity:** point a plugin at this repo (`plugin.json` at root) or copy `adapters/antigravity/rules-snippet.md` into `.agents/rules/genealogy.md`.
- **Any other agent (DeepSeek, Qwen, Cursor, local LLM):** point the agent at `skills/*/SKILL.md` and let it invoke `genkit`.

### 3. Try the Synthetic Demo

```sh
genkit validate --project examples/synthetic-family
genkit next --project examples/synthetic-family
genkit build --project examples/synthetic-family --public --out-dir /tmp/demo-public
```

### 4. Start Your Own Research Workspace (First-Run Onboarding or Migration)

```sh
genkit init --project ~/my-family --title "My Family Research"
# Configure regions, packs, and your model/team topology once (saved in project.json):
genkit configure --project ~/my-family \
  --regions "Russia,Estonia" --packs ru-empire,ru-soviet,estonia \
  --primary-client claude-code --primary-model claude-opus-5-5 \
  --subagents true --reader-model haiku \
  --partner-engine codex --partner-mode persistent_thread \
  --browser edge --complete-onboarding

# Optional: migrate an existing GEDCOM + structured scans folder
genkit import-gedcom ./old/tree.ged --project ~/my-family
genkit import-scans ./old/sources --project ~/my-family
genkit validate --project ~/my-family
genkit build --project ~/my-family
```

*(If running Claude Code from a parent directory instead of the genealogy workspace root, set `GENKIT_PROJECT=/path/to/workspace` so the post-compaction `BOARD.md` hook locates the right board.)*

### 5. Built-In Zero-PII Operational Telemetry

Every `genkit` command and Claude Code guard hook automatically appends structural metrics (never names or PII) to gitignored `.genkit/telemetry.jsonl`. Record live process notes with `genkit log-friction`, and generate an instant engineering retro after a sprint:

```sh
genkit log-friction --project ~/my-family --category browser --severity med --summary "Viewer timed out after 20 frames"
genkit report-telemetry --project ~/my-family --json
```

---

## Privacy & Archive Compliance

- **Privacy by default:** running `genkit build --public --out-dir ./public` redacts living and `living: "unknown"` (without confirmed death) individuals across GEDCOM, HTML, and Markdown, strips family events/citations/media touching any living person, and **omits internal research logs (`BOARD.md`, `sources.md`)** so open hypotheses and raw queries never leak externally.
- **Respect archive Terms of Service:** this kit does **not** ship bulk scrapers, captcha bypasses, credential harvesters, VPN/relay hacks, or bundled third-party root CA certificates. Always check each archive's terms before downloading or sending images to external AI models.

## License

MIT
