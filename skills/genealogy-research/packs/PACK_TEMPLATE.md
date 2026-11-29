# Regional Pack Authoring Template

Anyone can add a regional pack under `skills/genealogy-research/packs/<country-or-region>/` without modifying the core methodology or CLI.

## Pack Structure

Split by **era or record family** (small files, 50–120 lines each) so an agent loads only the single file relevant to the current research question:
```text
packs/<region>/
├── vital-civil.md      # Civil/vital registration, privacy cutoffs, request procedures
├── religious.md        # Parish, church, temple, mosque, or synagogue registers
├── censuses-land.md    # Censuses, tax rolls, property/probate/household books
├── open-databases.md   # Military, press, immigration, cemetery, digitized libraries
└── local-institutional.md  # (optional) Directories, newspapers, universities, factory/guild/museum catalogs
```

## Required Standards for Contributed Packs

1. **Jurisdiction & Calendar Notes:** list historical administrative hierarchy (e.g., county/parish, tehsil/district, guberniya/uyezd/volost) and calendar transitions.
2. **Naming Conventions:** document patronymics, surname adoption eras, script transliteration variants, and common clerical spelling shifts.
3. **Custodian Ladder & Non-Vital Sources:** cover not only vital/church registers, but also where to discover **new** repositories for biographical enrichment (regional/municipal archive portals, digitized local press, city/trade directories, museum/photo collections, cemetery databases, institutional/university/employer archives).
4. **Source Table:** for each portal/archive include: official URL, record types & years, access mode (`open_curl`, `open_browser`, `login_required`, `paid_viewer`, `reading_room_or_inquiry`), searchable text layer status (OCR/HTR/index vs image-only), and **date verified**.
5. **Compliance:** state archive Terms of Service and geographic/copying restrictions accurately. Never include captcha bypasses, bulk scrapers, leaked databases, or bundled root CA files.
6. **No Personal Data:** use synthetic examples only.
