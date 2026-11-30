"""Interactive single-file HTML tree & evidence explorer generated from canonical data."""

from __future__ import annotations

import html
import json
from typing import Any

from .store import ProjectStore
from .validate import entry_touches_living, event_touches_living, extract_year, is_living_or_unknown


def _display_name(person: dict[str, Any]) -> str:
    names = person.get("names") or {}
    parts = [names.get("given"), names.get("patronymic"), names.get("surname")]
    joined = " ".join(p for p in parts if p).strip()
    return joined or person.get("label") or person["id"]


def _year_span(person: dict[str, Any]) -> str:
    def _yr(ev: dict[str, Any] | None) -> str:
        if not ev:
            return "?"
        d = ev.get("date")
        if isinstance(d, dict):
            val = str(d.get("value") or d.get("from") or d.get("raw") or "?")
        else:
            val = str(d or "?")
        return val[:4] if len(val) >= 4 and val[:4].isdigit() else val

    b = _yr(person.get("birth"))
    d = _yr(person.get("death")) if person.get("death") else ("living" if person.get("living") is True else "?")
    return f"{b} – {d}"


def build_html_payload(store: ProjectStore, *, public: bool = False) -> dict[str, Any]:
    cfg = store.load_config()
    people = store.load_people()
    families = store.load_families()
    sources = store.load_sources()
    entries = store.load_entries()
    hypotheses = store.load_hypotheses()
    searches = store.load_searches()

    living_media_paths: set[str] = set()
    if public:
        for e in entries.values():
            if entry_touches_living(e, people):
                for fobj in e.get("files", []):
                    if fobj.get("path"):
                        living_media_paths.add(fobj["path"])

    # Compute bidirectional family links directly from families.json so parents/children always render
    fam_as_child: dict[str, list[str]] = {pid: list(p.get("families_as_child", [])) for pid, p in people.items()}
    fam_as_spouse: dict[str, list[str]] = {pid: list(p.get("families_as_spouse", [])) for pid, p in people.items()}
    for fid, fam in families.items():
        for cid in fam.get("children", []):
            if cid in fam_as_child and fid not in fam_as_child[cid]:
                fam_as_child[cid].append(fid)
        for role_key in ("partner1", "partner2"):
            sp = fam.get(role_key)
            if sp and sp in fam_as_spouse and fid not in fam_as_spouse[sp]:
                fam_as_spouse[sp].append(fid)

    out_people: list[dict[str, Any]] = []
    public_source_ids: set[str] = set()
    public_entry_ids: set[str] = set()

    for pid in sorted(people.keys()):
        p = people[pid]
        redact = public and is_living_or_unknown(p)
        if redact:
            out_people.append(
                {
                    "id": pid,
                    "name": "Living (Private)",
                    "years": "Living",
                    "sex": "",
                    "confidence": "fact",
                    "redacted": True,
                    "birth": {},
                    "death": {},
                    "notes": ["Redacted for living-person privacy."],
                    "citations": [],
                    "media": [],
                    "families_as_child": fam_as_child.get(pid, []),
                    "families_as_spouse": fam_as_spouse.get(pid, []),
                }
            )
            continue

        cits = []
        for eid in p.get("source_entries", []):
            e = entries.get(eid)
            if not e:
                continue
            if public and entry_touches_living(e, people):
                continue
            src = sources.get(e.get("source_id", ""), {})
            if e.get("source_id"):
                public_source_ids.add(e["source_id"])
            public_entry_ids.add(eid)
            cits.append(
                {
                    "entry_id": eid,
                    "source": src.get("title") or e.get("source_id"),
                    "call_number": src.get("call_number", ""),
                    "kind": e.get("kind", ""),
                    "date": (e.get("date") or {}).get("raw") or (e.get("date") or {}).get("value", ""),
                    "citation": e.get("citation", {}),
                }
            )

        safe_media = [
            m
            for m in p.get("media", [])
            if m.get("path") and (not public or (m["path"] not in living_media_paths and not str(m["path"]).startswith("/")))
        ]

        def _sanitize_event(ev: dict[str, Any] | None) -> dict[str, Any]:
            if not isinstance(ev, dict) or not ev:
                return {}
            if public and event_touches_living(ev, entries, people):
                return {}
            copy = dict(ev)
            if public:
                copy.pop("note", None)
                copy["source_entries"] = [
                    eid
                    for eid in copy.get("source_entries", [])
                    if eid in entries and not entry_touches_living(entries[eid], people)
                ]
            return copy

        safe_events = [
            sanitized
            for sanitized in (_sanitize_event(ev) for ev in p.get("events", []))
            if sanitized
        ]
        safe_events.sort(key=lambda ev: (extract_year(ev.get("date")) is None, extract_year(ev.get("date")) or 9999))

        out_people.append(
            {
                "id": pid,
                "name": _display_name(p),
                "maiden": (p.get("names") or {}).get("maiden", ""),
                "years": _year_span(p),
                "sex": p.get("sex", "U"),
                "confidence": p.get("confidence", "hypothesis"),
                "redacted": False,
                "birth": _sanitize_event(p.get("birth")),
                "death": _sanitize_event(p.get("death")),
                "burial": _sanitize_event(p.get("burial")),
                "events": safe_events,
                "notes": [] if public else p.get("bio_notes", []),
                "citations": cits,
                "media": safe_media,
                "families_as_child": fam_as_child.get(pid, []),
                "families_as_spouse": fam_as_spouse.get(pid, []),
            }
        )

    out_families = []
    for fid in sorted(families.keys()):
        fam = families[fid]
        out_families.append(
            {
                "id": fid,
                "partner1": fam.get("partner1"),
                "partner2": fam.get("partner2"),
                "children": fam.get("children", []),
                "confidence": fam.get("confidence", "fact"),
            }
        )

    stats: dict[str, int] = {
        "people": len(out_people),
        "families": len(out_families),
        "sources": len(public_source_ids) if public else len(sources),
        "entries": len(public_entry_ids) if public else len(entries),
    }
    if not public:
        stats["open_hypotheses"] = sum(1 for h in hypotheses.values() if h.get("status") == "open")
        stats["searches"] = len(searches)

    return {
        "title": cfg.get("title", "Family Tree"),
        "public_mode": public,
        "stats": stats,
        "people": out_people,
        "families": out_families,
    }


def export_html(store: ProjectStore, *, public: bool = False) -> str:
    payload = build_html_payload(store, public=public)
    title_escaped = html.escape(payload["title"])
    json_blob = json.dumps(payload, ensure_ascii=False, indent=2).replace("</", "<\\/")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_escaped}</title>
<style>
:root {{
  --bg: #f6f3ee; --surface: #fffdf9; --surface-2: #efe9df;
  --ink: #22201c; --ink-2: #5c564c; --ink-3: #8a8276;
  --line: #c9bfae; --accent: #8a3b2e;
  --fact: #2f6b3f; --fact-bg: #e3efe5;
  --probable: #2c5d86; --probable-bg: #e1ebf4;
  --hyp: #9a6a12; --hyp-bg: #f6ecd6;
  --lead: #7b6b5d; --lead-bg: #f1ede6;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #171513; --surface: #211e1b; --surface-2: #2b2723;
    --ink: #ece6dc; --ink-2: #b9b0a3; --ink-3: #8b8378;
    --line: #4a443c; --accent: #e08b74;
    --fact: #8fd19f; --fact-bg: #1f3325;
    --probable: #93c1ea; --probable-bg: #1b2b3a;
    --hyp: #e6bd6a; --hyp-bg: #3a2f18;
    --lead: #b2a79a; --lead-bg: #26231f;
  }}
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 system-ui, -apple-system, sans-serif; }}
.wrap {{ max-width: 1180px; margin: 0 auto; padding: 24px 16px 64px; }}
header {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; align-items: baseline; }}
h1 {{ font-family: Georgia, serif; margin: 0; font-size: 28px; }}
.stats {{ display: flex; flex-wrap: wrap; gap: 10px; font-size: 13px; color: var(--ink-2); }}
.controls {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 18px 0; }}
input, select {{ background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; padding: 8px 12px; font: inherit; }}
input {{ flex: 1 1 260px; }}
.layout {{ display: grid; grid-template-columns: minmax(280px, 1.3fr) minmax(300px, 1fr); gap: 18px; align-items: start; }}
@media (max-width: 820px) {{ .layout {{ grid-template-columns: 1fr; }} }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }}
.card {{ text-align: left; background: var(--surface); border: 1px solid var(--line); border-left: 4px solid var(--lead); border-radius: 10px; padding: 10px 12px; cursor: pointer; color: inherit; font: inherit; }}
.card:hover {{ border-color: var(--accent); }}
.card.sel {{ box-shadow: 0 0 0 2px var(--accent); }}
.card.fact, .card.user_reported {{ border-left-color: var(--fact); }}
.card.probable {{ border-left-color: var(--probable); }}
.card.hypothesis {{ border-left-color: var(--hyp); }}
.card .name {{ font-weight: 700; display: block; }}
.card .meta {{ font-size: 12.5px; color: var(--ink-2); display: block; margin-top: 2px; }}
.detail {{ background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px; position: sticky; top: 16px; }}
.badge {{ display: inline-block; font-size: 12px; font-weight: 700; padding: 2px 9px; border-radius: 99px; background: var(--lead-bg); color: var(--lead); }}
.badge.fact, .badge.user_reported {{ background: var(--fact-bg); color: var(--fact); }}
.badge.probable {{ background: var(--probable-bg); color: var(--probable); }}
.badge.hypothesis {{ background: var(--hyp-bg); color: var(--hyp); }}
.section {{ margin-top: 14px; }}
.section h3 {{ font-size: 12px; text-transform: uppercase; letter-spacing: .05em; color: var(--ink-3); margin: 0 0 6px; }}
ul {{ margin: 0; padding-left: 18px; }}
li {{ margin: 3px 0; }}
.rel-link {{ background: none; border: none; color: var(--accent); cursor: pointer; padding: 0; font: inherit; text-decoration: underline; }}
</style>
</head>
<body>
<!-- Generated by genkit build. Do not hand-edit. -->
<div class="wrap">
  <header>
    <h1 id="title">{title_escaped}</h1>
    <div class="stats" id="stats"></div>
  </header>
  <div class="controls">
    <input id="q" type="search" placeholder="Filter by name, ID, place, note...">
    <select id="conf">
      <option value="">All confidence levels</option>
      <option value="fact">fact</option>
      <option value="user_reported">user_reported</option>
      <option value="probable">probable</option>
      <option value="hypothesis">hypothesis</option>
      <option value="lead">lead</option>
    </select>
  </div>
  <div class="layout">
    <div class="grid" id="list"></div>
    <aside class="detail" id="detail"><p>Select a person to inspect facts, relatives, and cited entries.</p></aside>
  </div>
</div>
<script id="tree-data" type="application/json">
{json_blob}
</script>
<script>
(() => {{
  const data = JSON.parse(document.getElementById("tree-data").textContent);
  const byId = Object.fromEntries(data.people.map(p => [p.id, p]));
  const famById = Object.fromEntries(data.families.map(f => [f.id, f]));
  const statsEl = document.getElementById("stats");
  const listEl = document.getElementById("list");
  const detailEl = document.getElementById("detail");
  const qEl = document.getElementById("q");
  const confEl = document.getElementById("conf");
  let selectedId = data.people[0]?.id || null;

  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
  const statParts = [
    `People: <b>${{data.stats.people}}</b>`,
    `Families: <b>${{data.stats.families}}</b>`,
    `Sources: <b>${{data.stats.sources}}</b>`,
    `Entries: <b>${{data.stats.entries}}</b>`
  ];
  if (typeof data.stats.open_hypotheses === "number") statParts.push(`Open hypotheses: <b>${{data.stats.open_hypotheses}}</b>`);
  if (typeof data.stats.searches === "number") statParts.push(`Searches: <b>${{data.stats.searches}}</b>`);
  statsEl.innerHTML = statParts.join(" · ");

  function fmtEvent(ev) {{
    if (!ev || typeof ev !== "object") return "";
    const d = ev.date && typeof ev.date === "object" ? (ev.date.raw || ev.date.value || "") : (ev.date || "");
    return [d, ev.place || ""].filter(Boolean).join(" — ");
  }}
  function fmtVital(ev) {{
    if (!ev || typeof ev !== "object") return "";
    return [fmtEvent(ev), ev.value || ""].filter(Boolean).join(" — ");
  }}

  function renderDetail(id) {{
    selectedId = id;
    const p = byId[id];
    if (!p) {{ detailEl.innerHTML = "<p>No selection.</p>"; return; }}
    const parents = [];
    for (const fid of p.families_as_child || []) {{
      const f = famById[fid];
      if (!f) continue;
      if (f.partner1 && byId[f.partner1]) parents.push(byId[f.partner1]);
      if (f.partner2 && byId[f.partner2]) parents.push(byId[f.partner2]);
    }}
    const spouses = [], children = [];
    for (const fid of p.families_as_spouse || []) {{
      const f = famById[fid];
      if (!f) continue;
      const other = f.partner1 === p.id ? f.partner2 : f.partner1;
      if (other && byId[other]) spouses.push(byId[other]);
      for (const cid of f.children || []) if (byId[cid]) children.push(byId[cid]);
    }}
    const linkList = arr => arr.length ? arr.map(x => `<button class="rel-link" data-id="${{esc(x.id)}}">${{esc(x.name)}} (${{esc(x.years)}})</button>`).join(", ") : "—";
    const citsHtml = (p.citations || []).length
      ? `<ul>${{p.citations.map(c => `<li><b>${{esc(c.entry_id)}}</b> · ${{esc(c.source)}} ${{c.call_number ? `(${{esc(c.call_number)}})` : ""}} ${{c.date ? `— ${{esc(c.date)}}` : ""}}</li>`).join("")}}</ul>`
      : "<p>No structured citations yet.</p>";
    const notesHtml = (p.notes || []).length
      ? `<ul>${{p.notes.map(n => `<li>${{esc(n)}}</li>`).join("")}}</ul>`
      : "";
    const eventsHtml = (p.events || []).length
      ? `<div class="section"><h3>Timeline &amp; Biography</h3><ul>${{p.events.map(ev => {{
          const lbl = ev.type || ev.category || ev.gedcom_tag || "Event";
          const val = ev.value ? ` · ${{esc(ev.value)}}` : "";
          const dt = fmtEvent(ev) ? ` — ${{esc(fmtEvent(ev))}}` : "";
          const note = ev.note ? ` (${{esc(ev.note)}})` : "";
          const refs = (ev.source_entries || []).length ? ` <code>${{esc(ev.source_entries.join(", "))}}</code>` : "";
          return `<li><b>${{esc(lbl)}}</b>${{val}}${{dt}}${{note}}${{refs}}</li>`;
        }}).join("")}}</ul></div>`
      : "";
    const mediaHtml = (p.media || []).length
      ? `<div class="section"><h3>Scans</h3><ul>${{p.media.map(m => `<li><a href="${{esc(m.path)}}" target="_blank" rel="noopener">${{esc(m.title || m.path)}}</a></li>`).join("")}}</ul></div>`
      : "";

    detailEl.innerHTML = `
      <h2 style="margin:0 0 4px;font-family:Georgia,serif">${{esc(p.name)}}</h2>
      <div style="margin-bottom:10px"><span class="badge ${{esc(p.confidence)}}">${{esc(p.confidence)}}</span> <span style="color:var(--ink-2);font-size:13px">${{esc(p.id)}} · ${{esc(p.years)}}</span></div>
      ${{fmtVital(p.birth) ? `<div><b>Birth:</b> ${{esc(fmtVital(p.birth))}}</div>` : ""}}
      ${{fmtVital(p.death) ? `<div><b>Death:</b> ${{esc(fmtVital(p.death))}}</div>` : ""}}
      ${{fmtVital(p.burial) ? `<div><b>Burial:</b> ${{esc(fmtVital(p.burial))}}</div>` : ""}}
      <div class="section"><h3>Relations</h3>
        <div><b>Parents:</b> ${{linkList(parents)}}</div>
        <div><b>Spouse(s):</b> ${{linkList(spouses)}}</div>
        <div><b>Children:</b> ${{linkList(children)}}</div>
      </div>
      ${{eventsHtml}}
      ${{notesHtml ? `<div class="section"><h3>Notes</h3>${{notesHtml}}</div>` : ""}}
      <div class="section"><h3>Cited Entries</h3>${{citsHtml}}</div>
      ${{mediaHtml}}
    `;
    detailEl.querySelectorAll(".rel-link").forEach(btn => btn.addEventListener("click", () => {{
      renderDetail(btn.dataset.id);
      renderList();
    }}));
  }}

  function renderList() {{
    const q = qEl.value.trim().toLowerCase();
    const cf = confEl.value;
    const filtered = data.people.filter(p => {{
      if (cf && p.confidence !== cf) return false;
      if (!q) return true;
      return JSON.stringify(p).toLowerCase().includes(q);
    }});
    listEl.innerHTML = filtered.map(p => `
      <button class="card ${{esc(p.confidence)}} ${{p.id === selectedId ? "sel" : ""}}" data-id="${{esc(p.id)}}">
        <span class="name">${{esc(p.name)}}</span>
        <span class="meta">${{esc(p.id)}} · ${{esc(p.years)}} · ${{esc(p.confidence)}}</span>
      </button>
    `).join("");
    listEl.querySelectorAll(".card").forEach(btn => btn.addEventListener("click", () => {{
      renderDetail(btn.dataset.id);
      renderList();
    }}));
  }}

  qEl.addEventListener("input", renderList);
  confEl.addEventListener("change", renderList);
  renderList();
  if (selectedId) renderDetail(selectedId);
}})();
</script>
</body>
</html>
"""
