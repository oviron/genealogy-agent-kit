# Source Discovery, Full-Life Biography & FAN Club (Country-Agnostic)

Never limit research to portals pre-listed in `packs/`, and never stop at birth/marriage/death dates. A complete family history reconstructs **how the person actually lived** — where they lived and moved, what they worked on or studied, what newspapers/books/directories/photos recorded about them, and who stood beside them (FAN club) — while keeping GPS rigor intact.

## 1. Source Discovery (Hunting Repositories Beyond `packs/`)

### Golden Rule: Search for **Record Creators & Custodians**, Not Just Names
Typing a surname into generic web search drowns you in homonyms and recycled online trees. Instead, start from an **anchor**: `(historical place name + era + social/institutional role)` and ask:
> *"Which institution created records about someone in this role/place/period, and who holds those records today?"*

### Universal Custodian Ladder (Works in Any Country Without a Regional Pack)
Walk levels relevant to the anchor, using **historical place names and local-language archival terms**:

| Level | Typical Record Creators & Custodians | What They Reveal |
|---|---|---|
| **1. National & State Archives** | Union catalogs, national archive portals, military/personnel/pension/immigration archives | Service files, censuses, migration, national awards, state employees |
| **2. Regional / Provincial Archives** | Provincial/oblast/county/state archives, ecclesiastical consistories, land registries | Vital/church registers, tax/revision rolls, court/notary/probate files |
| **3. Municipal & Local Archives** | City/town/rural council archives, housing offices, voter & tax rolls | House books, rural household books, municipal permits, school rolls |
| **4. Institutional & Workplace** | Factories, railways, theatres, universities, schools, hospitals, guilds, trade unions, professional chambers | Personnel files, student rosters, payrolls, alumni yearbooks, trade licenses |
| **5. Libraries & Digitized Press** | National/regional digital libraries, digitized local newspapers, city/telephone/trade directories, patents, dissertations | Press mentions, obituaries, reviews, street addresses, business listings, photos |
| **6. Museums & Local History** | Local museums (*краеведение*), heritage societies, oral-history projects, archival photo collections | Photographs, memoirs, factory/village histories, unpublished inventories |
| **7. Cemeteries & Memorials** | Municipal burial registers, cemetery databases, monument/grave photo projects, war memorials | Exact death/burial date, plot, grave photo, family plots (co-burials!) |
| **8. Community & Diaspora** | Genealogical societies, diaspora press, parish newsletters, open scholarly datasets | Finding aids, transcriptions, migration chains (treat compiled trees as leads only) |

### Discipline & Stop Rules (Prevent Aimless Googling)
- **Trigger on concrete events:** (a) starting a new line, (b) `genkit next` flags `lines_needing_queue_prep`, (c) a line hits its timebox or dead-end, or (d) a **new anchor** appears (new city, workplace, school, unit, parish, or profession).
- **Mandatory off-pack probe:** on every Discovery block, test **at least one** plausible custodian/database *outside* `packs/`.
- **Strict budget:** **20–25 minutes** per line per sprint; register **up to 3–8** prioritized candidate sources via `genkit add-source --status candidate --kind <kind> --discovered-via <channel> --line <line>`; push concrete next checks to `ready_queue`; log the discovery pass via `genkit log-search --purpose discovery --mode catalog_only --outcome sources_found --found-source S0001 ...` (or `empty` / `access_blocked`).
- **Stop early** after 2 consecutive probes with no new repository or once an actionable next step is queued. Re-run only when a new anchor appears.
- **Compliance:** open public catalogs, libraries, press, and official archives only — never leaked databases, paywall bypasses, or living-person doxxing.

## 2. Full-Life Biographical Reconstruction

Run biographical enrichment on **deceased / identity-anchored persons (`fact`, `user_reported`, or `probable`)** — never enrich an unverified `lead` (that amplifies homonym noise).

### Fixed Universal Facets (`genkit add-event --category <facet>`)
1. `residence` (`RESI`) — street addresses, apartments, villages, moves, evacuations.
2. `occupation` (`OCCU`) — trades, employers, factories, positions, business licenses.
3. `education` (`EDUC`) — schools, universities, diplomas, specializations.
4. `service` (`EVEN`) — military, civil, or public service, units, ranks.
5. `religion_community` (`RELI`) — confession, parish/congregation, civic/union/party memberships.
6. `property_legal` (`PROP`) — land, real estate, probate/wills, court/notary acts.
7. `press` (`EVEN`) — newspaper mentions, notices, articles, reviews, obituaries.
8. `honors` (`EVEN`) — awards, medals, patents, publications, titles.
9. `migration` (`IMMI`/`EMIG`) — relocations, passports, border/passenger lists, displacement.
10. `burial` (`BURI`) — cemetery, plot, grave photo, monument inscription.
11. `media` — portraits, group photos, document scans.
12. `associates` — FAN club captured via `entry.mentions`.

Run `genkit coverage --person P0001 --fan` (local/private only) to spot **unsearched facets**, **timeline gaps ≥10 years**, **candidate sources never searched**, **under-researched deceased people (`under_researched_people` — blind spots with 0–1 entries/searches)**, **unknown-status seniors (`unknown_living_review`, born ≥95 years ago)**, and **recurring FAN names**. Never chase a 100% score — `searched_empty` is a valid, honest outcome. Always pass `--person <PID>` to `genkit log-search` when searching for a specific individual so per-person balance tracking stays accurate.

## 3. GPS Guardrails for Press, Context & FAN Club

- **Attested fact vs historical context vs hypothesis:**
  - *Attested event* (`genkit add-event --entry E-XXXX`): directly states the person lived/worked/appeared there.
  - *Historical context* (e.g. "the factory employed 2,000 workers in 1925"): belongs on the **place** or **source** (or clearly labeled as context in `bio_notes`), **never** as a `fact` event on the person.
  - *Inference / ambiguous match*: stays in `data/hypotheses/H-XXXX.json`.
- **Two-identifier rule for press & directories:** a name match alone in a newspaper or city directory proves nothing. Require **at least two independent identifiers** beyond the name (address, exact patronymic/middle name, age/birth year, occupation/workplace, named relative, or FAN associate) and record `link_basis` in `--mention`. Otherwise log as `homonyms_only` or open an `identity` hypothesis.
- **Beware reprints & OCR duplicates:** two newspaper notices reprinting the same wire item share one provenance — count them as one source, not independent corroboration.
- **FAN Club without tree bloat:** record witnesses, godparents, neighbors, colleagues, and co-residents via `genkit add-entry --mention "witness|Name||age|place"`. Do **not** create stub `P-ID` persons for every witness; promote an associate to a full `P-ID` only when they recur across ≥2 independent entries (`genkit coverage --fan`) or directly test a research hypothesis.
- **Living-person privacy:** never run discovery or biographical enrichment on living or `unknown`-status persons. Public exports (`--public`) automatically hide `events[].note`, living-touching events, and recent (<100 yr) entries with unlinked third-party mentions.
