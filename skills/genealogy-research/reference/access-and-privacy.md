# Access, Terms of Service, Privacy & Human-in-the-Loop

## 1. Archive Terms & Access Boundaries

- **Read collection terms before starting:** check restrictions on geographic access, downloading, automated extraction, external OCR/AI processing, and redistribution (including pushing scans to cloud Git/LFS hosts).
- **Disclose restrictions to the user upfront** and let the user choose their compliant workflow (online viewer only, archive reading room, official paid copy order, or formal inquiry).
- **Never bypass security controls:** no captcha solving/bypassing, no unauthorized bulk scraping, no credential harvesting, no paywall evasion, no leaked/breached databases.
- **TLS & certificates:** rely on the operating system trust store. Never disable TLS certificate verification (`-k` / `verify=False`) and never bundle third-party root certificates in shared repositories. Check expired certificates with `openssl s_client` and report them as a site failure.

## 2. "Site Unavailable" Diagnostic Checklist

Never declare a site unreachable after a single failed request. Check in order:
1. Verify HTTPS vs plain HTTP (some legacy regional catalogs still serve HTTP only).
2. Inspect TLS error / certificate expiry (`openssl s_client`) — do not disable verification.
3. Distinguish tool-level failure (no DNS in sandbox, blocked user-agent, SPA requiring JS) from actual site outage by testing one real step on each available channel (CLI fetch, web search, browser).
4. Record the exact failure mode (`access_blocked`, `timeout`, `captcha_required`, `login_required`, `cert_expired`) in `data/searches.jsonl`.

## 3. Living-Person Privacy (Privacy-by-Default)

- **Default rule:** store only minimal data for living people (name and relationship) unless the user explicitly maintains a private local workspace.
- **Conservative unknown handling:** any person with `living: "unknown"` and no confirmed death (`date`, `place`, or `confirmed: true`) is treated as potentially living during `--public` exports.
- **Public export gate:** always run `genkit build --public --out-dir ./public-export` before sharing externally. It outputs **only** redacted shareable tree files (`tree.ged`, `tree.html`, `people.md`, `sources/README.md`) and intentionally omits internal research logs (`BOARD.md`, `sources.md`), unlinked scans, and any family event or citation touching a living/unknown person.
- **Storage hygiene:** keep raw staging folders (`inbox/`) and private scans out of public Git repos. Keep only family-relevant originals and crops locally; delete unhit screening frames after logging coverage in `data/searches.jsonl`.

## 4. Human-in-the-Loop Batching

- **One upfront login/captcha/payment pass:** list all portals requiring human login, captcha, browser download permission, or paid day-pass fees (always state exact price before payment!), let the user handle them in one 2-minute pass, and verify each session immediately. If an authenticated archive session expires mid-sprint, record the direct viewer URL (`entityId` / `_purl`) so you can jump straight back to the target image after re-login without repeating catalog navigation.
- **Protect the user's primary browser:** prefer a dedicated isolated browser profile (separate profile directory or built-in agent browser) over hijacking the user's personal browser window. When using the user's browser, keep window size fixed, never close the last tab in the active group, and **avoid triggering native browser downloads** (download prompts/popups steal OS focus and clutter the user's Downloads folder): use `curl` for public files and in-viewer region zoom (no download) for authenticated portals. Do not try to POST blobs from HTTPS archive pages to a local `127.0.0.1` listener — modern browsers block that via Mixed Content / Private Network Access (PNA).
- **Queue non-blocking questions:** while independent research paths remain, never stop a run just to ask a question. Accumulate user questions in one concise list (or structured multiple-choice cards) for when the user returns.
- **Never send emails, submit official requests, or pay fees without explicit user approval.** Prepare complete drafts in `requests/` first.
