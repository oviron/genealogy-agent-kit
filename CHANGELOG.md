# Changelog

All notable changes to `genealogy-agent-kit` are documented in this file.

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
