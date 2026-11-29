# 20th-Century Russia & USSR: House Books, Burials, Rural Books & ZAGS

*Verified: 2026-11. Load when bridging 20th-century urban or rural families back to 19th-century origins.*

## 1. Urban House Books (*Домовые книги*) — The XX → XIX Century Bridge

Municipal house books (held in regional/city state archives, such as `spbarchives.ru` for St. Petersburg/Leningrad) often yield more progress in one hour than days of general searching because a single registration entry lists:
- exact **birthplace** (village, stanitsa, district, town) and birth year/date,
- occupation & workplace,
- previous address ("arrived from...") and departure ("evacuated / drafted / moved to..."),
- household members at the same apartment.

**Workflow before paying for a viewing day-pass:**
1. Search the archive catalog systematically (respecting portal terms and rate limits) for all known family addresses and neighboring years. **Portal tip (`spbarchives.ru`):** fond prefixes in catalog URLs must use **Latin** letters (e.g., `R-7965`, not Cyrillic `Р-7965`, which returns an empty page without `entityId`); non-digitized units open as `0/0`.
2. Distinguish **free** collections (e.g., re-evacuation files or burial books where open) from **paid** collections before purchasing a day-pass.
3. Build a prioritized target list of exact call numbers; state the exact fee to the user before purchase.
4. Use **binary search** inside alphabetical house books (rough Cyrillic anchor: `А` ≈ 6%, `К` ≈ 35%, `Р` ≈ 60%), then sort by date within the letter.

## 2. Cemetery & Burial Registers

- Digitized burial books give death date, age, last address, civil death certificate number, cause, and sometimes plot/path (*дорожка*) and requester (*заказчик*).
- **Alphabetical burial registers are chronological within each surname letter:** jump directly to the letter section, then binary-search by date — 2–4 zoomed viewer frames per book are enough to verify a target month without triggering browser downloads.
- **Always read the column header!** Clerks sometimes shifted plot descriptions into an adjacent empty column (such as gravedigger's name); treat shifted entries as provisional until corroborated by a burial card or cemetery registry.
- Log exact alphabetical and date gaps in the register series before recording a negative burial search.

## 3. Rural Soviet Households (*Похозяйственные книги*)

For rural families in the USSR (from the 1930s onward):
- Locate *похозяйственные книги* of the rural council (*сельсовет*) in the **municipal archive** (or its successor) by village and period.
- They list household head, family members, birth years, kinship, occupation, and departure/death notes. Corroborate dates with civil ZAGS acts and check regional access restrictions (privacy window).

## 4. Civil Registration (ZAGS) & Official Archive Inquiries

Prepare draft inquiries in `requests/` **early** (in parallel with online research) as soon as you know the question, holding agency, and date range:
- **ZAGS (1918–present):** marriage, birth, and death certificates/extracts (*справки с иными сведениями* — explicitly request *иные сведения* for parents, maiden names, birthplaces, and addresses!). Require proof of kinship chain from the user (often filed via Gosuslugi / MFC).
- **Military / Personnel / Party Archives:** TsAMO (officer cards *УПК* and personal files), RGVA (Red Army 1918–1940), RGVIA (WWI — check current inquiry availability before drafting), regional party archives (Komsomol/CPSU personal files often contain detailed autobiographies), RGALI / TsGALI (arts/literature/stage personnel files — tip: in RGALI online inventory views, adding `elementsOnPage=200` or `elementsOnPage=500` to the query URL displays an entire alphabetical section in one page instead of paging through dozens of screens).
- **Regional archive portals without self-registration:** some regional AIS/EGIS portals (e.g., Ryazan EGIS ANRO) have no online self-registration form and return errors on guest catalog searches — verify access terms early, log `access_blocked`, and pivot immediately to an email/written account request or alternative published sources instead of retrying broken web forms.
- **Always include:** exact known facts, archival call numbers if known, request to quote fees in advance, and zero unnecessary living-person passport numbers until the user submits personally.
