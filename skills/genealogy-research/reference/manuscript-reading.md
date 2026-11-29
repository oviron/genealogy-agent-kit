# Manuscript Reading, Context Firewall & HTR/Vision Pilots

## 1. Context Firewall (Why Orchestrators Blow Up)

Loading hundreds of full-resolution archival scans directly into a flagship reasoning model's context causes rapid context saturation, repeated compactions, and massive token waste. Enforce a strict separation:
1. **Fetch != Read:** the Fetcher saves authorized local frames into `inbox/<batch>/` and runs `genkit intake` to produce `manifest.json`, overview strips, and an automatic `searches.jsonl` row.
2. **Screen on Cheap Tier:** a Blind Reader (cheap vision model or local HTR/OCR) scans strips/frames and returns only **structured text** (frame ID, row/entry number, literal reading, reason for match, coverage & illegible frames). **Limit:** cheap vision models frequently drop rare surnames, witness lines, or volost/locality names on decisive cursive rows — treat them as a screening tier, never as sole authority for high-stakes lines.
3. **Adjudicate on Cropped Match (Two-Pair Eyes on Decisive Lines):** the Judge views zoomed single-entry crops (`genkit crop`, coordinates in normalized `0.0..1.0` fractions, not pixels) and sends the same crops to a **clean-context blind partner check** (`partner-run.sh --fresh --image ...`) for decisive witnesses, dates, or disputed names.

## 2. Before Reading Any Unindexed Volume

1. **Check for an existing text layer first:** archive full-text search, national HTR portals, published transcripts.
2. **Build a volume map with 10-frame probes:** inspect the opening inventory leaves (images 1–10) or probe every ~10 frames by section/column headers to isolate only the target section (commonly cutting a 200-frame book down to ~40 target frames).
3. **Verify the year and entry numbering on actual page headers:** catalogs frequently mislabel years, and archival volumes are sometimes filmed **out of entry-number order** (e.g., entries 1–3, then 30–46, then 4–29) — always check entry numbers across boundaries so a displaced block is never missed.
4. **Inspect full spreads before cropping one side:** never scan only the left half of a two-page spread without first confirming that key columns (witnesses, residence, notes) do not carry over to the right page.
5. **Watch browser screenshot budgets:** interactive browser tools that return inline screenshots on every turn flood orchestrator context just like raw `Read` calls (~50–60 MB per 100–120 browser turns). For multi-page reading, stage frames locally with `genkit intake` + blind cheap reader instead of paging through 100 inline browser screenshots.
6. **Use binary search inside sorted volumes:** for alphabetical books or numbered leaves, jump by bisection (2–6 hops) and verify the `frame <-> leaf` offset on both sides of inserts or renumberings.
7. **Summary totals** at the end of a section check *completeness of the volume*, not that every entry was read accurately.

## 3. Screening Techniques That Cut Cost

- **Neighbor / household cluster:** when a locality header is illegible, give the Blind Reader a cluster of 4–6 neighboring families with ages shifted by the year delta — much more reliable than reading one faded heading.
- **Column strips with fallback:** `genkit intake --make-strips` stitches fixed-scale strips (`scale=W:H,setsar=1`) to scan a key column (locality, surname, witnesses). **Limitation:** narrow column strips can miss "of the same village" ditto marks, verso continuations, or mentions in other columns — always grant the reader access to the full frame on any uncertain line.
- **High-contrast single-entry crop:** `genkit crop --x ... --y ... --w ... --h ... --contrast 1.4 --brightness -0.05` isolates one entry cleanly for adjudication and permanent archival storage alongside the full original image.

## 4. Comparative Pilot: Vision Readers vs Local HTR

Do not pick between cheap vision models and local HTR (e.g., CRNN-CTC, TrOCR, Kraken/eScriptorium) from published CER numbers on unrelated corpora. Before investing in a 500+ frame book:
1. Take **40–60 authorized frames** covering a contiguous slice, empty pages, difficult handwriting, and multiple record types (births, marriages, deaths or census layouts).
2. Create ground truth via two independent manual readings with discrepancy resolution; hide known hits from candidates.
3. Compare on the same set:
   - Cheap vision model on strips (with full-frame fallback),
   - Local HTR (line segmentation + model) when volume justifies setup (~750+ frames for 1 h setup; ~1,500–3,000+ frames for 2–4 h setup),
   - Flagship vision model only for uncertain escalations.
4. Measure **recall per record and per frame**, **false positives per 100 frames**, **missed/illegible regions**, **calendar & operator minutes per confirmed citation**, and **cost**. Use CER only for error diagnosis.
5. **Privacy & rights check before external vision APIs:** never send restricted-distribution images or living-person records to third-party APIs without verifying collection rights; use local HTR or manual reading when restricted.
