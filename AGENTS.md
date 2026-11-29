# Genealogy Agent Kit

Open-source cross-agent toolkit for evidence-first genealogical research:
Agent Skills (`skills/`), deterministic zero-dependency Python CLI (`genkit`),
regional archival source packs, and thin client adapters (`adapters/`).

## Repository Map

- `skills/genealogy-research/` — GPS-aligned research methodology + regional `packs/`.
- `skills/genealogy-records/` — evidence-first canonical data model + `genkit` CLI workflow.
- `skills/research-team/` — domain-agnostic multi-model blackboard & verification protocol.
- `src/genealogy_kit/` — zero-dependency Python 3.10+ package exposing `genkit`.
- `adapters/` — client-specific guardrails (`claude-code` hooks/agents, `codex`, `antigravity`).
- `examples/synthetic-family/` — synthetic demo workspace with zero real PII.
- `tests/` — stdlib `unittest` suite (also pytest-compatible).

## Non-Negotiable Boundaries

- **Zero personal data:** never commit real family trees, living-person PII, session logs, or scans into this repository. Use synthetic examples only.
- **Zero mandatory dependencies:** `src/genealogy_kit/` must run on Python 3.10+ standard library alone (`PYTHONPATH=src python3 -m genealogy_kit ...`).
- **Archive Terms & Privacy:** never ship ToS-violating bulk scrapers, captcha bypasses, VPN/relay hacks, or bundled third-party root CA certificates.
- **Derived files are generated:** `tree.ged`, `tree.html`, `people.md`, `sources.md`, `sources/README.md`, `BOARD.md` are produced solely by `genkit build`.

## Verification Commands

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m genealogy_kit validate --project examples/synthetic-family
PYTHONPATH=src python3 -m genealogy_kit build --project examples/synthetic-family --public --check
sh -n adapters/generic/partner-run.sh
```
