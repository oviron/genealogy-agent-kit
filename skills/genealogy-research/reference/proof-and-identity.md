# Proof, Identity, Calendars & Negative Evidence

## 1. Genealogical Proof Standard (GPS) in Practice

Before accepting a contested relationship, date, or identity merge, satisfy five checks:
1. **Reasonably exhaustive search** across relevant repositories, jurisdictions, and time spans.
2. **Complete, accurate source citations** (repository, collection/fond, volume/film_id, leaf/side, image/frame, entry number, stable URL if available).
3. **Analysis & correlation** distinguishing:
   - *Source* (original vs derivative vs authored summary);
   - *Information* (primary eyewitness vs secondary informant, e.g., reported age at death/marriage);
   - *Evidence* (direct vs indirect vs negative relative to the specific question).
4. **Resolution of conflicting evidence** (explicit rationale explaining discrepancies, never silent erasure).
5. **Soundly written conclusion** recorded on `data/hypotheses/H-*.json`.

A scan, an online index, and a machine transcription of the same record share **one** provenance line — they do not independently corroborate each other.

## 2. Identity & Homonym Traps

Never treat a matching name as proof. Treat every cross-document merge as a hypothesis with competing explanations:
- **Direct filiation formula** ("son of X", "daughter of Y") proves how the clerk named the parent *in that entry*; linking that parent to a person in another volume still requires correlation (locality, household cluster, age window, spouse, witnesses).
- **Addresses:** match **apartment / household number + date**, not street name alone (street renumbering and multiple corner buildings cause false merges).
- **Witness / godparent / sponsor networks (FAN club — Friends, Associates, Neighbors):** repeated pairs are strong supporting signals, not automatic proof — neighbors often sponsored multiple unrelated families. Always check marital status and possible remarriage.
- **Naming evolution & orthographic drift:** record `name_as_written` verbatim. Account for patronymics crystallizing into surnames, maiden vs married surnames, clan/house names, transliterations across scripts (Cyrillic/Latin/Arabic/Devanagari/CJK), and clerical typos.
- **Place renamings & homonymous villages:** assign a distinct `L-ID` to each physical place; store attested names with dates and jurisdiction intervals (`parish`, `county`, `district`, `province`, `tehsil`, `uyezd`, `volost`). The first attested occurrence of a new name does not prove the exact renaming date.
- **Check column headers!** Two readers confirming a word in the wrong column (e.g., gravedigger's column vs grave-plot column) produce a false confirmation.

## 3. Calendars & Age Arithmetic

- Store `date.raw` verbatim alongside `calendar` (`gregorian`, `julian`, `hebrew`, `hijri`, `french_republican`, or custom) and `kind` (`exact`, `estimated`, `range`, `before`, `after`, `unknown`).
- A 12- or 13-day difference in 19th/20th-century records suggests Old Style (Julian) vs New Style (Gregorian), but verify against the jurisdiction's calendar transition date rather than assuming.
- Reported ages drift (±3–5 years for adults, up to ±10 years for elders). Compute a `range` or `estimated` claim with explicit rationale rather than writing a fabricated exact birth year.
- When linking across periodic censuses/revisions, verify age deltas against the exact years between enumerations and cross-check household neighbors.

## 4. Negative Evidence Rules

Absence of a record is only meaningful with **explicit boundaries**:
- Always log: `intended_range`, `covered_range`, `gaps` (missing frames, illegible leaves, restricted items), `query_variants`, and `mode` (`manual_eyes`, `vision_reader`, `htr`, `fulltext_index`, `catalog_only`).
- Distinguish five different outcomes: **index zero**, **model zero**, **access blocked / film restricted**, **catalog lacuna**, and **manual page-by-page negative**.
- Absence becomes negative evidence only when you explain *why* the record would be expected in that specific volume/register under the tested hypothesis (e.g., marriage might occur in the bride's parish or another confessional register).
- Never claim "earliest known occurrence" in prose notes without re-checking when earlier records surface; let `genkit build` reflect canonical dates.
