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

```markdown
# Task T-0001 — Independent Verification of <H-ID>
Mode: READ-ONLY. Challenge the claim; do NOT rubber-stamp it.

## Claim Under Review
Read `data/hypotheses/<H-ID>.json`, its cited `data/entries/<E-ID>.json`, and the cropped image(s) listed in `files` (do not rely on prose summaries).

## Check
1. Read the primary image/crop independently: verify column headers, dates/calendar, names, ages, and locality.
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
