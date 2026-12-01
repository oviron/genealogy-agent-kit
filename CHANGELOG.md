# Changelog

All notable changes to `genealogy-agent-kit` are documented in this file.

## [0.2.5] - 2026-12-01

Safety & blind-verification hardening release from Sprint 10 (`236.4` min, `+16` persons, `0` validation errors).

### Anti-Ban & Blind-Reading Safeguards
- **Archive viewer rate-limiting & anti-ban guard (`access-and-privacy.md` & `packs/ru-empire/metric-books.md`):** explicitly bans burst-loading ~50–100+ page images per minute on authenticated archive portals (`spbarchives.ru` and similar viewers deactivate accounts as anti-scraping protection). Caps batches to ≤15–20 images with pauses and requires locating sections via catalog card annotations and sparse probes.
- **Blind image anonymization (`adapters/generic/partner-run.sh --blind`):** new POSIX-shell `--blind` flag (implies `--fresh`) automatically copies attached `--image` crops into a temporary directory under neutral names (`image_01.jpg`, `image_02.jpg`, ...), prints the mapping to `stderr` for the Judge, and cleans up on exit — preventing expected surnames/patronymics in crop filenames from leaking into blind partner readings (`research-team` SKILL & brief templates updated accordingly).

## [0.2.4] - 2026-12-01

Person-level balance & blind-spot detection release preventing multi-sprint skew toward a few "hot" individuals while quieter deceased relatives remain at zero entries and zero searches.

### Person-Level Balance & Privacy-Safe Detection
- **Burial confirms deceased status (`validate.has_confirmed_death`):** an attested `burial` (with non-empty `date` or `place`) now counts alongside `death` so deceased relatives with a known grave/urn but unknown death date are no longer treated as `living: "unknown"` and silently dropped from `genkit coverage`.
- **Blind-spot ranking in `genkit coverage`:** adds `under_researched_people` (top 15 adult deceased persons ranked by deterministic `neglect_score` combining `0–1` entries, `0–1` direct searches, `0` cited events, missing vital milestones, and structural spouse/parent role; excludes confirmed infant deaths) plus `unknown_living_review` (local-only list of `living: "unknown"` seniors born ≥95 years ago to verify `--living false` without weakening `--public` redaction). Enriches each person row with `entries_count`, `direct_searches_count`, `cited_events_count`, and `missing_vital`.
- **Automatic surfacing in `genkit next` & `BOARD.md`:** `genkit next` now returns `blind_spot_people` (top 5) and `unknown_living_review`, and private `BOARD.md` (injected automatically after every context compaction) renders a compact `## Blind Spots — Under-Researched Deceased People` table so neglected ancestors never disappear from view.
- **Methodology (`genealogy-research` & `discovery-and-biography.md`):** adds the **Person-Level Balance Rule** (dedicate ≥1 block per sprint/cycle to top `under_researched_people`, and pass `--person <PID>` to `genkit log-search`).

## [0.2.3] - 2026-12-01

Polish & hardening release from a 6-hour continuous multi-agent marathon sprint (`366.8` wall-clock minutes, `107` searches, `0` validation errors, `20` `update-entry` calls).

### CLI & Validation Fixes
- **Strict `files` validation on `add-entry` & safe reporting in `validate`:** `store.add_entry` now rejects bare strings in `files` (requiring `{path, ...}` objects with an actionable error message), and `genkit validate` reports malformed legacy `files` entries as `INVALID_MEDIA_ENTRY` naming `<E-ID>.files[i]` instead of crashing with `AttributeError`.
- **Automatic output extension in `genkit crop`:** when `--output` omits a file extension, `genkit crop` inherits the input image's extension (defaulting to `.jpg`) before appending `_crop`, preventing `ffmpeg` format errors.
- **Date qualifier parsing in `genkit add-person` & `add-event`:** strings like `ABT 1788`, `~1850`, `ca. 1820`, `BEF 1910`, `AFT 1895`, or `BET 1880 AND 1885` are now automatically parsed into structured `kind` (`estimated` / `before` / `after` / `range`) and clean `value` / `from` / `to` instead of `kind: "exact"`.

### Methodology & Regional Packs
- **`genealogy-research`:** always cross-check queued `ready_queue` steps against `data/searches.jsonl` and `data/sources.json` (by call number, address, or volume/years) before starting a pass or Source Discovery to avoid re-scanning already-covered volumes.
- **`packs/ru-empire` & `packs/ru-soviet`:** added FamilySearch `/search/orchestration/catalog/<id>` tip for catalog records with >100 films, direct `curl` image URL pattern for NLR *Ves Leningrad* (`vivaldi.nlr.ru/<book_id>/page/<n>/image/235`), and Pskov KAISA (`archpskov.kaisa.ru`) fond structure (`ф. 39`, `ф. 867`, `ф. Р-3006`, `ф. Р-2175`).

## [0.2.2] - 2026-11-30

Bugfix & prevention release ensuring vital events (`birth`, `death`, `burial`) never get buried inside `events[]` and dropped from `tree.html` year spans, `people.md` headers, or living-person status.

### Fixes & Guardrails
- **Automatic vital-event routing (`store.add_event` & `genkit add-event`):** primary vital events (`BIRT`/`DEAT`/`BURI` or `type`/`category` in `birth`/`death`/`burial`, excluding secondary memorial plaques with `gedcom_tag=EVEN`) are now automatically merged into top-level `person.birth` / `person.death` / `person.burial` instead of creating orphaned entries in `events[]`, and `death`/`burial` automatically sets `living: false` when `living` was `unknown`.
- **Entry citations on `genkit add-person`:** added repeatable `--entry E-XXXX` to `add-person` (attaching to `person.source_entries` and any `--birth-*`/`--death-*`/`--burial-*` passed, with merge-safe citation preservation).
- **Validation guard (`VITAL_EVENT_IN_EVENTS`):** `genkit validate` now warns whenever a legacy or manually edited `people.json` has a primary `birth`/`death`/`burial` event trapped inside `events[]`.
- **Rich vital rendering (`html_export` & `gedcom_export`):** `tree.html` card headers now display `value` alongside date/place on `Birth`/`Death`/`Burial`, and local GEDCOM preserves vital `value` notes cleanly without duplicating `1 DEAT`/`1 BURI`.

## [0.2.1] - 2026-11-30

Sprint 8 follow-up release (`5` hypotheses closed, `0` opened, `0` validation errors) addressing blind manuscript verification, entry-card updates, cycle rotation, and archive keepalive edge cases.

### CLI & Board Rotation Improvements
- **New `genkit update-entry` command:** update canonical `data/entries/E-XXXX.json` cards without manual JSON edits — supports `--transcript`, repeatable `--append-transcript` (for recording blind partner readings alongside the initial transcript), `--verified-by`, repeatable `--add-mention` (using named or positional syntax with auto-incremented `M#` IDs), repeatable `--add-file` (`path` or `path|role`), and `--note` / `--append-note`.
- **Automatic rotation-cycle advancement (`genkit log-search --minutes` & `genkit next --reset-cycle`):** when all active ready lines (`≥2`) complete a turn in the current cycle (`cycle_complete: true`), `log-search --minutes` automatically advances `rotation_cycle`, resets `current_block_minutes` on active lines (preserving `total_minutes`), and emits `cycle_advanced` so multi-hour sprints do not halt early while offline lines remain blocked. `genkit validate` distinguishes completed rotation cycles (`ROTATION_CYCLE_COMPLETE`) from true tunneling (`TUNNEL_TIMEBOX_EXCEEDED`).

### Methodology, Packs & Guardrails
- **Strict blind manuscript verification (`research-team`):** explicitly forbids pasting the Judge's transcription or expected names into manuscript verification briefs (eliminating confirmation bias), and instructs partners not to base64-dump `-i`-attached images via shell.
- **Session keepalive + anti-bot exclusion (`access-and-privacy.md` & `packs/ru-soviet`):** documents the 4-minute in-tab keepalive timer for login-gated archive portals (`spbarchives`, `FamilySearch`, `Saaga`, `Yandex`) and explicitly excludes anti-bot portals like `pamyat-naroda.ru` (where root pings return `401` and trigger security captchas).
- **Field archive tips (`packs/ru-empire` & `packs/ru-soviet`):** adds the `spbarchives.ru` HTML `entityImageId` + fixed-canvas batching tip (~10× faster than page clicking, no downloads) and notes that scanned Pamyat Naroda award sheets mask birthplace/family-address columns (summary-card birthplaces without primary scan support must be treated as secondary/unverified).

## [0.2.0] - 2026-11-30

Hardening release based on lessons from a 4-hour multi-agent autonomous sprint (`97` searches, `121` biographical events, `14` independently verified hypotheses).

### CLI & Telemetry Improvements
- **Named `--mention` syntax & age guard (`genkit add-entry`):** supports unambiguous `role=...;name=...;person_id=...;age=...;place=...;link_basis=...` (fully backward-compatible with legacy positional `|`) and rejects shifted/non-numeric `age_reported` values (such as street addresses accidentally shifted from an omitted `person_id`).
- **Hard-cap rotation signal (`genkit log-search --minutes`):** when a line crosses its timebox and another active line has a ready queue, returns an explicit `rotation_required` object (`switch_to`, `next_step`, `hard_cap_minutes`, `hard_cap_exceeded` at `1.5× timebox`).
- **Wall-clock vs parallel effort telemetry (`genkit report-telemetry --since`):** adds a `timing` block separating `wall_clock_minutes` from `logged_effort_minutes_total`, `logged_effort_by_actor`, and `empty_search_minutes_share`, plus `hypotheses.sprint_opened` / `hypotheses.sprint_closed` churn metrics.

### Methodology, Packs & Guardrails
- **`genealogy-research`:** check incoming archive/civil-registry replies at sprint start; enforce the `1.5× timebox` hard rotation cap when another line has autonomous work; prioritize closing open hypotheses over spawning unbounded leads.
- **`access-and-privacy.md` & `packs/ru-empire`:** immediate 1-line user alert on browser extension disconnect (never let logged-in/paid tabs sit idle until sprint end); filter heavy DOM pages inside JS before returning to context; run a known-word control query on legacy catalogs before logging empty results (e.g., `fonds.stavarhiv.ru` requires `windows-1251` and silently returns zero on UTF-8).
- **`genealogy-records` & `research-team`:** warn against hiding CLI errors behind `| grep` without `pipefail`; commit completed logical blocks roughly every 20–30 minutes instead of per-entry micro-commits.

## [0.1.0] - 2026-11-29

First public open-source release, battle-tested across 6 live multi-agent archival sprints.

### Core Skills & Multi-Agent Protocol
- **`genealogy-research`**: country-, culture-, and model-agnostic GPS (Genealogical Proof Standard) methodology, calendar & naming preservation, manuscript reading & context firewall, and ToS/privacy compliance.
- **Source Discovery & Full-Life Biography (`reference/discovery-and-biography.md`)**: 8-level universal custodian ladder for discovering repositories outside `packs/` (press, directories, institutional/factory/university archives, museums, cemeteries), 12 biographical facets, two-identifier rule for press mentions, and FAN club workflow.
- **`genealogy-records`**: canonical JSON/JSONL workspace contract and deterministic export pipeline.
- **`research-team`**: model- and tool-agnostic multi-agent blackboard (`BOARD.md`, `data/hypotheses/`, `team/tasks/`), persistent partner thread rollover, batch clean-context adversarial verification with attached image crops, and Discovery/Enrichment sweep briefs.
- **Regional packs**: `ru-empire`, `ru-soviet`, `estonia`, plus `PACK_TEMPLATE.md` for contributing any country or region.

### Zero-Dependency CLI (`genkit`, Python 3.10+ stdlib)
- **Workspace & onboarding**: `init`, `configure`, `status`, `doctor`, `install-adapter` (Claude Code & Claude Desktop hooks + pinned-model subagents).
- **Anti-tunneling portfolio board**: `next`, `board-update` (repeatable `--push-step` / `--remove-step`, `--clear-queue`, `--reset-block`).
- **Evidence & full-life data**: merge-on-update `add-person` (with burial flags) and `add-source` (with discovery `status`, `kind`, `coverage`, `text_layer`, `discovered_via`), `add-entry` (with repeatable `--mention` for FAN tracking), `add-event` (12 facets, deduplication, citation enforcement), `add-hypothesis`, `update-hypothesis` (add/remove evidence & search refs), `verify-hypothesis` (`verified_by != found_by`).
- **Coverage, searches & imaging**: `log-search` (with `--purpose`, `--person`, `--facet`, `--found-source`, `--minutes`, and `over_timebox` signal), `coverage` (biographical facet matrix, timeline gaps, unexploited candidate sources, recurring FAN associates), `intake` (gap/MD5 duplicate detection & strip stitching), `crop` (normalized `0..1` frame fractions).
- **Deterministic exports & privacy**: `validate` + `build` generating GEDCOM 5.5.1 (`tree.ged`), interactive single-file explorer with Timeline & Biography (`tree.html`), `people.md`, `sources.md`, `BOARD.md`, and `sources/README.md`. `--public` mode strictly redacts living/unknown persons, strips event notes and living-touching events/recent unlinked third-party mentions, and omits internal research logs.
- **Migration & zero-PII telemetry**: `import-gedcom`, `import-scans`, `log-friction`, `report-telemetry --since <ISO>`.

### Client Adapters
- `adapters/generic/partner-run.sh`: POSIX shell read-only partner runner supporting Codex (`-i` multi-image verification + `--skip-git-repo-check`), Claude Code, or any custom CLI via `GENKIT_PARTNER_CMD`.
- `adapters/claude-code/`: context-firewall image hook, derived-file edit guard, post-compaction `BOARD.md` injector, and 3 pinned-model agents (`scan-reader`, `archive-scout`, `evidence-adversary`).
- `adapters/codex/` and `adapters/antigravity/`: ready-to-paste rule snippets.
