# Manuscript Reading, Context Firewall & HTR/Vision Pilots

## 1. Context Firewall (Why Orchestrators Blow Up)

Loading hundreds of full-resolution archival scans directly into a flagship reasoning model's context causes rapid context saturation, repeated compactions, and massive token waste. Enforce a strict separation:
1. **Fetch != Read:** the Fetcher saves authorized local frames into `inbox/<batch>/` and runs `genkit intake` to produce `manifest.json`, overview strips, and an automatic `searches.jsonl` row.
2. **Screen on Cheap Tier:** a Blind Reader (cheap vision model or local HTR/OCR) scans strips/frames and returns only **structured text** (frame ID, row/entry number, literal reading, reason for match, coverage & illegible frames).
3. **Adjudicate on Cropped Match:** the Judge views **only** zoomed single-entry crops (`genkit crop`) for candidate matches or disputed readings.

## 2. Before Reading Any Unindexed Volume

1. **Check for an existing text layer first:** archive full-text search, national HTR portals, published transcripts.
2. **Build a volume map:** inspect the opening inventory/index leaves (often images 1–10) and record `year -> volume/film -> section frame ranges (births/marriages/deaths or districts/villages) -> summary totals`.
3. **Verify the year on the actual page header:** catalogs frequently mislabel years or mix two years on one reel.
4. **Use binary search inside sorted volumes:** for alphabetical books or numbered leaves, jump by bisection (2–6 hops) and verify the `frame <-> leaf` offset on both sides of inserts or renumberings.
5. **Summary totals** at the end of a section check *completeness of the volume*, not that every entry was read accurately.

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
