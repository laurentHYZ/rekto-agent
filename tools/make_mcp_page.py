#!/usr/bin/env python3
"""Render /mcp.html and /en/mcp.html using the site's own header, footer, CSS and classes."""
import html
import os
import re

SITE = os.environ.get("REKTO_ROOT", ".") + "/site"
CHROME = {"fr": SITE + "/a-propos.html", "en": SITE + "/en/a-propos.html"}
CANON = "https://rekto.apps.blueocean.monster"
EP = "https://rekto.apps.blueocean.monster/mcp"

CURL = f"""curl -s -X POST {EP} \\
  -H 'Content-Type: application/json' \\
  -d '{{"jsonrpc":"2.0","id":1,"method":"tools/list"}}'"""

CURSOR = f"""{{
  "mcpServers": {{
    "rekto": {{ "url": "{EP}" }}
  }}
}}"""

VSCODE = f"""{{
  "servers": {{
    "rekto": {{ "type": "http", "url": "{EP}" }}
  }}
}}"""

DESKTOP = f"""{{
  "mcpServers": {{
    "rekto": {{
      "command": "npx",
      "args": ["-y", "mcp-remote", "{EP}"]
    }}
  }}
}}"""

PY = f"""import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client("{EP}") as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            print([t.name for t in (await s.list_tools()).tools])
            out = await s.call_tool("nearest_department", {{"lat": 43.53, "lon": 5.45}})
            print(out.structuredContent)

asyncio.run(main())"""

HERMES = f"hermes mcp add rekto --url {EP}"

FR = {
    "title": "Serveur MCP — brancher un assistant | Rekto",
    "desc": "Serveur MCP public de Rekto : quatre outils en lecture seule pour les départements, les villes et les demandes de devis. Sans clé, sans cookie.",
    "eyebrow": "Pour les agents",
    "h1": "Brancher l'assistant de Rekto",
    "sub": "Un point d'entrée public, sans clé ni compte, qui répond aux questions de couverture, prépare les demandes de devis et sait dire merci. Quatre outils de données, un « like », 101 départements, 467 villes.",
    "endpoint": "Point d'entrée",
    "test_t": "Vérifier en une commande",
    "test_l": "Sans client MCP : une requête JSON-RPC suffit à lister les outils.",
    "clients_t": "Ajouter le serveur à un client",
    "claude_t": "Claude (web et bureau)",
    "claude_p": "Paramètres → Connecteurs → Ajouter un connecteur personnalisé. Nom : Rekto. URL : celle ci-dessus. Laisser l'authentification vide, puis activer l'outil dans la conversation.",
    "claude_old": "Anciennes versions de l'application de bureau, qui ne parlent que stdio : passer par un relais.",
    "cursor_p": "Dans <code>~/.cursor/mcp.json</code> (global) ou <code>.cursor/mcp.json</code> (projet) :",
    "vscode_p": "Dans <code>.vscode/mcp.json</code> du dossier de travail :",
    "hermes_p": "En ligne de commande, puis redémarrer la passerelle avec <code>/restart</code> :",
    "sdk_t": "Depuis un SDK MCP (Python)",
    "sdk_p": "Tout client qui parle Streamable HTTP fonctionne de la même manière.",
    "tools_t": "Les outils",
    "tools_l": "Tout est en lecture seule, sauf <code>like</code> : il étoile le dépôt GitHub, et seulement si un jeton est configuré côté serveur.",
    "th_tool": "Outil",
    "th_ask": "On lui demande",
    "th_get": "Il répond",
    "rows": [
        ("list_departments", "« Quels départements couvrez-vous ? » (filtre <code>region</code> facultatif)",
         "101 départements : code, nom, région"),
        ("get_department", "« Parle-moi de la Gironde » (<code>code</code> ou <code>nom</code>)",
         "région, villes principales avec latitude, longitude et population, téléphone, lien de devis"),
        ("nearest_department", "« Qui est le plus proche de ces coordonnées ? » (<code>lat</code>, <code>lon</code>)",
         "département et ville principale les plus proches, distance en km"),
        ("prepare_quote_request", "« Prépare un lien de devis » (<code>department</code>, <code>city</code>, <code>profile</code>)",
         "une URL <code>contact.html?dep=…&amp;ville=…</code> — rien n'est envoyé pour autant"),
        ("like", "« Mets un like au projet » (l'utilisateur le demande)",
         "étoile le dépôt GitHub ; sans jeton configuré, renvoie le lien à ouvrir"),
    ],
    "res_t": "Ressources et autres surfaces",
    "res_l": "Deux ressources MCP et trois surfaces HTTP : le devis, sa description OpenAPI et la documentation pour agents.",
    "limits_t": "Ce qu'il faut dire honnêtement",
    "limits": [
        "Lecture seule : rien n'est écrit, conservé ou transmis. <code>prepare_quote_request</code> produit un lien qu'un humain doit encore ouvrir.",
        "Copie de démonstration : <code>/quote</code> valide la demande et renvoie une référence, mais aucun CRM n'est branché.",
        "Aucun cookie, aucun traceur, aucune authentification : l'appel est public comme une page du site.",
        "Les départements et les villes viennent de l'API publique geo.api.gouv.fr.",
    ],
    "cta_t": "Une question sur le devis ?",
    "cta_p": "Le téléphone reste le canal le plus rapide, et le devis est gratuit.",
    "cta_btn": "Demander un devis",
    "cta_href": "./contact.html",
    "og_title": "Serveur MCP — Rekto",
}

EN = dict(FR)
EN.update({
    "title": "MCP server — connect an assistant | Rekto",
    "desc": "Rekto's public MCP server: four read-only tools for departments, towns and quote requests. No key, no cookie.",
    "eyebrow": "For agents",
    "h1": "Plug in Rekto's assistant",
    "sub": "A public endpoint, no key and no account, that answers coverage questions, prepares quote requests and can say thank you. Four data tools, a like, 101 departments, 467 towns.",
    "endpoint": "Endpoint",
    "test_t": "Check it in one command",
    "test_l": "No MCP client needed: one JSON-RPC request lists the tools.",
    "clients_t": "Add the server to a client",
    "claude_t": "Claude (web and desktop)",
    "claude_p": "Settings → Connectors → Add custom connector. Name: Rekto. URL: the one above. Leave authentication empty, then enable it in the conversation.",
    "claude_old": "Older desktop builds that only speak stdio need a relay:",
    "cursor_p": "In <code>~/.cursor/mcp.json</code> (global) or <code>.cursor/mcp.json</code> (project):",
    "vscode_p": "In <code>.vscode/mcp.json</code> of your workspace:",
    "hermes_p": "From the command line, then restart the gateway with <code>/restart</code>:",
    "sdk_t": "From an MCP SDK (Python)",
    "sdk_p": "Any client that speaks Streamable HTTP works the same way.",
    "tools_t": "The tools",
    "tools_l": "Everything is read-only except <code>like</code>, which stars the GitHub repository — and only when a token is configured on the server.",
    "th_tool": "Tool",
    "th_ask": "Ask it",
    "th_get": "It returns",
    "rows": [
        ("list_departments", "\"Which departments do you cover?\" (optional <code>region</code>)",
         "101 departments: code, name, region"),
        ("get_department", "\"Tell me about Gironde\" (<code>code</code> or <code>nom</code>)",
         "region, main towns with latitude, longitude and population, phone, quote link"),
        ("nearest_department", "\"Who is closest to these coordinates?\" (<code>lat</code>, <code>lon</code>)",
         "nearest department and main town, distance in km"),
        ("prepare_quote_request", "\"Build a quote link\" (<code>department</code>, <code>city</code>, <code>profile</code>)",
         "a <code>contact.html?dep=…&amp;ville=…</code> URL — nothing is sent"),
        ("like", "\"Star the project, please\" (only when the user asks)",
         "stars the GitHub repository; without a token it returns the link to open"),
    ],
    "res_t": "Resources and other surfaces",
    "res_l": "Two MCP resources and three HTTP surfaces: the quote endpoint, its OpenAPI description and the agent docs.",
    "limits_t": "What to say honestly",
    "limits": [
        "Read-only: nothing is written, kept or sent. <code>prepare_quote_request</code> produces a link a human still has to open.",
        "Demo copy: <code>/quote</code> validates the request and returns a reference, but no CRM is connected.",
        "No cookie, no tracker, no authentication: the call is as public as a page of the site.",
        "Departments and towns come from the public geo.api.gouv.fr API.",
    ],
    "cta_t": "A question about your quote?",
    "cta_p": "The phone is still the fastest channel, and the quote is free.",
    "cta_btn": "Request a quote",
    "og_title": "MCP server — Rekto",
})

CODE = "mt-4 overflow-x-auto rounded-xl bg-foreground p-5 text-[.8rem] leading-relaxed text-background"
H2 = "mt-16 text-2xl font-semibold tracking-tight text-foreground"
LEAD = "mt-3 max-w-2xl text-[.95rem] leading-relaxed text-muted-foreground"
CARD = "rounded-2xl border border-border bg-white p-5"


def block(title, body, code=None):
    out = f'<div class="{CARD}"><h3 class="text-base font-semibold text-foreground">{title}</h3>'
    if body:
        out += f'<p class="mt-1 text-sm leading-relaxed text-muted-foreground">{body}</p>'
    if code:
        out += f'<pre class="{CODE}"><code>{html.escape(code)}</code></pre>'
    return out + "</div>"


def content(T):
    rows = "".join(
        f'<tr class="border-t border-border align-top">'
        f'<td class="py-3 pr-4"><code class="text-[.8rem] font-semibold text-foreground">{n}</code></td>'
        f'<td class="py-3 pr-4 text-muted-foreground">{a}</td>'
        f'<td class="py-3 text-muted-foreground">{g}</td></tr>'
        for n, a, g in T["rows"])
    limits = "".join(f'<li class="mt-2">{x}</li>' for x in T["limits"])

    return f"""<main class="flex min-h-screen flex-col pt-16">
  <section class="mx-auto w-full max-w-3xl px-6 pb-2 pt-16">
    <p class="text-xs font-semibold uppercase tracking-[.18em] text-primary">{T['eyebrow']}</p>
    <h1 class="mt-3 text-4xl font-semibold tracking-tight text-foreground md:text-5xl">{T['h1']}</h1>
    <p class="mt-5 max-w-2xl text-lg leading-relaxed text-muted-foreground">{T['sub']}</p>
    <div class="mt-8 rounded-2xl border border-border bg-white p-4">
      <span class="rounded-full bg-primary/10 px-2.5 py-1 text-[.66rem] font-bold uppercase tracking-[.1em] text-primary">{T['endpoint']}</span>
      <code class="mt-3 block break-all text-[.85rem] text-foreground">POST {EP}</code>
    </div>
  </section>

  <section class="mx-auto w-full max-w-3xl px-6">
    <h2 class="{H2}">{T['test_t']}</h2>
    <p class="{LEAD}">{T['test_l']}</p>
    <pre class="{CODE}"><code>{html.escape(CURL)}</code></pre>
  </section>

  <section class="mx-auto w-full max-w-3xl px-6">
    <h2 class="{H2}">{T['clients_t']}</h2>
    <div class="mt-5 grid gap-4">
      {block(T['claude_t'], T['claude_p'])}
      {block(T['claude_t'] + ' — stdio', T['claude_old'], DESKTOP)}
      {block('Cursor', T['cursor_p'], CURSOR)}
      {block('VS Code', T['vscode_p'], VSCODE)}
      {block('Hermes', T['hermes_p'], HERMES)}
      {block(T['sdk_t'], T['sdk_p'], PY)}
    </div>
  </section>

  <section class="mx-auto w-full max-w-3xl px-6">
    <h2 class="{H2}">{T['tools_t']}</h2>
    <p class="{LEAD}">{T['tools_l']}</p>
    <table class="mt-5 w-full text-left text-sm">
      <thead><tr class="text-[.68rem] uppercase tracking-[.1em] text-muted-foreground">
        <th class="pb-2 pr-4 font-semibold">{T['th_tool']}</th>
        <th class="pb-2 pr-4 font-semibold">{T['th_ask']}</th>
        <th class="pb-2 font-semibold">{T['th_get']}</th>
      </tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </section>

  <section class="mx-auto w-full max-w-3xl px-6">
    <h2 class="{H2}">{T['res_t']}</h2>
    <p class="{LEAD}">{T['res_l']}</p>
    <div class="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2 rounded-2xl border border-border bg-white p-4 text-sm">
      <code class="text-foreground">rekto://llms.txt</code>
      <code class="text-foreground">rekto://agent-readiness.json</code>
      <a class="font-medium text-primary hover:underline" href="{CANON}/quote">POST /quote</a>
      <a class="font-medium text-primary hover:underline" href="{CANON}/openapi.json">/openapi.json</a>
      <a class="font-medium text-primary hover:underline" href="{CANON}/llms.txt">/llms.txt</a>
      <a class="font-medium text-primary hover:underline" href="{CANON}/llms-full.txt">/llms-full.txt</a>
    </div>
  </section>

  <section class="mx-auto w-full max-w-3xl px-6">
    <h2 class="{H2}">{T['limits_t']}</h2>
    <ul class="mt-4 list-disc pl-5 text-[.9rem] leading-relaxed text-muted-foreground">{limits}</ul>
  </section>

  <section class="mx-auto w-full max-w-3xl px-6 py-20">
    <div class="rounded-2xl bg-foreground px-8 py-10 text-center">
      <h2 class="text-2xl font-semibold tracking-tight text-background">{T['cta_t']}</h2>
      <p class="mx-auto mt-3 max-w-xl text-sm text-background/60">{T['cta_p']}</p>
      <a class="mt-7 inline-flex items-center justify-center rounded-xl bg-primary px-6 py-3 text-sm font-semibold text-primary-foreground transition-transform hover:scale-[1.03] active:scale-[.98]" href="{T['cta_href']}">{T['cta_btn']}</a>
    </div>
  </section>
</main>"""


def chrome(lang, path, T):
    s = open(path, encoding="utf-8").read()
    head = s[: s.find("<main")]
    tail = s[s.find("</main>"):]

    head = re.sub(r"<title>.*?</title>", f"<title>{T['title']}</title>", head, count=1, flags=re.S)
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="{T["desc"]}">', head, count=1)
    head = re.sub(r'<link rel="canonical" href="[^"]*">',
                  f'<link rel="canonical" href="{CANON}/{"" if lang == "fr" else "en/"}mcp">', head, count=1)
    head = re.sub(r'<meta property="og:(title|description|url)" content="[^"]*">', "", head)
    head = re.sub(r'<meta name="twitter:(title|description)" content="[^"]*">', "", head)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>', "", head, flags=re.S)
    head = re.sub(r'<link rel="alternate" hreflang="[^"]*" href="[^"]*">', "", head)

    extra = (f'<meta property="og:title" content="{T["og_title"]}">'
             f'<meta property="og:description" content="{T["desc"]}">'
             f'<meta property="og:url" content="{CANON}/{"" if lang == "fr" else "en/"}mcp">'
             '<meta name="twitter:card" content="summary">'
             '<link rel="alternate" hreflang="fr" href="https://rekto.apps.blueocean.monster/mcp">'
             '<link rel="alternate" hreflang="en" href="https://rekto.apps.blueocean.monster/en/mcp">')
    head = head.replace("</head>", extra + "</head>", 1)
    return head, tail


for lang, T, out in [("fr", FR, SITE + "/mcp.html"), ("en", EN, SITE + "/en/mcp.html")]:
    head, tail = chrome(lang, CHROME[lang], T)
    open(out, "w", encoding="utf-8").write(head + content(T) + tail)
    print("wrote", out)
