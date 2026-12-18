#!/usr/bin/env python3
"""Agent Readiness Score (ARS) audit.

Scores a site 0-100 on five rungs of 20 points each:
  Discoverable · Parseable · Structured · Answerable · Actionable

Usage:  python3 tools/ars_audit.py https://example.com --out site/agent-readiness.json
Stdlib only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (compatible; ARS-audit/1.0; +https://example.com/llms.txt)"
TIMEOUT = 20

# Sample pages: the ones that carry the commercial facts.
SAMPLE_PATHS = [
    "/", "/contact", "/a-propos",
    "/particuliers/pose-cuisine", "/particuliers/salle-de-bains",
    "/particuliers/dressing", "/particuliers/agencement-sur-mesure",
    "/particuliers/realisations", "/professionnels/enseignes-partenaires",
    "/professionnels/promoteurs-collectivites", "/professionnels/agencement-retail",
    "/professionnels/realisations", "/pourquoi-rekto/engagements", "/recrutement",
]


def fetch(url: str) -> tuple[int, str, str]:
    """Return (status, content-type, body). Never raises."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read().decode("utf-8", "replace")
            return r.status, r.headers.get("content-type", ""), body
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", ""), ""
    except Exception:
        return 0, "", ""


def text_of(html: str) -> str:
    html = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<[^>]+>", " ", html)
    html = (html.replace("&amp;", "&").replace("&nbsp;", " ").replace("&#x27;", "'")
                .replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">"))
    return re.sub(r"\s+", " ", html).strip()


def jsonld(html: str) -> list[dict]:
    out = []
    for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            data = json.loads(blob)
        except Exception:
            continue
        nodes = data.get("@graph", []) if isinstance(data, dict) else []
        if isinstance(data, dict) and "@type" in data:
            nodes = [data] + list(nodes)
        out.extend(n for n in nodes if isinstance(n, dict))
    return out


def best_sentence(corpus_pages: list[str], rx: str) -> str:
    """Shortest readable sentence (per page) that carries the fact."""
    pat = re.compile(rx, re.I)
    cands = []
    for page in corpus_pages:
        for sent in re.split(r"(?<=[.!?])\s+", page):
            sent = sent.strip()
            if not pat.search(sent) or not (25 <= len(sent) <= 300):
                continue
            if re.search(r"(Accueil|Contact FR|Demander un devis|Gérer mes cookies|Aller au contenu)\s*\|", sent):
                continue
            cands.append(sent)
    if not cands:
        return ""
    best = min(cands, key=lambda x: (0 if x.endswith(".") else 1, len(x)))
    return (best[:190] + "…") if len(best) > 190 else best


def sentence_around(text: str, m) -> str:
    start, end = m.start(), m.end()
    left = max(text.rfind(". ", 0, start), text.rfind("! ", 0, start), text.rfind("? ", 0, start))
    right_candidates = [i for i in (text.find(". ", end), text.find("! ", end), text.find("? ", end)) if i > 0]
    right = min(right_candidates) + 1 if right_candidates else len(text)
    s = text[left + 2 if left > 0 else 0:right].strip()
    return (s[:170] + "…") if len(s) > 170 else s


def types_of(nodes) -> set[str]:
    s = set()
    for n in nodes:
        t = n.get("@type")
        for x in (t if isinstance(t, list) else [t]):
            if isinstance(x, str):
                s.add(x)
    return s


class Check:
    def __init__(self, cid, rung, label_fr, label_en, fix_fr, fix_en):
        self.id, self.rung = cid, rung
        self.label_fr, self.label_en = label_fr, label_en
        self.fix_fr, self.fix_en = fix_fr, fix_en
        self.points = 0
        self.max = 4
        self.detail_fr = self.detail_en = ""
        self.evidence = ""

    def ok(self, points=4, detail_fr="", detail_en="", evidence=""):
        self.points = points
        self.detail_fr, self.detail_en, self.evidence = detail_fr, detail_en, evidence
        return self


def audit(base: str) -> dict:
    base = base.rstrip("/")
    pages = {}
    for p in SAMPLE_PATHS:
        st, ct, body = fetch(base + p)
        if st == 200:
            pages[p] = body

    checks: list[Check] = []
    A = checks.append

    # ---------------------------------------------------------- Discoverable
    st, ct, robots = fetch(base + "/robots.txt")
    c = Check("d1", "discoverable", "robots.txt ouvert aux crawlers IA",
              "robots.txt open to AI crawlers",
              "Autoriser GPTBot / ClaudeBot / PerplexityBot",
              "Allow GPTBot / ClaudeBot / PerplexityBot explicitly")
    bots = [b for b in ("GPTBot", "ClaudeBot", "PerplexityBot") if b in robots]
    A(c.ok(4 if (st == 200 and "text/plain" in ct and len(bots) >= 2) else 2 if st == 200 else 0,
           f"{len(bots)}/3 bots IA autorisés",
           f"{len(bots)}/3 AI bots allowed",
           ", ".join(bots)))

    st, ct, sm = fetch(base + "/sitemap.xml")
    locs = len(re.findall(r"<loc>", sm))
    A(Check("d2", "discoverable", "sitemap.xml valide", "Valid sitemap.xml",
            "Publier un sitemap listant toutes les pages", "Publish a sitemap listing every page")
      .ok(4 if (st == 200 and locs >= 5) else 0, f"{locs} URLs", f"{locs} URLs"))

    st, ct, llms = fetch(base + "/llms.txt")
    is_text = "text/plain" in ct and not llms.lstrip().lower().startswith("<!doctype")
    A(Check("d3", "discoverable", "llms.txt présent", "llms.txt present",
            "Écrire un llms.txt court : offre, couverture, prix, liens",
            "Write a short llms.txt: offer, coverage, prices, links")
      .ok(4 if (st == 200 and is_text and len(llms) > 200) else 0,
          "texte/plain" if is_text else ("HTML renvoyé (soft-404)" if st == 200 else "absent"),
          "text/plain" if is_text else ("HTML returned (soft-404)" if st == 200 else "missing"),
          (llms[:120] if is_text else "")))

    st, ct, full = fetch(base + "/llms-full.txt")
    is_text_full = "text/plain" in ct and not full.lstrip().lower().startswith("<!doctype")
    A(Check("d4", "discoverable", "llms-full.txt présent", "llms-full.txt present",
            "Publier la version longue : réponses complètes, FAQ, politiques",
            "Publish the long form: full answers, FAQs, policies")
      .ok(4 if (st == 200 and is_text_full and len(full) > 1000) else 0,
          f"{len(full)} caractères" if is_text_full else "absent",
          f"{len(full)} chars" if is_text_full else "missing"))

    A(Check("d5", "discoverable", "robots → sitemap déclaré", "robots → sitemap declared",
            "Ajouter la ligne Sitemap: dans robots.txt", "Add Sitemap: line to robots.txt")
      .ok(4 if "sitemap:" in robots.lower() else 0,
          "déclaré" if "sitemap:" in robots.lower() else "non déclaré",
          "declared" if "sitemap:" in robots.lower() else "not declared"))

    # ------------------------------------------------------------- Parseable
    home = pages.get("/", "")
    home_text = text_of(home)
    A(Check("p1", "parseable", "contenu principal en HTML", "Main content in HTML",
            "Rendre le texte côté serveur, pas seulement en JS",
            "Render the copy server-side, not only via JS")
      .ok(4 if len(home_text) > 1500 else 2 if len(home_text) > 500 else 0,
          f"{len(home_text)} caractères de texte",
          f"{len(home_text)} chars of text"))

    h1s = {p: len(re.findall(r"<h1\b", h)) for p, h in pages.items()}
    good = sum(1 for v in h1s.values() if v == 1)
    A(Check("p2", "parseable", "un seul H1 par page", "Exactly one H1 per page",
            "Un seul H1 par page, portant le sujet de la page",
            "One H1 per page carrying the page's subject")
      .ok(4 if good == len(h1s) and h1s else 2 if good >= len(h1s) * 0.7 else 0,
          f"{good}/{len(h1s)} pages", f"{good}/{len(h1s)} pages"))

    canon = sum(1 for h in pages.values() if 'rel="canonical"' in h)
    A(Check("p3", "parseable", "canonical sur chaque page", "Canonical on every page",
            "Ajouter <link rel=canonical> sur chaque page", "Add <link rel=canonical> to every page")
      .ok(4 if pages and canon == len(pages) else 2 if canon else 0,
          f"{canon}/{len(pages)} pages", f"{canon}/{len(pages)} pages"))

    hreflang = sum(1 for h in pages.values() if "hreflang" in h.lower())
    A(Check("p4", "parseable", "hreflang FR/EN", "FR/EN hreflang",
            "Déclarer les URL alternes FR/EN", "Declare alternate language URLs")
      .ok(4 if hreflang == len(pages) and pages else 2 if hreflang else 0,
          f"{hreflang}/{len(pages)} pages", f"{hreflang}/{len(pages)} pages"))

    A(Check("p5", "parseable", "pages accessibles sans JS", "Pages reachable without JS",
            "Garder un repli HTML statique pour chaque route",
            "Keep a static HTML fallback for every route")
      .ok(4 if len(pages) >= 10 else 2 if len(pages) >= 5 else 0,
          f"{len(pages)} pages échantillonnées", f"{len(pages)} pages sampled"))

    # ------------------------------------------------------------ Structured
    all_nodes = []
    for h in pages.values():
        all_nodes.extend(jsonld(h))
    T = types_of(all_nodes)
    org = next((n for n in all_nodes if "Organization" in str(n.get("@type"))), {})
    addr = (org.get("address") or {})
    org_ok = bool(org.get("name") and org.get("telephone") and addr.get("addressLocality"))
    A(Check("s1", "structured", "Organization complet", "Complete Organization",
            "name + address + telephone + sameAs en JSON-LD",
            "name + address + telephone + sameAs in JSON-LD")
      .ok(4 if org_ok else 2 if org else 0,
          "nom, adresse, téléphone" if org_ok else "incomplet",
          "name, address, phone" if org_ok else "incomplete",
          org.get("name", "")))

    A(Check("s2", "structured", "WebSite", "WebSite",
            "Un nœud WebSite avec url et inLanguage", "WebSite node with url + inLanguage")
      .ok(4 if "WebSite" in T else 0, "présent" if "WebSite" in T else "absent",
          "present" if "WebSite" in T else "missing"))

    svc = sum(1 for h in pages.values() if "Service" in types_of(jsonld(h)))
    A(Check("s3", "structured", "Service sur les pages métier", "Service on service pages",
            "Un Service par page métier", "One Service node per métier page")
      .ok(4 if svc >= 5 else 2 if svc else 0, f"{svc} pages", f"{svc} pages"))

    faq = sum(1 for h in pages.values() if "FAQPage" in types_of(jsonld(h)))
    A(Check("s4", "structured", "FAQPage", "FAQPage",
            "Envelopper les blocs FAQ existants dans FAQPage/Question",
            "Wrap the existing FAQ blocks in FAQPage/Question schema")
      .ok(4 if faq >= 3 else 2 if faq else 0, f"{faq} pages", f"{faq} pages"))

    offer = any("Offer" in types_of([n]) or "priceRange" in n for n in all_nodes)
    A(Check("s5", "structured", "faits commerciaux (Offer/prix)", "Commercial facts (Offer/price)",
            "Publier les prix ou « devis gratuit sous 24h » en Offer",
            "Publish prices or 'free quote within 24h' as an Offer")
      .ok(4 if offer else 0, "présent" if offer else "absent",
          "present" if offer else "missing"))

    # ------------------------------------------------------------ Answerable
    page_texts = [text_of(h) for h in pages.values()]
    corpus = " ".join(page_texts)
    facts = [
        ("a1", "couverture nationale", "national coverage",
         r"partout en France|toute la France|ensemble du territoire",
         "L'écrire en une phrase sur la page d'accueil", "Say it in one sentence on the homepage"),
        ("a2", "délai / devis", "delay / quote",
         r"devis gratuit|sous 24\s?h|24 h ouvr",
         "Énoncer le délai de devis mot pour mot", "State the quote turnaround verbatim"),
        ("a3", "garantie", "warranty",
         r"garantie décennale|garantie de dix ans",
         "Nommer la garantie explicitement", "Name the warranty explicitly"),
        ("a4", "process en étapes", "step-by-step process",
         r"Visite technique|Un poseur se déplace",
         "Décrire le déroulé en étapes numérotées", "Describe the process as numbered steps"),
        ("a5", "labels et certifications", "labels and certifications",
         r"FFB|Chambre des Métiers|ecomaison",
         "Lister les adhésions et labels", "List the memberships and labels"),
    ]
    for cid, lf, le, rx, ff, fe in facts:
        quote = best_sentence(page_texts, rx)
        if cid == "a4" and quote:
            m = re.search(r"Visite technique.{0,160}", corpus)
            if m:
                quote = re.split(r"\s0\d\s", m.group(0).strip())[0].strip()
        A(Check(cid, "answerable", lf, le, ff, fe)
          .ok(4 if quote else 0, "trouvé sur le site" if quote else "introuvable",
              "found on site" if quote else "not found", quote))

    # ------------------------------------------------------------- Actionable
    contact = pages.get("/contact", "")
    has_form = "<form" in contact
    fields = len(re.findall(r"<(?:input|textarea|select)\b", contact))
    A(Check("c1", "actionable", "formulaire de devis", "Quote form",
            "Un formulaire sur /contact avec nom, téléphone, type de projet",
            "A form on /contact with name, phone, project type")
      .ok(4 if has_form and fields >= 4 else 2 if has_form else 0,
          f"{fields} champs", f"{fields} fields"))

    raw = " ".join(pages.values())
    tel = bool(re.search(r'href="tel:', raw))
    A(Check("c2", "actionable", "lien téléphone cliquable", "Clickable phone link",
            "Ajouter des liens tel:", "Add tel: links")
      .ok(4 if tel else 0, "présent" if tel else "absent", "present" if tel else "missing"))

    mail = bool(re.search(r'href="mailto:', raw))
    A(Check("c3", "actionable", "lien e-mail", "E-mail link",
            "Ajouter des liens mailto:", "Add mailto: links")
      .ok(4 if mail else 0, "présent" if mail else "absent", "present" if mail else "missing"))

    st, ct, oas = fetch(base + "/openapi.json")
    spec = "json" in ct and st == 200 and '"openapi"' in oas
    A(Check("c4", "actionable", "endpoint de devis documenté", "Documented quote endpoint",
            "Exposer POST /quote avec une description OpenAPI",
            "Expose POST /quote with an OpenAPI description")
      .ok(4 if spec else 0, "OpenAPI publié" if spec else "aucune API",
          "OpenAPI published" if spec else "no API"))

    st, ct, mcp = fetch(base + "/mcp")
    A(Check("c5", "actionable", "surface d'action agent (MCP)", "Agent action surface (MCP)",
            "Ajouter un point MCP stateless sur le parcours de devis",
            "Add a stateless MCP endpoint over the quote flow")
      .ok(4 if st in (200, 405) and "text/event-stream" in ct else 0,
          "MCP joignable" if st in (200, 405) else "absent",
          "MCP reachable" if st in (200, 405) else "missing"))

    # ------------------------------------------------------------- aggregate
    rungs = ["discoverable", "parseable", "structured", "answerable", "actionable"]
    labels_fr = {"discoverable": "Trouvable", "parseable": "Lisible",
                 "structured": "Structuré", "answerable": "Répondable",
                 "actionable": "Actionnable"}
    labels_en = {"discoverable": "Discoverable", "parseable": "Parseable",
                 "structured": "Structured", "answerable": "Answerable",
                 "actionable": "Actionable"}
    rung_scores = {r: sum(c.points for c in checks if c.rung == r) for r in rungs}
    total = sum(rung_scores.values())

    answer_sheet = [
        {"id": c.id, "fr": c.label_fr, "en": c.label_en,
         "found": bool(c.points), "quote": c.evidence}
        for c in checks if c.rung == "answerable"
    ]

    return {
        "audited_url": base,
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "score": total,
        "max": 100,
        "rungs": [{"id": r, "fr": labels_fr[r], "en": labels_en[r],
                   "score": rung_scores[r], "max": 20} for r in rungs],
        "checks": [{"id": c.id, "rung": c.rung, "fr": c.label_fr, "en": c.label_en,
                    "points": c.points, "max": c.max,
                    "detail_fr": c.detail_fr, "detail_en": c.detail_en,
                    "fix_fr": c.fix_fr, "fix_en": c.fix_en,
                    "evidence": c.evidence} for c in checks],
        "answer_sheet": answer_sheet,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--out", default="agent-readiness.json")
    a = ap.parse_args()
    data = audit(a.url)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{data['audited_url']} -> {data['score']}/{data['max']}  "
          + "  ".join(f"{r['en']} {r['score']}/20" for r in data["rungs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
