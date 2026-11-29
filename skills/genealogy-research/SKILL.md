---
name: genealogy-research
description: "Evidence-first genealogical and archival research across any country, language, calendar, or naming system (family tree, ancestors, vital/church/temple registers, censuses, house books, military records; родословная, генеалогия, предки, метрики, ревизии, архивы). Not for doxxing living people or searching leaked databases."
---

# Genealogy Research

Conduct rigorous, evidence-first family history research aligned with the Genealogical Proof Standard (GPS). This core methodology is **country-, culture-, language-, and model-agnostic**. Load a regional pack from `packs/` only when working in that jurisdiction.

## 1. Seed & Intake (First 15 Minutes)

1. **User testimony is a cited fact (`user_reported`), never a hypothesis.** Record dates, names, relationships, addresses, and family stories verbatim as `user_reported`. Only agent inferences are `hypothesis` or `lead`. When documents conflict with family memory, present both and ask the user — never overwrite silently.
2. **Initialize the workspace** with `genkit init` (see the `genealogy-records` skill). Never maintain six hand-edited files.
3. **Define lines & questions:** split the tree into independent research lines on `data/board.json` (`genkit board-update`), each with one concrete, testable research question.
4. **Batch human-only actions upfront:** collect logins, captchas, paid archive windows, privacy rules for living relatives, and collection ToS decisions into a single prompt for the user. Never stop mid-run to ask a question while independent work remains; queue non-blocking questions and present them in one batch.

## 2. Portfolio Control (Anti-Tunneling)

- Every active research line needs a **ready queue** (at least one concrete next check) and a **timebox** (default 60 min).
- Before starting or resuming a block — and immediately after any context compaction — run `genkit next` and read `BOARD.md`, **never** resume blindly from the last scanned page.
- If a line consumes its timebox without a new ancestor, confirmed link, closed question, or newly unlocked source, rotate to the line returned by `genkit next` (or record explicitly why staying is cheaper).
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

## 4. Identity, Calendars & Evidence Standards

Read `reference/proof-and-identity.md` whenever merging candidates, evaluating homonyms, converting non-Gregorian dates, or writing negative findings. Core invariants:

- **Name match proves nothing.** Separate *source* (archive/volume), *entry* (specific record on a leaf/frame), *mention* (verbatim `name_as_written`, role, reported age, locality), and *person* (accepted entity).
- **Preserve original strings & calendars** (`gregorian`, `julian`, `hebrew`, `hijri`, `french_republican`, or verbatim raw date). Never silently convert reported age into an exact birth year; record a `range` or `estimated` claim with rationale.
- **Store competing hypotheses** (`genkit add-hypothesis`) with `evidence_for`, `evidence_against`, and a `decisive_test`. Never promote an unaccepted hypothesis into canonical `families.json`.
- **Negative findings require exact bounds:** record `"not found in frames X–Y of section Z"` with gaps, legibility issues, spelling variants, and search mode (`manual_eyes` vs `vision_reader` vs `htr` vs `fulltext_index`). An automated/index zero never proves absence on its own.
- **No "book does not exist" without checking the repository catalog.** Before advising the user to check source X, search existing `data/searches.jsonl` to confirm X was not already checked or ruled out.

## 5. Access, Terms & Living-Person Privacy

Read `reference/access-and-privacy.md` before automating browser access or exporting outputs.
- **Living people:** store minimal data (name + relationship) unless the user explicitly opts in locally; always use `genkit build --public` when sharing outside a private workspace.
- **Archive Terms of Service:** read site terms before opening a new archive and disclose restrictions to the user. Never bypass captchas, paywalls, or authentication checks; never run unauthorized bulk scraping; never use leaked databases.
- **Keep only family-relevant media:** discard temporary screening images after logging coverage in `data/searches.jsonl`.

## On-Demand References & Regional Packs

- `reference/proof-and-identity.md` — GPS 5 elements, homonym traps, calendars, negative-search bounds.
- `reference/manuscript-reading.md` — Book mapping, binary search, context firewall, strip/crop & HTR/vision pilot protocol.
- `reference/access-and-privacy.md` — Site availability checklist, ToS compliance, living-person redaction, human batching.
- `packs/PACK_TEMPLATE.md` — How to author a regional pack for any country/region.
- `packs/ru-empire/` — Imperial Russia: metric books, revisions VI–X, confession lists, land surveys.
- `packs/ru-soviet/` — USSR / 20th-century Russia: open WWII/press/library databases, house books, burial registers, ZAGS.
- `packs/estonia/` — Estonia / Narva: Rahvusarhiiv Transkribus OCR births, Saaga images, cemetery registry.
- See `genealogy-records` for schema & `genkit` CLI, and `research-team` for multi-model/multi-agent collaboration.
