---
name: genealogy-records
description: "Structured evidence-first genealogy data management and deterministic export CLI (`genkit`): canonical JSON/JSONL records, workspace onboarding/configuration, validation gates, GEDCOM 5.5.1, interactive tree.html, Markdown reports, authorized frame intake, legacy GEDCOM/scan import, and zero-PII operational telemetry. Use whenever recording findings, validating hypotheses, or rebuilding genealogy outputs."
---

# Genealogy Records (`genkit`)

Never manually synchronize six prose files (`people.md`, `STATUS.md`, `sources.md`, `tree.ged`, `tree.html`, `sources/README.md`). Write canonical records into `data/` via `genkit` and regenerate all derived artifacts deterministically.

## Core Rule: Canonical vs Derived

- **Canonical (edit via `genkit` CLI):** `project.json`, `data/people.json`, `data/families.json`, `data/places.json`, `data/sources.json`, `data/entries/E-*.json`, `data/hypotheses/H-*.json`, `data/board.json`, `data/searches.jsonl`.
- **Derived (NEVER hand-edit):** `tree.ged`, `tree.html`, `people.md`, `sources.md`, `BOARD.md`, `sources/README.md`. Always regenerate with `genkit build`.

## Essential Workflow

Install `genkit` once (`pip install -e <repo>` or `uv tool install <repo>` — Python 3.10+, zero mandatory dependencies):

```sh
# 1. Initialize & configure regions + model/team topology once per workspace
genkit init --project ./my-tree --title "Family Tree"
genkit configure --project ./my-tree --regions "Country1,Country2" --packs ru-empire,ru-soviet \
  --primary-client claude-code --primary-model opus --subagents true --reader-model haiku \
  --partner-engine codex --partner-mode persistent_thread --browser isolated_profile --complete-onboarding
genkit install-adapter --client claude-code --project ./my-tree   # enables hooks & agents in Claude Desktop too
genkit doctor --project ./my-tree
genkit status --project ./my-tree
genkit next --project ./my-tree
genkit board-update --project ./my-tree --line line-a --push-step "Step 1" --push-step "Step 2"
genkit board-update --project ./my-tree --line line-a --remove-step "Step 1" --remove-step "Step 2"

# 2. Record a source and a specific extracted record entry (never conflate film with entry!)
genkit add-source --project ./my-tree --title "Civil Register 1871" --repository "Regional Archive" --call-number "Coll. 1, Vol. 2, Item 3"
genkit add-entry --project ./my-tree --source-id S0001 --kind marriage --leaf "14v" --image 38 --entry-no "10" --date "1871-04-18" --calendar gregorian --transcript "..." --actor judge

# 3. Record every search pass — including empty results, gaps, and optional --minutes (updates board timers and flags over_timebox!)
genkit log-search --project ./my-tree --actor scout --line line-a --question "Marriage 1870-1875" --source-id S0001 --intended-range "1-80" --covered-range "1-38,40-80" --gap "39:illegible" --mode manual_eyes --outcome matches --matched E-0001 --minutes 15

# 4. Stage authorized local frames -> checks gaps & MD5 duplicates, stitches strips, logs search automatically
genkit intake --project ./my-tree --input-dir ./inbox/batch1 --source-id S0001 --line line-a --question "Births 1883" --expected-start 100 --expected-end 125 --make-strips
genkit crop --input ./inbox/batch1/i124.jpg --output ./sources/1883-birth_crop.jpg --x 0.05 --y 0.25 --w 0.45 --h 0.22

# 5. Track competing hypotheses, enrich/prune evidence without self-verifying, then enforce independent verification
genkit add-hypothesis --project ./my-tree --line line-a --claim-kind parentage --question "Father of X?" --statement "Y is father of X" --competing "Homonym Y2 in neighboring village" --evidence-for E-0001 --found-by primary-agent
genkit update-hypothesis --project ./my-tree --id H-0001 --add-evidence-for E-0002 --add-search-ref SRCH-0001 --remove-search-ref SRCH-0000 --actor primary-agent
genkit verify-hypothesis --project ./my-tree --id H-0001 --verified-by partner-agent --decision accepted --rationale "Direct filiation plus household age match; homonym excluded by death record."

# 6. Validate gates, rebuild derived files, and inspect zero-PII workflow telemetry
genkit validate --project ./my-tree
genkit build --project ./my-tree                              # full local workspace build
genkit build --project ./my-tree --public --out-dir ./public  # redacted public bundle (omits BOARD.md & sources.md)
genkit log-friction --project ./my-tree --category browser --severity med --summary "Viewer requires manual reload after 15 frames"
genkit report-telemetry --project ./my-tree --since 2026-11-29T16:00:00Z --json  # sprint-scoped retro (zero PII)
```

## Migration from Existing Projects

```sh
genkit init --project ./migrated --title "My Family"
genkit import-gedcom ./legacy/tree.ged --project ./migrated
genkit import-scans ./legacy/sources --project ./migrated
genkit validate --project ./migrated
genkit build --project ./migrated
```
Imported records without formal `SOUR` tags are marked `needs_source_citation: true` so they can be verified incrementally.

## Validation Gates Enforced by `genkit validate`

1. **Referential integrity & symmetry:** no dangling person, family, source, or entry IDs; bidirectional `FAM` ↔ `INDI` links (`FAMC`/`FAMS`).
2. **Independent verification (`verified_by != found_by`):** accepted `parentage`, `identity`, `death`, and `negative_search` hypotheses fail validation if unverified or self-verified.
3. **Negative-search rigor:** empty searches must specify `mode` and bounds (`covered_range` or `query_variants`); accepted `negative_search` claims require at least one `manual_eyes` search with outcome `empty` or `homonyms_only`.
4. **Contradiction resolution:** accepted hypotheses with `evidence_against` require a non-empty `decision_rationale`.
5. **GEDCOM 5.5.1 compliance:** `HEAD.SUBM` pointing to `SUBM`, top-level `0 @S...@ SOUR`, UTF-8 lines ≤255 bytes (`CONT`/`CONC`), zero duplicate/dangling pointers.
6. **Tunnel warning:** flags active lines exceeding the board `timebox_minutes` while other lines have ready queues.

Read `reference/schema.md` for full JSON field definitions.
