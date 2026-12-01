<div align="center">

<img src="assets/hero-banner.png" alt="genealogy-agent-kit — Turn any AI coding agent into a rigorous archival researcher" width="100%" />

<br />
<br />

**English** &nbsp;|&nbsp; [Русский](README.ru.md)

<br />

[![Release](https://img.shields.io/badge/release-v0.2.5-c89b3c?style=for-the-badge)](CHANGELOG.md)
[![CI](https://img.shields.io/github/actions/workflow/status/oviron/genealogy-agent-kit/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/oviron/genealogy-agent-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-38b2ac?style=for-the-badge)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib)-2e7d32?style=for-the-badge)](pyproject.toml)

[![Any AI Client](https://img.shields.io/badge/AI%20Clients-Claude%20%C2%B7%20Codex%20%C2%B7%20Antigravity%20%C2%B7%20Kimi%20%C2%B7%20Qwen%20%C2%B7%20Local-1e293b?style=flat-square)](skills/research-team/SKILL.md)
[![Country-Agnostic](https://img.shields.io/badge/Regions-Country--Agnostic%20%2B%20Packs-1e293b?style=flat-square)](skills/genealogy-research/packs/PACK_TEMPLATE.md)
[![GEDCOM 5.5.1](https://img.shields.io/badge/Export-GEDCOM%205.5.1%20%C2%B7%20HTML%20%C2%B7%20Markdown-1e293b?style=flat-square)](skills/genealogy-records/SKILL.md)
[![Privacy-by-Default](https://img.shields.io/badge/Privacy---public%20Redaction-1e293b?style=flat-square)](skills/genealogy-research/reference/access-and-privacy.md)
[![Web Atlas](https://img.shields.io/badge/Web%20Atlas-genealogy--atlas-8e3b2e?style=flat-square)](https://github.com/oviron/genealogy-atlas)

</div>

---

**`genealogy-agent-kit`** is an open-source, **model-agnostic** and **country-agnostic** toolkit that turns any AI coding agent into a disciplined, evidence-first archival researcher.

Born from auditing a real 16-hour multi-agent investigation (7,800+ turns, 37 context compactions, ~1 GB of inline scans) and refined across 6 live research sprints, it replaces fragile prose habits with **mechanical guardrails**, a **zero-dependency CLI (`genkit`)**, modular **Agent Skills**, and **extensible regional archive packs**.

It does not stop at birth and death dates: it actively **discovers new archives, directories, newspapers, and museum collections beyond pre-listed packs** and reconstructs a person's full life — residences, occupations, education, service, press mentions, burials, photos, and their **FAN club** (Friends, Associates, Neighbors).

---

## Why Free-Form AI Fails at Genealogy

| Failure Mode in Plain Chat | How `genealogy-agent-kit` Fixes It |
|---|---|
| **Pixel-buffer blowup:** orchestrator reads hundreds of full-page scans → constant compactions | **Context Firewall:** Fetcher stages frames (`genkit intake`), cheap **Blind Reader** screens strips, Judge views single crops (`genkit crop`), and Claude hooks block raw scan `Read` calls mechanically. |
| **Tunnel vision:** one promising film eats 10 hours while 5 other family branches stall | **Anti-Tunneling Portfolio Board:** `genkit next` enforces per-line timeboxes, tracks `ready_queue` + blockers, and `log-search --minutes` returns `rotation_required` with a `1.5×` hard rotation cap. |
| **False "not found" & homonym merges:** name match becomes a "fact"; empty OCR treated as proof | **GPS Proof Gates:** `genkit validate` enforces `verified_by != found_by` on high-stakes claims, exact frame/range bounds on negative searches, and ≥2 independent identifiers (`link_basis`) for press/directory hits. |
| **Vital-records tunnel & known-portal bias:** agent checks only pre-listed sites for birth/death dates | **Source Discovery & Full-Life Biography:** 8-level custodian ladder to find unknown repositories outside `packs/`, 12 biographical facets via `genkit add-event`, and `genkit coverage --fan` to expose gaps & recurring associates. |
| **Six-file drift & broken GEDCOM:** hand-editing Markdown, HTML, and GEDCOM leaves dangling links | **Canonical JSON → Deterministic Build:** edit only `data/` via `genkit`; regenerate `tree.ged` (GEDCOM 5.5.1), interactive `tree.html`, `people.md`, `sources.md`, and `BOARD.md` with `genkit build`. |
| **Living-person privacy leaks:** family trees accidentally expose living relatives or recent scans | **Privacy-by-Default `--public`:** redacts living and `unknown`-status individuals, strips private event notes and recent (<100 yr) unlinked third-party mentions, and omits internal `BOARD.md` / `sources.md` logs. |

---

## Architecture & Multi-Agent Workflow

```mermaid
flowchart LR
    U["User Seed &<br/>Login Batch"] --> B["Blackboard<br/>BOARD.md · data/board.json"]
    B -->|"genkit next"| D["Source Discovery<br/>Custodian Ladder<br/>(beyond packs/)"]
    D -->|"add-source --status candidate"| F["Fetcher / Browser<br/>or Open Scout"]
    F -->|"genkit intake"| R["Blind Reader<br/>(cheap vision / HTR)<br/>screens strips"]
    R -->|"structured text"| J["Judge (Orchestrator)<br/>zoomed crops only<br/>add-entry · add-event"]
    J -->|"H-NNNN + crops"| P["Clean-Context Partner<br/>(Codex / Claude / Any CLI)<br/>verified_by != found_by"]
    P -->|"blind batch audit"| V{"genkit validate<br/>0 errors?"}
    V -->|"pass"| E["genkit build<br/>tree.ged · tree.html<br/>people.md · BOARD.md"]
    E -->|"genkit coverage --fan"| B
```

### Works With Any Model Topology

| Setup | How It Runs |
|---|---|
| **Claude Code / Desktop + Codex** | Claude Opus/Sonnet as Judge + Haiku `scan-reader` subagent + Codex CLI as read-only Scout & blind image verifier (`partner-run.sh --fresh --image ...`). |
| **Codex + Claude Code** | Reverse roles seamlessly — Codex leads the board, Claude runs read-only (`--permission-mode plan`) as Partner. |
| **Kimi / Qwen / DeepSeek / OpenCode / Local LLM** | Point any agent at `skills/*/SKILL.md` and wire `GENKIT_PARTNER_CMD` in `adapters/generic/partner-run.sh`. |
| **Single Model (No Second Provider)** | Run a fresh clean-context subagent or session with only `H-NNNN.json`, cited `E-NNNN.json`, and zoomed `*_crop.jpg` (`verified_by: "clean-context-review"`). |

---

## Quick Start (2 Minutes)

### 1. Install `genkit` (Python 3.10+, zero external dependencies)

```sh
git clone https://github.com/oviron/genealogy-agent-kit.git
cd genealogy-agent-kit

# Editable install (recommended) or isolated tool via uv:
pip install -e .
# or: uv tool install .
```

*(Optional: install `ffmpeg` only if you want `genkit intake --make-strips` or `genkit crop`.)*

### 2. Try the Synthetic Demo Workspace (Zero Real PII)

```sh
genkit validate --project examples/synthetic-family
genkit next --project examples/synthetic-family
genkit coverage --project examples/synthetic-family --fan
genkit build --project examples/synthetic-family --public --out-dir /tmp/demo-public
```

Open `/tmp/demo-public/tree.html` in any browser to see the generated single-file explorer (with Timeline & Biography cards and redacted living-person view).

### 3. Initialize Your Own Family Research Workspace

```sh
genkit init --project ~/my-family --title "My Family Research"

# Run once to save your regions, optional packs, and AI client/model topology:
genkit configure --project ~/my-family \
  --regions "Russia,Estonia" --packs ru-empire,ru-soviet,estonia \
  --primary-client claude-code --primary-model claude-opus-5-5 \
  --subagents true --reader-model haiku \
  --partner-engine codex --partner-mode persistent_thread \
  --browser isolated_profile --complete-onboarding

# Optional: migrate an existing GEDCOM + structured scans directory
genkit import-gedcom ./legacy/tree.ged --project ~/my-family
genkit import-scans ./legacy/sources --project ~/my-family

genkit doctor --project ~/my-family
```

> **Working in a country without a pack yet?** Simply set `--regions "India,UK"` (or `"Poland"`, `"Brazil"`, etc.) and omit `--packs`. The entire methodology, custodian ladder, 12 biographical facets, calendar support, and CLI work out of the box with zero regional assumptions.

### 4. Paste Your First Prompt to Any AI Agent

```text
Read the `genealogy-research`, `genealogy-records`, and `research-team` skills and check
`genkit doctor --project ~/my-family`. Start with first-run onboarding if not configured,
record my starting family facts verbatim as `user_reported`, split the research into
independent lines on `data/board.json`, run a 20-minute Source Discovery sweep beyond
known packs for each line, and verify every high-stakes claim in a clean context.
```

---

## Interactive Web Atlas (Companion Project)

`genkit build` outputs a single zero-dependency `tree.html` inside your workspace. For richer visual exploration — strict paternal/maternal branch columns with a **Direct Ancestors** mode, curved **Leaflet migration maps**, lifespan timelines, high-resolution scan lightbox with side-by-side citations, and client-side Public Mode — use the companion **[`oviron/genealogy-atlas`](https://github.com/oviron/genealogy-atlas)** web app ([**Live Demo**](https://oviron.github.io/genealogy-atlas/)):

- **100% client-side:** drag-and-drop your `genkit` workspace folder (`data/` + `sources/`), `.zip`, `tree.ged`, or `tree.html` directly into the browser — nothing is uploaded anywhere.
- **Direct local dev mounting:** run alongside your research workspace without copying personal data:
  ```sh
  GENKIT_WORKSPACE=~/my-family npm run dev
  ```

---

## Setup by AI Client

<details>
<summary><b>Claude Code &amp; Claude Desktop (recommended: automatic hooks + pinned-model subagents)</b></summary>

1. Symlink or copy the three skills into `~/.claude/skills/` (or `~/.agents/skills/`):
   ```sh
   mkdir -p ~/.claude/skills
   ln -s "$(pwd)/skills/genealogy-research" ~/.claude/skills/genealogy-research
   ln -s "$(pwd)/skills/genealogy-records"  ~/.claude/skills/genealogy-records
   ln -s "$(pwd)/skills/research-team"      ~/.claude/skills/research-team
   ```
2. Install the 3 mechanical guard hooks (raw scan context firewall, derived-file edit lock, post-compaction `BOARD.md` injection) and 3 pinned-model agents (`scan-reader`, `archive-scout`, `evidence-adversary`) — works in **both Claude Code and Claude Desktop** without needing `--plugin-dir`:
   ```sh
   genkit install-adapter --client claude-code --project ~/my-family
   genkit doctor --project ~/my-family
   ```
   *(If launching Claude from a parent directory, pass `--claude-dir /path/to/parent/.claude` and set `GENKIT_PROJECT=/path/to/my-family`.)*

</details>

<details>
<summary><b>OpenAI Codex CLI</b></summary>

1. Symlink `skills/*` into `~/.agents/skills/` or `~/.codex/skills/`.
2. Copy the rules from [`adapters/codex/AGENTS.snippet.md`](adapters/codex/AGENTS.snippet.md) into your workspace `AGENTS.md`.
3. Use `adapters/generic/partner-run.sh --engine claude` if you want Claude as a read-only partner, or run clean-context verification passes directly.

</details>

<details>
<summary><b>Antigravity</b></summary>

1. Symlink `skills/*` into `~/.agents/skills/` (or load the repo via root [`plugin.json`](plugin.json)).
2. Copy [`adapters/antigravity/rules-snippet.md`](adapters/antigravity/rules-snippet.md) into `.agents/rules/genealogy.md`.

</details>

<details>
<summary><b>Kimi, Qwen, DeepSeek, OpenCode, Cursor, Gemini CLI, or Local LLMs</b></summary>

1. Copy or symlink `skills/*` into `~/.agents/skills/` (or point your agent directly at `skills/genealogy-research/SKILL.md`, `skills/genealogy-records/SKILL.md`, and `skills/research-team/SKILL.md`).
2. For a second-model partner, configure `GENKIT_PARTNER_CMD` and run:
   ```sh
   GENKIT_PARTNER_CMD="kimi" adapters/generic/partner-run.sh \
     --workspace ~/my-family --brief team/tasks/T-0001.md --out team/out/T-0001.md --engine custom
   ```

</details>

---

## Regional Archive Packs (and Adding Your Country)

Core skills and `genkit` are **100% country-agnostic**. Regional packs live under [`skills/genealogy-research/packs/`](skills/genealogy-research/packs/) and are loaded on demand only when relevant:

| Pack | Scope | Highlights |
|---|---|---|
| [`ru-empire`](skills/genealogy-research/packs/ru-empire/) | Pre-1918 Imperial Russia | Julian calendar rules, parish vs consistory metric books, revision lists (*ревизские сказки*), confession lists (*исповедные росписи*), FamilySearch & regional archive tips |
| [`ru-soviet`](skills/genealogy-research/packs/ru-soviet/) | 20th-Century Russia / USSR | Urban house books (*домовые книги*), cemetery burial books, NLR *Ves Leningrad* (`oglav.php`), WWII award/casualty portals, Yandex Archive periodicals, ZAGS & RGALI/TsAMO requests |
| [`estonia`](skills/genealogy-research/packs/estonia/) | Estonia & Narva | Rahvusarhiiv Read&Search (Transkribus HTR), Saaga `_purl` / `badshort` workflow, DIGAR/DEA digitized press & directories, cemetery registry |
| **Your Country!** | Any jurisdiction worldwide | Follow [`PACK_TEMPLATE.md`](skills/genealogy-research/packs/PACK_TEMPLATE.md) & [`CONTRIBUTING.md`](CONTRIBUTING.md) — pure Markdown, no Python required. |

---

## `genkit` CLI Reference

<details>
<summary><b>Click to expand all commands &amp; canonical workspace layout</b></summary>

### Workspace Layout

```text
my-family/
├── project.json               # Regions, packs, model/team topology
├── data/                      # Canonical source of truth (edit via `genkit`)
│   ├── people.json            # Persons, life events (12 facets), media
│   ├── families.json          # Bidirectional unions & parent-child links
│   ├── places.json            # Attested place names & jurisdiction intervals
│   ├── sources.json           # Sources + discovery lifecycle (candidate/in_use/exhausted/unavailable)
│   ├── board.json             # Anti-tunneling portfolio lines & ready queues
│   ├── searches.jsonl         # Append-only GPS search & discovery log
│   ├── entries/E-0001.json    # Extracted records + verbatim FAN mentions
│   └── hypotheses/H-0001.json # Competing claims & independent verification
├── sources/                   # Local family-relevant scans & *_crop files
├── requests/                  # Draft archive & civil-registry inquiries
├── team/{tasks,out}/          # Bounded partner/worker briefs & outputs
└── (generated by `genkit build` — never hand-edit):
    ├── tree.ged               # Strict GEDCOM 5.5.1 (UTF-8, ≤255-byte lines)
    ├── tree.html              # Single-file interactive explorer + Timeline & Biography
    ├── people.md              # Chronological biographies with entry citations
    ├── sources.md             # Private only: registered sources + GPS search log
    ├── BOARD.md               # Private only: research portfolio & open hypotheses
    └── sources/README.md      # Index of attached scans
```

### Core Commands

| Group | Commands |
|---|---|
| **Setup & Health** | `genkit init`, `genkit configure`, `genkit install-adapter`, `genkit status`, `genkit doctor` |
| **Portfolio & Coverage** | `genkit next` (`--reset-cycle`), `genkit board-update` (`--push-step`, `--remove-step`, `--clear-queue`, `--reset-block`), `genkit coverage` (`--person`, `--line`, `--fan`, `--gap-years`) |
| **Records & Biography** | `genkit add-person` (merge-on-update), `genkit add-source` (`--status`, `--kind`, `--coverage-*`, `--discovered-via`), `genkit add-entry` (named `--mention` + age guard), `genkit update-entry` (`--append-transcript`, `--verified-by`, `--add-mention`, `--add-file`), `genkit add-event` (12 facets, citation-enforced) |
| **Hypotheses & Searches** | `genkit add-hypothesis`, `genkit update-hypothesis` (`--add-*` / `--remove-*`), `genkit verify-hypothesis`, `genkit log-search` (`--purpose`, `--person`, `--facet`, `--found-source`, `--minutes`) |
| **Imaging & Migration** | `genkit intake` (gap/MD5 duplicate check + strips), `genkit crop` (0..1 fractions), `genkit import-gedcom`, `genkit import-scans` |
| **Validation, Build & Telemetry** | `genkit validate`, `genkit build` (`--public`, `--strict`, `--check`), `genkit log-friction`, `genkit report-telemetry` (`--since <ISO>`) |

</details>

---

## Privacy, Ethics & Operational Telemetry

- **Living-person protection:** `--public` exports redact every `living: true` and `living: "unknown"` (without confirmed death) person across GEDCOM, HTML, and Markdown; strip private `bio_notes`, `events[].note`, living-touching events, and recent (<100 yr) entries mentioning unlinked third parties; and omit internal `BOARD.md` and `sources.md`.
- **Archive Terms of Service:** this repository contains **zero** bulk scrapers, captcha bypasses, credential harvesters, leaked-database lookups, or bundled third-party root CAs. Always respect each archive's terms before downloading or processing scans.
- **Zero-PII operational telemetry:** `genkit` logs structural metrics (command counts, wall-clock vs per-actor effort minutes, hook triggers, validation error codes, discovery & empty-search shares, hypothesis open/close balance, and `log-friction` notes — never names or transcripts) locally into gitignored `.genkit/telemetry.jsonl`. Run `genkit report-telemetry --since <ISO> --json` after a sprint to audit and improve your workflow.

---

## Contributing & License

Contributions — especially new regional archive packs — are warmly welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).

Licensed under the [MIT License](LICENSE).
