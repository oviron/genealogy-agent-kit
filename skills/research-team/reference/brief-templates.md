# Worker & Partner Brief Templates (Model-Agnostic)

Place each brief in `team/tasks/T-0001.md`. Workers with write permission save outputs to `team/out/T-0001.md`; read-only workers return the structured report directly in their reply and the Judge saves it to `team/out/T-0001.md`. Keep briefs short, bounded to **one verifiable question**, and explicit about what is already checked.

---

## 1. Cataloger / Archive Scout Brief

```markdown
# Task T-0001 — <one-line question>
Workspace: <abs path>. Read ONLY: `BOARD.md`, `data/hypotheses/<H-ID>.json`, and relevant rows in `data/searches.jsonl`. Do NOT repeat checked sources.

## Known Facts (with citations)
- <fact + entry/source ID>

## Single Question & Acceptance Criteria
Question: <exact question>
Deliverable: archive/repository name, exact call number / catalog ID / collection, years & record section, online availability & fee/access mode, and **at the very top: "What to open first"** (exact volume/film_id/image range).

## Rules
- Publicly accessible catalogs and open web only; do not bypass captchas, logins, or paywalls; do not disable TLS verification.
- First step: verify each required channel (HTTP fetch, web search) with one real probe. If one channel is blocked, complete whatever part works with available channels and report exact errors.
- No living-person PII searches.
- Do NOT edit `people.json`, `families.json`, or run `git commit`.

## Output
Write full log & deliverable to `team/out/T-0001.md` (or return in reply if read-only) plus a ≤10-line summary.
```

---

## 2. Blind Vision Reader Brief (Cheap Model / Clean Context)

```markdown
# Task T-0001 — Blind Reading of Staged Frames
Mode: READ-ONLY. Do NOT browse, download, or modify files.
Input manifest: `<path>/manifest.json` (contains exact frame IDs, strip paths, and any known gaps).

## Targets
- Locality / group: <name + known spelling variants>
- Target individuals: <names, patronymics, approximate ages at document date>
- Neighbor cluster (fallback if heading is illegible): <4–6 neighboring names with shifted ages>
- Known homonyms to distinguish (do not conflate): <names + distinguishing trait>

## Rules
- Check strips first; whenever a line matches, has a ditto mark ("of the same place"), or is unclear, inspect the corresponding full frame before deciding.
- Mark uncertain characters with `[?]`. Never silently modernize spelling.

## Output (return in reply; Judge saves to `team/out/T-0001.md`)
1. Coverage: exact frame IDs inspected, skipped/missing frames, illegible frames.
2. Section/locality headings seen by frame.
3. Matches: `frame_id | row/entry_no | column/role | verbatim reading | match rationale | confidence`.
4. Summary verdict (remember: a reader zero does not prove absence outside inspected frames).
```

---

## 3. Adversarial / Peer Verification Brief (Partner Model)

> **Strict Blind-Reading Rule (Manuscripts & Scans):** When verifying handwritten scans/crops, NEVER paste the Judge's transcription or expected spelling into the prompt **or leak it in the attached `-i` filename** (e.g., `1814-ivanov_crop.jpg`) — priming causes confirmation bias. Run `adapters/generic/partner-run.sh --blind --image ...` (which copies images to neutral `image_01.jpg`, `image_02.jpg` temp files automatically), send ONLY the anonymized crop(s) + neutral locator/questions, collect the blind transcription first, then compare against the Judge's reading and record divergences with `genkit update-entry --append-transcript`.

```markdown
# Task T-0001 — Independent Verification of <H-ID>
Mode: READ-ONLY. Challenge the claim; do NOT rubber-stamp it.
Images attached via `-i` are already in your visual input — do NOT base64-encode or dump them via shell.

## Claim Under Review
Read `data/hypotheses/<H-ID>.json`, its cited `data/entries/<E-ID>.json`, and the cropped image(s) listed in `files` (do not rely on prose summaries).
*(For blind manuscript checks: omit Judge readings from this brief; ask the partner to transcribe the target entry/row verbatim BEFORE opening `E-ID` or `H-ID`.)*

## Check
1. Read the primary image/crop independently (blind first for manuscripts): verify column headers, dates/calendar, names, ages, and locality; mark ambiguous letters with `[?]` and list plausible alternative readings.
2. Test competing explanations: can a homonym, remarriage, different village, or clerical shift explain the record?
3. For negative searches: check `data/searches.jsonl` coverage, gaps, legibility, and search mode (index/model zero is insufficient).
4. Check `BOARD.md` (if red-teaming portfolio): which lines are stalled, which leads were dropped, is tunnel vision occurring?

## Output (return in reply; Judge saves to `team/out/T-0001.md`)
Return: `H-ID | verdict (agree / disagree / needs_more_evidence) | verbatim excerpt & column header | matching & conflicting traits | one decisive next step`.
```

---

## 4. Single-Agent Clean-Context Check (No Second Model Available)

Use when working with only one AI model/client. Launch a **fresh subagent or clean session** that has zero memory of the main conversation, passing ONLY the brief below:

```markdown
# Task T-0001 — Blind Clean-Context Audit of <H-ID>
Mode: READ-ONLY. You have no prior context from the primary session; judge strictly from primary records.

## Files to Inspect
- `data/hypotheses/<H-ID>.json` (ignore any prose outside this file)
- Cited entries: `data/entries/<E-ID>.json`
- Cropped image(s): `<path/*_crop.jpg>` (if any)
- Relevant `data/searches.jsonl` rows (if verifying a negative search)

## Task
1. Transcribe the target entry blindly from the crop (note column headers and uncertain tokens `[?]`).
2. Compare your reading against the statement in `<H-ID>`.
3. Name the strongest competing explanation that has NOT yet been ruled out.
4. Return `agree / disagree / needs_more_evidence` + 1 concrete next check.

(Judge records `verified_by: "clean-context-review"` distinct from `found_by: "primary-session"`.)
```

---

## 5. Source Discovery Sweep Brief (Beyond `packs/`)

```markdown
# Task T-0001 — Source Discovery Sweep for <line> (<place>, <era>)
Mode: READ-ONLY (Open Scout / Partner). Budget: 20–25 min.
Workspace: <abs path>. Read ONLY: `BOARD.md`, `data/sources.json`, and lines for `<line>` in `data/searches.jsonl`. Do NOT repeat already-checked portals.

## Anchor
- Place (current + historical names & jurisdictions): <...>
- Period & social/institutional role: <e.g. 1910–1945, factory worker / railway clerk / merchant / student>
- Question: What surviving collections *outside* our already-checked packs could record this person's life, work, address, press mentions, photos, or burial?

## Scope & Rules
- Search for **record creators & custodians** (municipal/regional/institutional/university/factory archives, digitized newspapers, city/trade directories, regional digital libraries, museums/local history, cemetery databases, photo archives) — NOT generic name-only web searches.
- Check at least 1 custodian/database outside `packs/`.
- Public catalogs & open web only; no paywall/captcha bypass, no leaked databases, no living-person PII.
- Stop after 3–8 strong candidates OR 2 consecutive empty probes.

## Output (return in reply; Judge registers via `genkit add-source --status candidate`)
1. **Top candidate to open first** (custodian, URL/call number, access mode, exact next step).
2. Candidate table: `Title | Kind | Custodian | URL/Call Number | Coverage (place/years) | Text Layer | Access | Why Relevant | Next Step`.
3. Checked & empty/blocked catalogs (exact URL + error/scope) for `genkit log-search --purpose discovery`.
```

---

## 6. Biographical Enrichment Sweep Brief (Full-Life Reconstruction)

```markdown
# Task T-0001 — Biographical Enrichment for <P-ID> (<Name>, <birth–death>)
Mode: READ-ONLY (Open Scout / Partner). Only for deceased, identity-anchored persons (`fact`/`user_reported`/`probable`).
Workspace: <abs path>. Read ONLY: `genkit coverage --person <P-ID> --fan`, `data/people.json` (entry for `<P-ID>`), and relevant `searches.jsonl` rows.

## Target Gaps (Pick 1–2 Concrete Facets)
- Unsearched facets or timeline gap: <e.g. occupation & press 1925–1940; residence in City X>
- Known anchors to distinguish homonyms: <exact patronymic/middle name, birth year, spouse/parents, known address, profession, FAN associates>

## Rules
- Require ≥2 independent identifiers beyond the name before claiming a press/directory hit belongs to `<P-ID>` (state `link_basis`); otherwise mark `homonyms_only` or propose an `identity` hypothesis.
- Separate attested personal facts from general local/institutional context (never claim factory history proves employment).
- Record every named associate/witness/colleague verbatim for `add-entry --mention`.

## Output (return in reply; Judge records via `genkit add-entry` + `genkit add-event`)
1. Verified biographical leads: `Facet | Value | Date | Place | Source/URL | Verbatim Excerpt | Link Basis (≥2 traits) | FAN Mentions`.
2. Ambiguous/homonym hits (kept out of canonical events).
3. Empty/blocked queries (exact strings & scope) for `genkit log-search --purpose enrichment --person <P-ID> --facet <facet>`.
```
