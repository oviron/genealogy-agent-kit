---
name: genealogy-research
description: "Evidence-first genealogical and archival research across any country, language, calendar, or naming system (family tree, ancestors, vital/church/temple registers, censuses, house books, military records; родословная, генеалогия, предки, метрики, ревизии, архивы). Not for doxxing living people or searching leaked databases."
---

# Genealogy Research

Conduct rigorous, evidence-first family history research aligned with the Genealogical Proof Standard (GPS). This core methodology is **country-, culture-, language-, and model-agnostic**. Load a regional pack from `packs/` only when working in that jurisdiction.

## 0. First-Run Onboarding (Once per Workspace)

Check `project.json` (via `genkit status`). If `project.json` does not exist or `onboarding_completed` is `false`, ask the user **in one concise batch** before diving into archives:
1. **Regions & eras:** which countries/regions and languages? (Attach matching `packs/*` if present, otherwise operate in generic country-agnostic mode.)
2. **Model & team topology:** what is the primary AI client/model? Can it spawn cheap subagents for blind scan reading? Is there a second partner model/CLI (`codex`, `claude`, `kimi`, `qwen`, `custom`) or single-model mode?
3. **Browser, access & privacy rules:** which browser channel for authenticated archives, plus living-person privacy and archive ToS policy.
4. **Starting point:** fresh seed (user's starting family facts) or migrating an existing GEDCOM / scans directory (`genkit import-gedcom`, `genkit import-scans`).

Persist the answers once via `genkit init` + `genkit configure ... --complete-onboarding`, then run `genkit doctor` at the start of every sprint, **check for incoming archive/civil-registry replies** (and update `requests/`), and verify live browser sessions for login portals before committing to a browser track. Every subsequent session and compaction reads `project.json` and `BOARD.md` automatically.

## 1. Seed & Intake (First 15 Minutes)

1. **User testimony is a cited fact (`user_reported`), never a hypothesis.** Record dates, names, relationships, addresses, and family stories verbatim as `user_reported`. Only agent inferences are `hypothesis` or `lead`. When documents conflict with family memory, present both and ask the user — never overwrite silently.
2. **Define lines & questions:** split the tree into independent research lines on `data/board.json` (`genkit board-update`), each with one concrete, testable research question.
3. **Batch human-only actions upfront:** collect logins, captchas, paid archive windows, and official requests into a single prompt for the user. Never stop mid-run to ask a question while independent work remains; queue non-blocking questions for one batch.

## 2. Portfolio Control (Anti-Tunneling)

- Every active research line needs a **ready queue** (at least one concrete next check) and a **timebox** (default 60 min).
- Before starting or resuming a block — and immediately after any context compaction — run `genkit next` and read `BOARD.md`, **never** resume blindly from the last scanned page. **Always cross-check the queued step against `data/searches.jsonl` and `data/sources.json` (by call number, address, or volume/years) before executing or starting Source Discovery** — queues lag behind recent searches and repeating already-covered volumes wastes time.
- If a line consumes its timebox without a new ancestor, confirmed link, closed question, or newly unlocked source, rotate to the line returned by `genkit next` (or record explicitly why staying is cheaper). **Hard cap (`1.5× timebox`, default 90 min) & cycle reset:** whenever `genkit log-search --minutes` returns `rotation_required.hard_cap_exceeded: true` and another active line has a ready queue that does not wait on the user, you MUST rotate immediately. Once **all** active ready lines complete a turn (`cycle_complete: true` / `cycle_advanced`), `genkit` resets block timers for the next rotation cycle (also manually via `genkit next --reset-cycle`) — never halt a long sprint early just because remaining non-active lines are offline-blocked.
- Prioritize **closing open hypotheses** over spawning new ones: measure progress by hypotheses resolved (`sprint_closed`), not only new leads opened.
- **Person-level balance (blind-spot sweep):** line-level timeboxes alone do not prevent neglecting quieter relatives inside a branch. Check `blind_spot_people` / `unknown_living_review` in `genkit next`, `BOARD.md`, and `genkit coverage`: allocate at least one dedicated block per long sprint (or rotation cycle) to top `under_researched_people` (deceased ancestors with `0–1` entries or `0` direct searches), and pass `--person <PID>` to `genkit log-search` so per-person search balance stays accurate.
- While a browser or paid window is busy on Line A, prepare call numbers, inventories, open-web searches, and archive requests for Lines B and C in parallel.
- Every progress update to the user includes **one line per active branch** (even if blocked: why + unblock trigger).

## 3. Question-Driven Source Routing

Choose the source for the **specific question, period, social/legal status, jurisdiction, and record survival** — never force one universal order.

| Goal | Typical Primary Route (adapt to jurisdiction via `packs/`) |
|---|---|
| Bridge recent generations to historical records | Civil/vital registrations, household/address/voter registers, immigration/passenger lists, obituaries, military/pension files, cemetery records |
| Establish parents for a known birth/marriage date & locality | Targeted civil or religious register (church, temple, mosque, synagogue, parish) — check marriage **backward** from oldest known child and in the bride's locality |
| Jump generations & capture whole households | Periodic censuses, tax rolls, land/probate records, revisions, confession/communion lists, clan/lineage registers |
| Resolve missing or offline collections | Prepare archival/vital-record inquiries **in parallel** as soon as repository, collection, and date range are known; always state fees before user payment |

Before browsing page images of any collection:
1. Check **catalog & internal inventory/index** first (record `collection -> volume/film -> section frame ranges`). Never trust catalog dates without checking the opening page heading.
2. Check for an **existing searchable text/OCR/HTR layer** (archive full-text search, national portal, indexed transcripts).
3. Consult `reference/manuscript-reading.md` before scanning large unindexed volumes.

## 3b. Source Discovery & Full-Life Biography (Beyond `packs/` and Vital Dates)

Read `reference/discovery-and-biography.md` when starting a line, hitting a dead end, or enriching an identity-anchored ancestor. Core rules:
- **Actively discover sources outside `packs/`:** on line start, empty ready queue, timebox stall, or any new anchor (city, employer, school, unit, parish), run a bounded **20–25 min Source Discovery** pass walking the custodian ladder (national → regional → municipal → workplace/university/church → digital libraries & press → museums/local history → cemeteries). Register candidate collections via `genkit add-source --status candidate --kind <kind>` and log with `genkit log-search --purpose discovery --outcome sources_found --found-source S0001`.
- **Reconstruct the whole life, not just birth/death:** for deceased persons with anchored identity (`fact`/`user_reported`/`probable`), use `genkit coverage` to spot unsearched life facets (`residence`, `occupation`, `education`, `service`, `press`, `honors`, `property_legal`, `migration`, `burial`, `media`) and timeline gaps. Record sourced life facts via `genkit add-event --person PID --category <facet> --entry E-XXXX`.
- **Capture the FAN club on every entry:** record witnesses, godparents, neighbors, and colleagues via `genkit add-entry --mention` (do not create stub `P-ID`s); use `genkit coverage --fan` to surface associates recurring in ≥2 entries.
- **Strict separation:** never record general local history as a personal `fact`, never link a press/directory mention without ≥2 identifiers beyond the name (`link_basis`), and never enrich living/`unknown` persons.

## 4. Identity, Calendars & Evidence Standards

Read `reference/proof-and-identity.md` whenever merging candidates, evaluating homonyms, converting non-Gregorian dates, or writing negative findings. Core invariants:

- **Name match proves nothing.** Separate *source* (archive/volume), *entry* (specific record on a leaf/frame), *mention* (verbatim `name_as_written`, role, reported age, locality), and *person* (accepted entity).
- **Preserve original strings & calendars** (`gregorian`, `julian`, `hebrew`, `hijri`, `french_republican`, or verbatim raw date). Never silently convert reported age into an exact birth year; record a `range` or `estimated` claim with rationale.
- **Store competing hypotheses** (`genkit add-hypothesis`) with `evidence_for`, `evidence_against`, and a `decisive_test`. Never promote an unaccepted hypothesis into canonical `families.json`.
- **Negative findings require exact bounds:** record `"not found in frames X–Y of section Z"` with gaps, legibility issues, spelling variants, and search mode (`manual_eyes` vs `vision_reader` vs `htr` vs `fulltext_index`). An automated/index zero never proves absence on its own.
- **No "book does not exist" without checking the repository catalog.** Before advising the user to check source X, search existing `data/searches.jsonl` to confirm X was not already checked or ruled out.

## 5. Access, Privacy & Continuous Process Telemetry

Read `reference/access-and-privacy.md` before automating browser access or exporting outputs.
- **Living people:** store minimal data unless the user explicitly opts in locally; always use `genkit build --public --out-dir ./public` when sharing externally.
- **Archive Terms of Service:** read site terms before opening a new archive and disclose restrictions to the user. Never bypass captchas, paywalls, or authentication checks; never run unauthorized bulk scraping; never use leaked databases.
- **Operational feedback (zero PII):** `genkit` automatically logs structural metrics to `.genkit/telemetry.jsonl`. When a tool, archive workflow, hook, or delegation pattern jams (or works unusually well), record a 1-line zero-PII note with `genkit log-friction`; review with `genkit report-telemetry` after a sprint to refine the workflow.

## On-Demand References & Regional Packs

- `reference/discovery-and-biography.md` — Country-agnostic custodian ladder (Source Discovery beyond packs), 12 biographical facets, press/two-identifier rule, and FAN club workflow.
- `reference/proof-and-identity.md` — GPS 5 elements, homonym traps, calendars, negative-search bounds.
- `reference/manuscript-reading.md` — Book mapping, binary search, context firewall, strip/crop & HTR/vision pilot protocol.
- `reference/access-and-privacy.md` — Site availability checklist, ToS compliance, living-person redaction, human batching.
- `packs/PACK_TEMPLATE.md` — How to author a regional pack for any country/region.
- `packs/ru-empire/`, `packs/ru-soviet/`, `packs/estonia/` — Regional packs (load only when relevant).
- See `genealogy-records` for schema & `genkit` CLI, and `research-team` for multi-model/multi-agent collaboration.
