# Imperial Russia: Metric Books (Метрические книги)

*Verified: 2026-11. Load when researching pre-1918 births/baptisms, marriages, and deaths/burials in the Russian Empire.*

## Record Structure & Calendars

- **Calendar:** Julian (Old Style) until February 1918 (+12 days in 1800–1899, +13 days in 1900–1918 to Gregorian). Always store `calendar: "julian"` and verbatim `date.raw`; do not assume a 12–13 day offset proves calendar difference without checking the source date.
- **Three sections per year:** Part I — Births & Baptisms (record birth and baptism separately; note godparents/*восприемники*), Part II — Marriages (*бракосочетания*; note *поручители*/witnesses and "first/second marriage"), Part III — Deaths & Burials (cause of death, reported age — drifts ±3–10 years).
- **Two parallel copies:** parish copy (*приходской экземпляр*) and consistory copy (*консисторский экземпляр*), plus marriage banns/inquiries (*брачные обыски*) and extracts (*метрические выписи*). When one series has a lacuna or illegible leaf, check the other.

## High-Leverage Search Tactics

1. **Confirm the parish first:** village → historical uyezd & volost → parish (*приход*). When unclear, check clerical registers (*клировые ведомости*), diocesan reference books (*епархиальные справочники*), or historical gazetteers (`catalog.familio.org`, `nashipredki.com` — treat community indexes as leads and verify call numbers against the archive inventory).
2. **Search marriages backward:** start from the year of the oldest known child and move backward; check the **bride's parish** and alternative confessional registers (Old Believers/*единоверческие*, Lutheran, Catholic, Jewish, Muslim) if absent in the groom's Orthodox parish.
3. **Surnames crystallized late (1850s–1890s for peasants):** earlier entries often list only `given + patronymic + village + estate/owner` (e.g., `Семён Петров` → later `Петровский`). Track **godparent & witness networks** and exact village/household clusters.
4. **Always check opening leaves & headers:** reels and composite files often mix several parishes or mislabel years in catalogs. Verify the year on the actual heading leaf before scanning.

## Catalogs & Digitized Portals (Check ToS Before Use)

| Portal | Scope | Access & Search Layer |
|---|---|---|
| **Regional State Archives** (e.g., `spbarchives.ru`, `donarch.ru`, `garo62.ru`, `archpskov.kaisa.ru` — note legacy HTTP; `fonds.stavarhiv.ru` — **expects `windows-1251` query encoding; UTF-8 silently returns 0!**) | Original inventories (*описи*), digitized images (free or paid day-pass depending on archive), reading rooms, paid copy orders | Varies by archive; check exact inventory & fee before paying for a viewing pass. Run a control query with a known common word before recording an empty catalog search. **`spbarchives.ru` viewer & anti-ban limit:** the page HTML exposes `entityImageId` values, allowing small canvas crops (4 half-pages, no native downloads) — **HOWEVER, NEVER burst-load ~50–100+ images in one sweep** (rapid mass loading triggers anti-scraping protection and **deactivates the user's account**!). Cap batches to **≤15–20 images with pauses**, and always locate the target parish inside composite volumes first via the card annotation (`/infres/-/archive/<archive>/<fond>/<opis>/<delo>`) and sparse leaf probes rather than brute-forcing images. **Pskov KAISA (`archpskov.kaisa.ru`, no login) tip:** search takes 10–20 s to load; parish originals are in `ф. 39`, scanned parish copies (1902–1917, offline) in `ф. 867` (exact years live in *Хронологические рамки* inside each card), 1919–1925 volost ZAGS registers in `ф. Р-3006`, and household books (`ф. Р-2175`) start from 1944 only. |
| **GIS UIAD Rosarkhiv** (`online.archives.ru`) | Federal archives (RGIA, RGADA, RGVIA, etc.) | Free reference catalogs; paid viewing for selected digitized files. |
| **Yandex Archive Search** (`ya.ru/archive/catalog/root`) | HTR-indexed collections from partner archives (e.g., Moscow, Novgorod, Smolensk, North Ossetia) | Always check first whether the target archive/fond is already HTR-searchable here before manual reading. |
| **FamilySearch** (`familysearch.org`) | Catalogs and microfilmed collections for selected provinces | **Check Terms of Use before use:** restricts bulk downloading/scraping, redistribution (including third-party cloud uploads), and Russian Federation territorial access. Verify Full-Text Search availability on permitted collections before manual browsing. **Traps:** (1) `q.groupName=DGS` returning 0 means the reel has **no HTR index** (not that the record is absent); (2) catalog UI truncates entries with >100 films — fetch `/search/orchestration/catalog/<id>` inside a logged-in tab to inspect the full volume list; (3) in the film viewer, thumbnails lazy-load — open via double-click + image-number box and wait ≥4 s after Next before zooming so you do not capture the previous frame. |
| **Community Guides** (`forum.vgd.ru`, `nashipredki.com`, `metrics.tilda.ws/archives-russia`) | Regional inventories, fond pointers, village-to-parish leads | Open web leads only; verify every call number directly with the holding archive. |
