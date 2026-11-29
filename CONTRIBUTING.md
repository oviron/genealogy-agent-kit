# Contributing to Genealogy Agent Kit

Contributions are welcome — especially **regional archive packs** for countries and jurisdictions not yet covered!

## Adding a Regional Pack (No Python Required)

You can add support for any country, province, or language by adding Markdown files under:

```text
skills/genealogy-research/packs/<country-or-region>/
```

Follow [skills/genealogy-research/packs/PACK_TEMPLATE.md](skills/genealogy-research/packs/PACK_TEMPLATE.md):
- Keep each pack file concise (50–120 lines), split by record family (`vital-civil.md`, `religious.md`, `censuses-land.md`, `open-databases.md`, `local-institutional.md`).
- Include historical jurisdiction hierarchies, calendar transitions, naming/transliteration quirks, official URLs, access modes, text-layer status, and verification dates.
- Cover not only vital registers, but also biographical custodians (digitized press, directories, institutional/university/workplace archives, museums, cemeteries).
- **Strict rules:** synthetic examples only (zero real personal data), no captcha/paywall bypasses, no bulk scrapers, no leaked databases, no bundled third-party root CA certificates.

## Contributing to `genkit` CLI or Adapters

- **Zero mandatory runtime dependencies:** everything under `src/genealogy_kit/` must remain pure Python 3.10+ stdlib.
- **Model- & tool-agnostic core:** keep core skills and CLI free of vendor lock-in; client-specific hooks or snippets belong under `adapters/<client>/`.
- **Privacy & compliance:** never weaken `--public` redaction gates or living-person protections.

## Running Checks Locally

```sh
# 1. Unit tests
PYTHONPATH=src python3 -m unittest discover -s tests -v

# 2. Shell script lint
sh -n adapters/generic/partner-run.sh && shellcheck -s sh adapters/generic/partner-run.sh

# 3. Synthetic demo validation & deterministic build check
GENKIT_NO_TELEMETRY=1 genkit --json validate --project examples/synthetic-family
GENKIT_NO_TELEMETRY=1 genkit --json build --project examples/synthetic-family --public --strict --check
```
