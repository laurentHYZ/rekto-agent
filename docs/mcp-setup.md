# Rekto MCP — how to connect

The Rekto MCP server is a plain HTTP endpoint. No key, no account, no install on our side.

```
https://rekto.apps.blueocean.monster/mcp
```

Transport: Streamable HTTP, JSON-RPC 2.0 over `POST`. Stateless: every request stands alone,
nothing is stored, no session header is required.

## Check it works (no client needed)

```bash
curl -s -X POST https://rekto.apps.blueocean.monster/mcp \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

You should get four tools back: `list_departments`, `get_department`,
`nearest_department`, `prepare_quote_request`.

A `GET /mcp` returns `405` on purpose — this server has no server-sent stream.

## Claude (web and desktop)

1. Settings → Connectors → **Add custom connector**.
2. Name: `Rekto`. URL: `https://rekto.apps.blueocean.monster/mcp`.
3. Leave authentication empty, save, then enable it in the conversation's tools menu.

Older desktop builds that only speak stdio can proxy it:

```json
{
  "mcpServers": {
    "rekto": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://rekto.apps.blueocean.monster/mcp"]
    }
  }
}
```

## Cursor

`~/.cursor/mcp.json` (global) or `.cursor/mcp.json` (project):

```json
{
  "mcpServers": {
    "rekto": {
      "url": "https://rekto.apps.blueocean.monster/mcp"
    }
  }
}
```

## VS Code (Copilot / Agent mode)

`.vscode/mcp.json` in the workspace:

```json
{
  "servers": {
    "rekto": {
      "type": "http",
      "url": "https://rekto.apps.blueocean.monster/mcp"
    }
  }
}
```

## Hermes

```bash
hermes mcp add rekto --url https://rekto.apps.blueocean.monster/mcp
# or by hand:
hermes config set mcp_servers.rekto.url https://rekto.apps.blueocean.monster/mcp
hermes mcp test rekto
```

The tools appear after the gateway restarts (`/restart`).

## Any MCP SDK

Python:

```python
import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client("https://rekto.apps.blueocean.monster/mcp") as (read, write, _):
        async with ClientSession(read, write) as s:
            await s.initialize()
            tools = await s.list_tools()
            print([t.name for t in tools.tools])
            out = await s.call_tool("nearest_department", {"lat": 43.53, "lon": 5.45})
            print(out.structuredContent)

asyncio.run(main())
```

## What the tools return

| Tool | Ask it | You get |
| --- | --- | --- |
| `list_departments` | "Which departments?" (optional `region`) | 101 departments: code, name, region |
| `get_department` | "Tell me about Gironde" (`code` or `nom`, `profile?`) | region, main towns with lat/lon/population, phone, quote link |
| `nearest_department` | "Who is closest to these coordinates?" (`lat`, `lon`) | department + nearest main town + distance in km |
| `prepare_quote_request` | "Build a quote link" (`department`, `city?`, `profile?`, `message?`) | a `contact.html?dep=…&ville=…` URL — nothing is sent |
| `like` | "Star the project" (`repo?`) | stars the GitHub repository; without `GITHUB_STAR_TOKEN` it returns the link instead |

Two resources are also exposed: `rekto://llms.txt` and `rekto://agent-readiness.json`.

## Other read-only surfaces

- `POST /quote` — JSON quote request, returns a reference (`RK-…`); OpenAPI 3.1 at `/openapi.json`.
- `/llms.txt`, `/llms-full.txt` — plain-text documentation for agents.
- `/agent-readiness.html` — the audit behind the score.

## Limits worth stating

- Read-only: nothing is written, stored, or sent. `prepare_quote_request` produces a link a
  human still has to open.
- Demo copy: `/quote` validates and returns a reference, but no CRM is connected.
- Public data: the department and town lists come from `geo.api.gouv.fr`.
