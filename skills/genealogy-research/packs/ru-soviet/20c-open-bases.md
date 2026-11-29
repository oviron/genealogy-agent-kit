# 20th-Century Russia & USSR: Open Databases & Press

*Verified: 2026-11. Load during the initial wide sweep (XX century) — most of these are publicly browsable open portals. Always respect site Terms of Service, rate limits, and captchas.*

## High-Yield Open Sources (Sweep First)

| Source | URL | Best For | Access Notes |
|---|---|---|---|
| **Podvig Naroda** | `podvignaroda.ru` | WWII awards, award citations (*наградные листы* with rank, unit, service start, wounds) | Independent public portal covering WWII award files — check in parallel with Pamyat Naroda. |
| **Pamyat Naroda** | `pamyat-naroda.ru` | WWII service cards, awards, officer cards (*УПК*), casualty & recruitment records | Browser captcha frequent (user handles interactively); open every document inside a person card (summary fields drop addresses & next-of-kin). **Trap:** an award badge counter like `(2)` often sums the award order row AND the TsAMO card-index row for the *same* award — always verify order numbers and dates before claiming multiple awards! |
| **OBD Memorial** | `obd-memorial.ru` | WWII casualty lists, POW cards, notification journals (*извещения* name next-of-kin & home address!) | Full-text query supports birthplace/locality + surname. **Absence in OBD does not prove survival** without independent evidence. |
| **WWII Leningrad Blockade & Evacuation** | `evacuation.spbarchives.ru`, `medal.spbarchives.ru`, `visz.nlr.ru/blockade` | Evacuation cards (show whole evacuated family + address), Leningrad Defense Medal cards (**personal card lists exact apartment address!**), Blockade books of memory | Public web portals; check portal terms and throttle requests politely (`visz.nlr.ru` holds server-side session state per search). |
| **Political Repressions** | `ru.openlist.wiki`, `visz.nlr.ru/person` | Repression memory books, biographical leads, places of arrest/birth | Check spelling variants explicitly. |
| **WWI Heroes** | `gwar.mil.ru`, `1914.svrt.ru` | WWI casualty lists, St. George crosses, regiment/district/village of origin | Verify TLS with OS trust store; check regiment/village carefully against homonyms. |
| **Finnish National Archive POW Dataset** | Zenodo record `12793574` (`Suomi, sotavangit ja ihmisluovutukset 1939–1955`) | Soviet POWs in Finland: camps, transfers, occupation, fate | Open downloadable XLSX; query by **Latin transliteration** (e.g., `Petrov`, `Sokolov`). Always distinguish *last known camp* from proven *place of death* (follow up via Kansallisarkisto `Ed` series). |
| **Yandex Archive Search (Press)** | `ya.ru/archive` (Periodicals tab) | Soviet newspapers 1920s–1960s (especially arts, sports, science, regional press) | Check coverage limits (some regional/city papers are absent); respect rate limits and captchas. In a logged-in browser tab, the OCR column transcript is exposed directly in the DOM (a single JS text lookup extracts the exact paragraph cleanly; unauthenticated CLI scouts typically hit `HANDOFF_TO_FETCHER`). |
| **Libraries & Patents** | `rusneb.ru` (NEB), RSL (`rsl.ru`), Google Books snippets, `vivaldi.nlr.ru` (city directories), FIPS patents | Dissertations, textbooks, city directories, patents, regional press (`pskovbook.ru`, `rounb.ru`, `skunb.ru`, `prlib.ru`, `elib.shpl.ru`) | Search by workplace/profession from user testimony; account for OCR errors in digitized city directories. **NLR "Ves Leningrad" (1922–1935) tip:** OCR-zero for a rare surname is unreliable (volumes often miss names that are visibly printed) — use the master index `oglav.php` (gives starting image per letter across all volumes in 1–2 hops) or search an adjacent common surname, then read by eyes; a 12-year directory sweep yields a full address timeline in ~30 min. |

## Search Discipline for 20th-Century Russian Names

- **Test orthographic variants explicitly** (`е/ё/э`, `а/о`, `ь`, `и/ы`, `ш/щ`, phonetic shifts like `Соколов/Саколов`, `Фёдоров/Федоров`, `Смирнов/Смернов`, `Петров/Петроф`) — portal fuzzy search misses them.
- **Sibling discovery trick:** search `surname + patronymic` *without* a given name in military/evacuation databases to uncover brothers/sisters who confirm the parents' birthplace.
- **Address-key rule:** apartment number + street + year is the strongest 20th-century identity key; always extract and cross-check addresses from medal cards, evacuation lists, directories, and casualty notifications.
