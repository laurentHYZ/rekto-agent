#!/usr/bin/env python3
"""Render the ARS comparison (my copy vs the original) into two pages, FR + EN."""
import datetime as dt
import os
import json

ROOT = os.environ.get("REKTO_ROOT", ".") + "/site"
D = json.load(open(ROOT + "/agent-readiness.json", encoding="utf-8"))
MINE, BASE = D["site"], D["baseline"]

CSS = """
:root{--red:#d92d20;--ink:#18181b;--muted:#71717a;--soft:#a1a1aa;--line:#e7e7ea;--bg:#FAFCFC;--green:#12a150}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
.wrap{max-width:60rem;margin:0 auto;padding:0 1.5rem}
header{border-bottom:1px solid var(--line);background:rgba(250,252,252,.92);backdrop-filter:blur(8px);position:sticky;top:0;z-index:5}
.bar{display:flex;align-items:center;justify-content:space-between;height:64px;gap:1rem}
.brand{font-weight:800;letter-spacing:.16em;font-size:.95rem}
.back{font-size:.85rem;color:var(--muted);text-decoration:none;white-space:nowrap}
.back:hover{color:var(--ink)}
.hero{padding:3.75rem 0 2rem}
.eyebrow{font-size:.72rem;letter-spacing:.18em;text-transform:uppercase;color:var(--red);font-weight:700}
h1{font-size:clamp(2rem,5vw,3.15rem);line-height:1.05;margin:.7rem 0 .5rem;letter-spacing:-.03em;font-weight:800;max-width:20ch}
.sub{color:var(--muted);font-size:.9rem;margin:0}
.compare{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin:2.25rem 0 1rem}
.score{border:1px solid var(--line);border-radius:1.25rem;background:#fff;padding:1.3rem 1.5rem}
.score.mine{border-color:rgba(217,45,32,.28);box-shadow:0 14px 34px -20px rgba(217,45,32,.55)}
.score .who{font-size:.75rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);font-weight:600}
.score .n{font-size:3.1rem;font-weight:800;letter-spacing:-.04em;line-height:1;margin:.35rem 0 .3rem}
.score.mine .n{color:var(--red)}
.score .n small{font-size:.85rem;color:var(--muted);font-weight:600;letter-spacing:0}
.score .url{font-size:.78rem;color:var(--soft);word-break:break-all}
.delta{display:inline-flex;align-items:center;gap:.4rem;background:rgba(18,161,80,.1);color:var(--green);font-weight:700;font-size:.9rem;border-radius:999px;padding:.4rem .9rem}
section.block{margin:0 0 3.25rem}
h2{font-size:1.2rem;margin:0 0 .35rem;letter-spacing:-.01em}
.lead{color:var(--muted);font-size:.9rem;margin:0 0 1.4rem;max-width:46rem}
.legend{display:flex;gap:1.2rem;font-size:.75rem;color:var(--muted);margin-bottom:1rem}
.legend i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:.35rem}
.legend .m i{background:var(--red)} .legend .b i{background:#c4c4cb}
.rungs{border-top:1px solid var(--line)}
.rung{display:grid;grid-template-columns:9rem 1fr 8.5rem;gap:1.1rem;align-items:center;padding:1rem 0;border-bottom:1px solid var(--line)}
.rung .name{font-weight:600;font-size:.92rem}
.bars{display:flex;flex-direction:column;gap:5px}
.track{height:7px;border-radius:99px;background:#ededf0;overflow:hidden}
.track span{display:block;height:100%;border-radius:99px}
.track.mine span{background:var(--red)}
.track.base span{background:#c4c4cb}
.vals{text-align:right;font-variant-numeric:tabular-nums;font-size:.8rem;color:var(--muted);white-space:nowrap}
.vals b{color:var(--ink);font-size:1rem}
.vals .up{color:var(--green);font-weight:700;margin-left:.3rem}
ul.gains,ul.todo,ul.sheet{list-style:none;margin:0;padding:0;background:#fff;border:1px solid var(--line);border-radius:1rem;overflow:hidden}
.gains li,.todo li,.sheet li{display:grid;grid-template-columns:1.6rem 1fr auto;gap:.8rem;padding:.8rem 1.1rem;border-top:1px solid #f2f2f4;font-size:.9rem;align-items:start}
.gains li:first-child,.todo li:first-child,.sheet li:first-child{border-top:0}
.plus{color:var(--green);font-weight:700;font-variant-numeric:tabular-nums}
.zero{color:var(--soft);font-variant-numeric:tabular-nums}
.det{color:var(--muted);font-size:.82rem;margin-top:.15rem}
.fix{color:#8a5a00;font-size:.82rem;margin-top:.3rem}
q{quotes:none;font-style:italic}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:1rem;overflow:hidden}
th,td{padding:.62rem 1rem;text-align:left;font-size:.87rem;border-top:1px solid #f2f2f4}
thead th{background:#fcfcfd;font-size:.7rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);border-top:0}
th.num,td.num{text-align:right;font-variant-numeric:tabular-nums;width:6.5rem;white-space:nowrap}
td.mine b{color:var(--ink)}
td .up{color:var(--green);font-weight:700;font-size:.76rem;margin-left:.3rem}
tr.group td{background:#fafafa;font-weight:700;font-size:.72rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
footer{border-top:1px solid var(--line);padding:2rem 0 3rem;color:var(--muted);font-size:.8rem}
.api{display:grid;gap:.7rem;margin:0 0 1rem}
.api .row{display:grid;grid-template-columns:8.5rem 1fr;gap:.75rem;align-items:baseline;border:1px solid var(--line);background:#fff;border-radius:.9rem;padding:.8rem 1rem;font-size:.87rem}
.api .k{font-size:.7rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);font-weight:700}
.api code,pre.ex{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.api code{font-size:.82rem;word-break:break-all}
pre.ex{background:#18181b;color:#f4f4f5;border-radius:.9rem;padding:1rem 1.1rem;overflow-x:auto;font-size:.78rem;line-height:1.55;margin:0}
@media(max-width:760px){
 .compare{grid-template-columns:1fr}
 .rung{grid-template-columns:1fr auto;gap:.4rem .8rem}
 .rung .name{grid-column:1/-1}
 .gains li,.todo li,.sheet li{grid-template-columns:1.4rem 1fr}
 th.num,td.num{width:4.2rem}
 .api .row{grid-template-columns:1fr;gap:.2rem}
}
"""

RUNG_ORDER = ["discoverable", "parseable", "structured", "answerable", "actionable"]
MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
             "septembre", "octobre", "novembre", "décembre"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December"]


def human_date(lang):
    try:
        w = dt.datetime.strptime(D["generated_at"], "%Y-%m-%d %H:%M UTC")
    except ValueError:
        return D["generated_at"]
    months = MONTHS_FR if lang == "fr" else MONTHS_EN
    return f"{w.day} {months[w.month - 1]} {w.year}, {w:%H:%M} UTC"


def page(lang):
    fr = lang == "fr"
    T = {
        "back": "← Retour au site" if fr else "← Back to the site",
        "eyebrow": "Lisibilité par les agents" if fr else "Agent readiness",
        "h1": ("Ce que la version optimisée apporte" if fr
               else "What the optimised version brings"),
        "sub": (f"Audit comparatif des deux sites · {human_date('fr')}" if fr
                else f"Side-by-side audit of both sites · {human_date('en')}"),
        "mine": "Version optimisée" if fr else "Optimised version",
        "base": "Site actuel" if fr else "Current site",
        "delta": ("points gagnés" if fr else "points gained"),
        "rungs_t": "Le détail par barreau" if fr else "Rung by rung",
        "rungs_l": ("Chaque barreau vaut 20 points. En rouge la version optimisée, en gris le "
                    "site actuel." if fr else
                    "Twenty points per rung. Red is the optimised version, grey the current site."),
        "gains_t": "Ce qui a changé" if fr else "What changed",
        "gains_l": ("Les contrôles où la version optimisée marque des points que le site actuel "
                    "n'obtient pas." if fr else
                    "Checks where the optimised version scores points the current site does not."),
        "todo_t": "Ce qui reste à gagner" if fr else "Still on the table",
        "todo_l": ("Points encore ouverts sur la version optimisée, avec la correction attendue."
                   if fr else
                   "Points still open on the optimised version, with the fix each one needs."),
        "all_t": "Tous les contrôles" if fr else "Every check",
        "all_l": "Les vingt contrôles, barreau par barreau." if fr else "All twenty checks, rung by rung.",
        "sheet_t": "Ce qu'un agent peut répondre aujourd'hui" if fr else "What an agent can answer today",
        "sheet_l": ("Les faits qu'un assistant doit pouvoir citer, et la phrase qui les porte "
                    "dans la version optimisée." if fr else
                    "Facts an assistant should be able to cite, and the sentence that carries "
                    "them on the optimised site."),
        "api_t": "Ce qu'un agent peut appeler" if fr else "What an agent can call",
        "api_l": ("Trois portes d'entrée publiques, sans clé ni inscription, sans état : "
                  "le serveur MCP, l'endpoint HTTP de devis et sa description OpenAPI."
                  if fr else
                  "Three public entry points, no key and no sign-up, stateless: "
                  "the MCP server, the HTTP quote endpoint and its OpenAPI description."),
        "api_mcp": ("4 outils en lecture seule : départements, détail, ville la plus proche, "
                    "lien de devis pré-rempli" if fr else
                    "4 read-only tools: departments, details, nearest town, pre-filled quote link"),
        "api_quote": ("demande de devis validée, référence renvoyée" if fr else
                      "validated quote request, returns a reference"),
        "api_guide": "Guide pour agents" if fr else "Agent guide",
        "api_how": "Comment brancher le MCP" if fr else "How to connect the MCP",
        "foot": ("Score calculé par <code>tools/ars_audit.py</code> sur les deux sites, le même "
                 "jour. Régénéré à chaque audit, déployé avec le site." if fr else
                 "Score computed by <code>tools/ars_audit.py</code> on both sites on the same "
                 "day. Regenerated on every audit, deployed with the site."),
        "col_check": "Contrôle" if fr else "Check",
        "col_base": "Actuel" if fr else "Current",
        "col_mine": "Optimisé" if fr else "Optimised",
        "pt": "pts",
    }
    prefixes = "../" if fr else "../../"
    delta = D["delta"]

    scores = (
        f'<div class="score mine"><div class="who">{T["mine"]}</div>'
        f'<div class="n">{MINE["score"]} <small>/ 100</small></div>'
        f'<div class="url">{MINE["audited_url"].replace("https://", "")}</div></div>'
        f'<div class="score"><div class="who">{T["base"]}</div>'
        f'<div class="n">{BASE["score"]} <small>/ 100</small></div>'
        f'<div class="url">{BASE["audited_url"].replace("https://", "")}</div></div>'
    )

    rungs = ""
    for rid in RUNG_ORDER:
        m = next(r for r in MINE["rungs"] if r["id"] == rid)
        b = next(r for r in BASE["rungs"] if r["id"] == rid)
        up = m["score"] - b["score"]
        badge = f'<span class="up">{up:+d}</span>' if up > 0 else ""
        rungs += (
            f'<div class="rung"><div class="name">{m[lang]}</div>'
            f'<div class="bars">'
            f'<div class="track mine"><span style="width:{m["score"] / 20 * 100:.0f}%"></span></div>'
            f'<div class="track base"><span style="width:{b["score"] / 20 * 100:.0f}%"></span></div>'
            f'</div>'
            f'<div class="vals"><b>{m["score"]}</b>/ 20{badge}<br>'
            f'<span style="color:#a1a1aa">{b["score"]} / 20</span></div></div>'
        )

    gains = ""
    for g in D["gains"]:
        if g["delta"] <= 0:
            continue
        gains += (f'<li><span class="plus">+{g["delta"]}</span>'
                  f'<div>{g[lang]}</div>'
                  f'<div class="zero">{g["base"]}→{g["mine"]} / 4</div></li>')
    if not gains:
        gains = f'<li><span class="zero">–</span><div>{"Aucun écart" if fr else "No difference"}</div><div></div></li>'

    todo = ""
    for c in MINE["checks"]:
        if c["points"] == c["max"]:
            continue
        todo += (f'<li><span class="zero">{c["points"]}/{c["max"]}</span>'
                 f'<div><div>{c[lang]}</div>'
                 f'<div class="det">{c["detail_" + lang]}</div>'
                 f'<div class="fix">→ {c["fix_" + lang]}</div></div>'
                 f'<div class="zero">{c["max"] - c["points"]} {T["pt"]}</div></li>')

    rows = ""
    by_id = {c["id"]: c for c in BASE["checks"]}
    for rid in RUNG_ORDER:
        rm = next(r for r in MINE["rungs"] if r["id"] == rid)
        rb = next(r for r in BASE["rungs"] if r["id"] == rid)
        rows += (f'<tr class="group"><td colspan="3">{rm[lang]} — '
                 f'{T["col_mine"].lower()} {rm["score"]}/{rm["max"]} · '
                 f'{T["col_base"].lower()} {rb["score"]}/{rb["max"]}</td></tr>')
        for c in MINE["checks"]:
            if c["rung"] != rid:
                continue
            b = by_id[c["id"]]
            up = c["points"] - b["points"]
            mark = f'<span class="up">{up:+d}</span>' if up > 0 else ""
            rows += (f'<tr><td>{c[lang]}</td>'
                     f'<td class="num">{b["points"]}/ {c["max"]}</td>'
                     f'<td class="num mine"><b>{c["points"]}</b>/ {c["max"]}{mark}</td></tr>')

    sheet = ""
    for a in MINE["answer_sheet"]:
        ok = a["found"]
        body = (f'<q>{a["quote"]}</q>' if ok
                else f'<span class="zero">{("— introuvable" if fr else "— not found")}</span>')
        sheet += (f'<li><span class="plus" style="color:{"#12a150" if ok else "#d92d20"}">'
                  f'{"✓" if ok else "✗"}</span>'
                  f'<div><strong>{a[lang]}</strong><div style="margin-top:.2rem">{body}</div></div>'
                  f'<div></div></li>')

    BS = chr(92)
    EX = ("curl -s -X POST https://rekto.apps.blueocean.monster/mcp " + BS + "\n" +
          "  -H 'Content-Type: application/json' " + BS + "\n" +
          "  -d '{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}'")

    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent readiness — Rekto</title>
<meta name="robots" content="noindex">
<link rel="icon" href="{prefixes}assets/favicon.ico">
<style>{CSS}</style>
</head>
<body>
<header><div class="wrap bar">
  <a class="back" href="{prefixes}index.html">{T['back']}</a>
  <span class="brand">REKTO</span>
</div></header>

<main class="wrap">
  <div class="hero">
    <div class="eyebrow">{T['eyebrow']}</div>
    <h1>{T['h1']}</h1>
    <p class="sub">{T['sub']}</p>
    <div class="compare">{scores}</div>
    <div class="delta">{delta:+d} {T['delta']}</div>
  </div>

  <section class="block">
    <h2>{T['rungs_t']}</h2>
    <p class="lead">{T['rungs_l']}</p>
    <div class="legend"><span class="m"><i></i>{T['mine']}</span>
      <span class="b"><i></i>{T['base']}</span></div>
    <div class="rungs">{rungs}</div>
  </section>

  <section class="block">
    <h2>{T['gains_t']}</h2>
    <p class="lead">{T['gains_l']}</p>
    <ul class="gains">{gains}</ul>
  </section>

  <section class="block">
    <h2>{T['todo_t']}</h2>
    <p class="lead">{T['todo_l']}</p>
    <ul class="todo">{todo}</ul>
  </section>

  <section class="block">
    <h2>{T['sheet_t']}</h2>
    <p class="lead">{T['sheet_l']}</p>
    <ul class="sheet">{sheet}</ul>
  </section>

  <section class="block">
    <h2>{T['api_t']}</h2>
    <p class="lead">{T['api_l']}</p>
    <div class="api">
      <div class="row"><span class="k">MCP</span><span><code>POST /mcp</code> — {T['api_mcp']}</span></div>
      <div class="row"><span class="k">HTTP</span><span><code>POST /quote</code> — {T['api_quote']} · <a href="/openapi.json">/openapi.json</a></span></div>
      <div class="row"><span class="k">{T['api_guide']}</span><span><a href="/mcp.html"><strong>{T['api_how']}</strong></a> · <a href="/llms.txt">/llms.txt</a> · <a href="/llms-full.txt">/llms-full.txt</a> · <a href="/agent-readiness.json">/agent-readiness.json</a></span></div>
    </div>
<pre class="ex">{EX}</pre>
  </section>

  <section class="block">
    <h2>{T['all_t']}</h2>
    <p class="lead">{T['all_l']}</p>
    <table>
      <thead><tr><th>{T['col_check']}</th><th class="num">{T['col_base']}</th>
        <th class="num">{T['col_mine']}</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </section>
</main>

<footer><div class="wrap">{T['foot']}</div></footer>
</body>
</html>
"""


open(ROOT + "/agent-readiness.html", "w", encoding="utf-8").write(page("fr"))
open(ROOT + "/en/agent-readiness.html", "w", encoding="utf-8").write(page("en"))
print("pages written")
