---
name: research-team
description: "Model- and tool-agnostic multi-agent research teamwork protocol: permission-based roles, file-based blackboard, persistent partner threads, context firewall for heavy media, event-driven synchronization, and independent verification gates (командная работа моделей, оркестратор и партнёр, перекрёстная проверка). Works with any AI client (Claude, Codex, Antigravity, Kimi, Qwen, DeepSeek, local models) or a single model."
---

# Research Team Protocol (Model- & Tool-Agnostic)

Coordinate long-running, evidence-heavy investigations without context blowups, tunnel vision, or amnesiac one-way delegation. Every contract lives in **plain files and CLI checks**, so any combination of models and tools can participate interchangeably.

## 1. Roles by Permissions (Never Hardcode Vendor Names)

Assign capabilities — not model brands — to five distinct roles:

| Role | Recommended Model Tier | Allowed Actions | Forbidden Actions |
|---|---|---|---|
| **Judge (Orchestrator)** | Flagship reasoning model | Owns `board.json`, hypothesis acceptance, canonical writes, and git commits; views **only** single zoomed entry crops when adjudicating | Bulk raw image reading; long browser clicking loops |
| **Partner (Scout / Adversary)** | Second independent model (or clean-context pass) in a **persistent thread** | Catalog/archive scouting, independent red-team review of `BOARD.md`, blind verification of `hypotheses/H-*.json` | Writing canonical `people.json`/`families.json`; committing to shared checkout |
| **Blind Reader** | Cheap/fast vision model or local HTR/OCR | Reads staged local strips/frames **without** seeing the Judge's transcription; returns structured text with coverage & gaps | Downloading files, browsing, mutating canonical files |
| **Fetcher** | Browser-capable agent with isolated profile | Navigates authorized portals, saves frames + `manifest.json` to `inbox/` via `genkit intake` | Reading/interpreting bulk images in orchestrator context |
| **Open Scout** | Fast/mid text model (curl/search, no browser) | Queries open APIs, digitized catalogs, newspapers, books; writes to `team/out/<task>.md` | Login/captcha sites (mark `HANDOFF_TO_FETCHER` instead) |

Any client can hold any role: Claude primary + Codex partner, Codex primary + Claude partner, Kimi + Qwen, Antigravity + any partner CLI, or a **single model** using fresh clean-context passes for the Partner and Reader roles.

## 2. File-Based Blackboard (Single Source of Coordination)

Agents coordinate through workspace files — never ephemeral chat history that disappears on compaction:
- `BOARD.md` / `data/board.json` — one row per research line (owner, status, priority, ready queue, blocker, time spent, return trigger).
- `data/hypotheses/H-0001.json` — competing claims (`evidence_for`, `evidence_against`, `decisive_test`, `found_by`, `verified_by`).
- `team/tasks/T-0001.md` → `team/out/T-0001.md` — bounded task briefs and outputs (one file per task, zero write collisions). Read-only workers return their structured report in their reply and the Judge saves it to `team/out/T-0001.md`.

## 3. Persistent Partner Thread With Rollover + Clean-Context Adversary

- Keep **one persistent partner scout thread** per research block (storing its session/thread ID in `.genkit/partner.thread`) so the partner remembers tested catalogs and leads, sending only **deltas** (`what changed -> what it affects -> what I need next`).
- **Roll over after 4–5 tasks (or ~200k context tokens):** long resume threads accumulate context cost quickly; start a fresh scout thread anchored on `BOARD.md` + `data/searches.jsonl`.
- **Always run Adversarial Verification (`H-NNNN`) in a fresh clean-context pass** (NOT appended onto a 300k-token scout thread): it is 5–10× cheaper and genuinely blind. **Attach the zoomed image crops/screenshots** whenever verifying a negative search or handwritten scan transcription — without primary images, a disciplined blind verifier can only leave a negative claim `open`, whereas with images it reliably catches missed homonyms and boundary entries. **Strict blind-reading rule:** for manuscript/handwriting verification, NEVER paste the Judge's transcription or expected names into the prompt **OR into the attached crop filename** (priming via prompt text or filenames like `1814-marriage-ivanov_crop.jpg` causes confirmation bias — the partner will rubber-stamp an erroneous reading); use `adapters/generic/partner-run.sh --blind --image ...` (or copy crops to neutral `image_01.jpg` names), pass ONLY the anonymized crop(s), locator, and neutral transcription questions, then compare the two independent readings and record divergences via `genkit update-entry`. **Batch tip:** verifying 3–4 hypotheses together with their labeled image crops in one clean-context partner run is faster and produces crisp verbatim citations with locators.
- **Antibot handoff:** when a read-only CLI partner hits antibot/captcha portals, tag `HANDOFF_TO_FETCHER` with exact URL/query so the browser agent resolves it in 2–3 calls.
- See `reference/partner-threads.md` for resume patterns across Codex, Claude Code, Kimi, OpenCode, Qwen, DeepSeek, and custom CLI tools.

## 4. Event-Driven Sync (Not Clock Promises)

Agents have no wall clock. Trigger a short sync (≤10 lines) on concrete **events**:
1. A task packet (`T-0001`) finishes or fails (always check output file + process status; cancel zombie jobs).
2. A high-impact finding lands or changes another line's priority.
3. A line hits its timebox (`genkit next` flags rotation).
4. Access changes (user completes login batch, portal drops session, paywall opens).
5. Before promoting any high-stakes claim (`parentage`, `identity`, `death`, `negative_search`).
6. A line appears in `lines_needing_queue_prep` or hits a dead end → dispatch a bounded **Source Discovery Sweep** (outside `packs/`).
7. A key deceased ancestor's identity is accepted (or a new anchor like workplace/address appears) → check `genkit coverage` and queue a **Biographical Enrichment Sweep**.

## 5. Verification & Brainstorm Discipline

- **Brainstorm separately, then collide:** at line start or deadlock, Judge and Partner each propose 2 competing hypotheses + 1 decisive test independently, then critique where the other's hypothesis breaks. Pick one 15–30 min test.
- **Red-team coverage:** periodically hand `genkit coverage --fan` to the Partner to ask which custodian levels (press, directories, institutional, museums, cemeteries) and biographical facets were never tried, and which recurring FAN associates can crack a brick wall.
- **Independent gate (`verified_by != found_by`):** before accepting high-stakes claims, the Partner checks the primary entry, column header, and identity markers (for negative searches: range bounds, gaps, and control frames). Disagreements stay recorded on `H-0001.json` with both rationales.
- **Two reads of one image ≠ two independent sources:** corroboration requires records of independent provenance.
- **Never wait idle:** while Partner or Scouts run, the Judge works an independent track or prepares the next queue.
- **Single commit owner & block cadence:** only the Judge commits to git; workers return explicit file paths and any environment errors. Commit completed logical blocks roughly every 20–30 minutes (avoid dozens of tiny per-entry micro-commits).

## On-Demand References

- `reference/brief-templates.md` — Copy-ready briefs: Cataloger/Scout, Blind Reader, Adversarial Reviewer, Single-Agent Clean-Context Check.
- `reference/partner-threads.md` — Model-agnostic persistent thread patterns for Codex, Claude Code, Kimi, Qwen, OpenCode, and generic CLI agents.
