# rekto-agent

The tooling behind an **agent-ready** static website: a France map with department zoom, a
20-check Agent Readiness audit, and a small stateless MCP server — built for a pitch copy of
[rekto.fr](https://www.rekto.fr).

Nothing here is the site itself. The site's HTML, CSS, images and copy stay out of this
repository; what is published is the machinery that makes it readable and actionable for AI
agents.

## What's in the box

| Path | What it does |
| --- | --- |
| `tools/make_map.py` | Builds an SVG map of France from department GeoJSON: Lambert-93 (EPSG:2154) projection, metropolitan France plus overseas insets, one `<path>` per department with `data-code`, `data-nom`, `data-region`. |
| `tools/make_cities.py` | Picks the main towns of every department (big enough, far enough apart to cover the area) from `geo.api.gouv.fr` and projects them into the same map coordinates, so dots land exactly on the SVG. |
| `tools/ars_audit.py` | The Agent Readiness Score: 20 checks across five rungs — discoverable, parseable, structured, answerable, actionable — each worth 4 points. |
| `tools/make_readiness_page.py` | Renders the audit as a static comparison page (optimised copy vs. baseline). |
| `tools/make_mcp_page.py` | Renders the public "connect to the MCP" documentation page in the site's own chrome. |
| `server/mcp.js` | A stateless MCP server (Streamable HTTP, JSON-RPC 2.0) over a French department dataset: departments, towns, nearest town, prepared quote link — plus a `like` tool. |

## Requirements

- Python 3.10+ (standard library only)
- Node 20+ (standard library only, no npm dependencies)

## Map and cities

The two scripts read department boundaries as GeoJSON. The demo uses files derived from the
open [Admin Express](https://geoservices.ign.fr/adminexpress) / [geo.api.gouv.fr](https://geo.api.gouv.fr)
data, cached locally:

```
cache/dep_all.geojson   # 96 metropolitan departments, full resolution
cache/dep_om.geojson    # overseas departments
cache/reg.geojson       # 13 regions
```

```bash
export REKTO_CACHE=./cache
export REKTO_MAP_OUT=site/assets/map-france.svg
python3 tools/make_map.py

export REKTO_CITIES_OUT=site/assets/cities.json
python3 tools/make_cities.py          # hits geo.api.gouv.fr, caches raw JSON
```

Both use the same projection constants, which is what keeps a town dot on its department:

```
E = 0.08248325676        # Lambert-93
N = 0.7256077650532670
C = 11754255.426096
XS, YS = 700000.0, 12655612.0499
LON0 = 3.0°
```

## Agent Readiness Score

```bash
python3 tools/ars_audit.py https://example.com --out agent-readiness.json
python3 tools/ars_compare.py https://example.com https://reference.example --out compare.json
```

The audit fetches a sample of pages, parses their JSON-LD, and checks the things an agent needs:
`llms.txt`, robots rules, sitemap, canonical and hreflang, static HTML without JS, Organization /
WebSite / Service / FAQPage / Offer nodes, answerable facts, a quote form, `tel:` and `mailto:`
links, a documented HTTP quote endpoint, and a reachable MCP surface.

## MCP server

```bash
MCP_PORT=8787 node server/mcp.js
# → POST http://127.0.0.1:8787/mcp
```

| Env var | Default | Meaning |
| --- | --- | --- |
| `MCP_PORT` / `MCP_HOST` | `8787` / `127.0.0.1` | Bind address. Deliberately not `PORT`/`HOST`, which some orchestrators inject. |
| `SITE_ROOT` | `/usr/share/nginx/html` | Where `llms.txt` and `agent-readiness.json` are read from for the MCP resources. |
| `STAR_REPO` | `laurentHYZ/rekto-agent` | Repository the `like` tool stars. |
| `ALLOWED_STAR_REPOS` | same as `STAR_REPO` | Comma-separated allowlist; anything else is refused. |
| `GITHUB_STAR_TOKEN` | unset | Classic PAT with **`public_repo`** only. Without it, `like` returns the star URL instead of starring. |

Tools: `list_departments`, `get_department`, `nearest_department`, `prepare_quote_request`, `like`.
Resources: `rekto://llms.txt`, `rekto://agent-readiness.json`. There is no session, no cookie, no
storage: every request carries everything it needs.

`GET /mcp` answers `405` on purpose — a stateless server has no server-sent stream. `POST` speaks
JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`, `resources/list`, `resources/read`, `ping`).

### A word about the `like` tool

A star posted by an agent is weak signal. It demonstrates an endorsement action inside a tool
surface; it is not an engagement metric and should not be presented as one. The tool is
rate-limited (3 calls per minute per address), idempotent, and restricted to an allowlist of
repositories so it can never be used to star something else with the configured token.

## Licence

Code © Laurent Lyoha. No licence is granted for reuse of the site's visual identity or copy,
which is not in this repository. The geographic data keeps the licence of its source
(IGN Admin Express / Etalab for `geo.api.gouv.fr`).
