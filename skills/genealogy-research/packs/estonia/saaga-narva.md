# Estonia & Narva (National Archives of Estonia / Rahvusarhiiv)

*Verified: 2026-11. Load when researching ancestors in Estonia, Narva, or border parishes (including Orthodox and Lutheran communities).*

## Key Portals & Search Layers

| Portal | URL | Coverage & Searchability | Access Mode |
|---|---|---|---|
| **Rahvusarhiiv Read&Search (Transkribus)** | `rahvusarhiiv.transkribus.eu` | **HTR full-text search** over digitized **birth** registers | Open web search + IIIF images. Check here FIRST for births! |
| **Saaga (AIS / DGS)** | `www.ra.ee/dgs/` | Digitized images of **marriages, deaths, confession lists (*исповедные*), personal books (*personaalraamatud*), exit permits, and town records** | Free registration & login required; image-only for series not yet in Transkribus. |
| **Estonian Cemetery Registry** | `kalmistud.ee` | Modern and historic burials across Estonian cemeteries (surname search) | Open web form; distinguish post-WWII unrelated homonyms. |
| **DIGAR / DEA Estonian Press & Directories** | `dea.digar.ee`, `digar.ee` | Digitized Estonian & Narva newspapers (1918–1940), city/address directories (`Narva aadressraamat`) | Open browser access; read article text via direct navigation + DOM `innerText` (avoid in-page `fetch` blocked by browser extensions). |

## Practical Traps & Tips

1. **Direct frame navigation, `badshort` check & viewer cadence in Saaga:** open frames directly via `_purl.php?shc=<call_number>:<frame>` (e.g., `EAA.5345.1.101:93`). If `_purl` redirects to `error.php?err=badshort`, the unit is **not digitized** (reading room only) — test `badshort` before planning a scanning block! Editing `idx` or `img` parameters directly in the viewer URL breaks the server hash (`badhash`). Always verify the VAU/Saaga login session is still active before launching a sprint — expired sessions redirect `_purl` to login. Inside a book, step via the page-number input box + Next button (note: zoom resets to 100% on every navigation, and zoom buttons need a 2–3 s pause between clicks) and inspect with **in-viewer region zoom (~0.45 viewport)** rather than native downloads; cap each visual screening batch at **6–7 frames** so screenshots do not bloat the orchestrator context.
2. **Transkribus births != complete coverage:** Transkribus indexes birth registers, NOT marriages or confession lists. Always follow up in Saaga (`EAA.*`) for marriages, parents' origins, and household composition.
3. **Beware misleading archival file titles in Saaga:** files translated or titled as "resident lists" (*списки жителей*) can turn out to be tax declarations rather than household censuses — verify the opening leaf header before drawing negative conclusions.
4. **Orthography & scripts:** search Cyrillic, Estonian/Latin, and German/Swedish transliterations depending on parish confession (Orthodox vs Lutheran) and period (Imperial Russian vs Republic of Estonia 1918–1940).
5. **Check entry numbers & full spreads:** composite registers can have sections filmed out of entry-number sequence, and marriage columns often span both left and right pages.
6. **Distinguish one individual's presence from the whole household:** finding one relative as a witness or godparent in a town register proves only *that person's* presence on that date, not that the parents still lived there — verify separately via marriages and confession lists.
