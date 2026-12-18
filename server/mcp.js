#!/usr/bin/env node
/*
 * Rekto — stateless MCP server (Streamable HTTP, JSON-RPC 2.0 over POST /mcp).
 *
 * No sessions, no auth, no storage: every request carries everything it needs
 * and every answer is computed from server/departments.json and the site files.
 * Tools cover the quote journey (departments, main towns, nearest one, and a
 * prepared quote link) plus one resource with the agent guide (llms.txt).
 */
"use strict";

const http = require("http");
const fs = require("fs");
const path = require("path");

const DATA = JSON.parse(fs.readFileSync(path.join(__dirname, "departments.json"), "utf8"));
const SITE = process.env.SITE_ROOT || "/usr/share/nginx/html";
// Deliberately not PORT/HOST: some orchestrators inject PORT=80 into every
// container, which collides with nginx. The proxy in nginx.conf targets this.
const PORT = Number(process.env.MCP_PORT || 8787);
const HOST = process.env.MCP_HOST || "127.0.0.1";

const VERSION = "1.0.0";
const PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"];

const DEPS = DATA.departments;
const BY_CODE = new Map(DEPS.map((d) => [d.code, d]));

const fold = (s) =>
  String(s == null ? "" : s)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

function findDepartment(value) {
  if (value == null) return null;
  const raw = String(value).trim();
  if (!raw) return null;
  const padded = /^\d$/.test(raw) ? "0" + raw : raw.toUpperCase();
  if (BY_CODE.has(padded)) return BY_CODE.get(padded);
  if (BY_CODE.has(raw.toUpperCase())) return BY_CODE.get(raw.toUpperCase());
  const q = fold(raw);
  return (
    DEPS.find((d) => fold(d.nom) === q) ||
    DEPS.find((d) => fold(d.nom).startsWith(q) && q.length >= 3) ||
    null
  );
}

function haversine(lat1, lon1, lat2, lon2) {
  const R = 6371;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) * Math.cos((lat2 * Math.PI) / 180) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

function nearest(lat, lon) {
  let best = null;
  for (const dep of DEPS) {
    for (const c of dep.cities) {
      if (c.lat == null || c.lon == null) continue;
      const km = haversine(lat, lon, c.lat, c.lon);
      if (!best || km < best.km) best = { dep, city: c, km };
    }
  }
  if (!best) {
    // overseas departments have no town list in cities.json: fall back to the map centre
    for (const dep of DEPS) {
      if (!dep.centre) continue;
      const km = haversine(lat, lon, dep.centre[1], dep.centre[0]);
      if (!best || km < best.km) best = { dep, city: null, km };
    }
  }
  return best;
}

function absoluteBase(headers) {
  const proto = (headers["x-forwarded-proto"] || "https").split(",")[0].trim();
  const host = headers.host || "rekto.apps.blueocean.monster";
  return proto + "://" + host;
}

function quoteUrl(base, dep, city, profile, message) {
  const q = new URLSearchParams();
  q.set("dep", dep.code);
  if (city) q.set("ville", city);
  if (profile) q.set("profil", profile);
  if (message) q.set("message", message);
  return base + "/" + DATA.quote_path + "?" + q.toString();
}

/* -------------------------------------------------------------- like/star */

const STAR_REPO = process.env.STAR_REPO || "laurentHYZ/rekto-agent";
const ALLOWED_REPOS = (process.env.ALLOWED_STAR_REPOS || STAR_REPO)
  .split(",")
  .map((r) => r.trim())
  .filter(Boolean);
const STAR_TOKEN = process.env.GITHUB_STAR_TOKEN || "";
const STAR_WINDOW_MS = 60 * 1000;
const STAR_MAX_PER_WINDOW = 3;
const starHits = new Map();

function starAllowed(ip) {
  const now = Date.now();
  const hits = (starHits.get(ip) || []).filter((t) => now - t < STAR_WINDOW_MS);
  if (hits.length >= STAR_MAX_PER_WINDOW) {
    starHits.set(ip, hits);
    return false;
  }
  hits.push(now);
  starHits.set(ip, hits);
  return true;
}

async function isStarred(repo) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 8000);
  try {
    const res = await fetch(`https://api.github.com/user/starred/${repo}`, {
      headers: {
        Authorization: `Bearer ${STAR_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "rekto-mcp",
      },
      signal: ctrl.signal,
    });
    return res.status === 204;
  } finally {
    clearTimeout(timer);
  }
}

async function starRepo(repo) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 8000);
  try {
    const res = await fetch(`https://api.github.com/user/starred/${repo}`, {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${STAR_TOKEN}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "rekto-mcp",
        "Content-Length": "0",
      },
      signal: ctrl.signal,
    });
    return res.status;
  } finally {
    clearTimeout(timer);
  }
}

/* ------------------------------------------------------------------ tools */

const TOOLS = [
  {
    name: "list_departments",
    title: "List departments",
    description:
      "List the French departments Rekto covers (96 metropolitan + 5 overseas), with their region. Optional region filter.",
    inputSchema: {
      type: "object",
      properties: {
        region: {
          type: "string",
          description: "Region name to filter on, e.g. 'Nouvelle-Aquitaine' (case and accents are ignored).",
        },
      },
      additionalProperties: false,
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run({ region }, { base }) {
      let list = DEPS;
      if (region) {
        const q = fold(region);
        list = list.filter((d) => fold(d.region).includes(q));
      }
      return {
        count: list.length,
        departments: list.map((d) => ({ code: d.code, nom: d.nom, region: d.region })),
        source: base + "/agent-readiness",
      };
    },
  },
  {
    name: "get_department",
    title: "Get department details",
    description:
      "Details for one French department: region, the main towns we cover there (name, latitude, longitude, population), the public phone number and a pre-filled quote link.",
    inputSchema: {
      type: "object",
      properties: {
        code: { type: "string", description: "INSEE code, e.g. '33' or '2A'." },
        nom: { type: "string", description: "Department name, e.g. 'Gironde'. Used when code is not given." },
        profile: {
          type: "string",
          enum: ["particulier", "professionnel"],
          description: "Adds the matching profile to the quote link.",
        },
      },
      additionalProperties: false,
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(args, { base }) {
      const dep = args.code ? findDepartment(args.code) : findDepartment(args.nom);
      if (!dep) return { error: "department_not_found", message: "No department matches " + JSON.stringify(args.code || args.nom) + "." };
      return {
        code: dep.code,
        nom: dep.nom,
        region: dep.region,
        cities: dep.cities.map((c) => ({ nom: c.nom, lat: c.lat, lon: c.lon, population: c.population })),
        telephone: DATA.phone,
        quote_url: quoteUrl(base, dep, null, args.profile),
      };
    },
  },
  {
    name: "nearest_department",
    title: "Find the nearest town",
    description:
      "Given a latitude and longitude, return the nearest French department and one of its main towns, with the distance in kilometres.",
    inputSchema: {
      type: "object",
      properties: {
        lat: { type: "number", description: "Latitude in WGS84." },
        lon: { type: "number", description: "Longitude in WGS84." },
        profile: { type: "string", enum: ["particulier", "professionnel"] },
      },
      required: ["lat", "lon"],
      additionalProperties: false,
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run({ lat, lon, profile }, { base }) {
      if (typeof lat !== "number" || typeof lon !== "number" || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
        return { error: "invalid_coordinates", message: "lat must be -90..90 and lon -180..180." };
      }
      const hit = nearest(lat, lon);
      if (!hit) return { error: "not_found", message: "No department within range." };
      const d = hit.dep;
      return {
        department: { code: d.code, nom: d.nom, region: d.region },
        city: hit.city ? { nom: hit.city.nom, lat: hit.city.lat, lon: hit.city.lon } : null,
        distance_km: Math.round(hit.km * 10) / 10,
        telephone: DATA.phone,
        quote_url: quoteUrl(base, d, hit.city && hit.city.nom, profile),
      };
    },
  },
  {
    name: "prepare_quote_request",
    title: "Prepare a quote request",
    description:
      "Build a ready-to-open quote request link for kitchen or bathroom installation in a department. Nothing is sent or stored: it validates the inputs and returns the URL that opens the form pre-filled, plus the phone number for an immediate call.",
    inputSchema: {
      type: "object",
      properties: {
        department: { type: "string", description: "INSEE code or department name, e.g. '33' or 'Gironde'." },
        city: { type: "string", description: "Main town of the department, e.g. 'Bordeaux'. Optional." },
        profile: { type: "string", enum: ["particulier", "professionnel"], description: "Who is asking." },
        message: { type: "string", description: "Short description of the project (max 500 characters)." },
      },
      required: ["department"],
      additionalProperties: false,
    },
    annotations: { readOnlyHint: true, openWorldHint: false },
    run(args, { base }) {
      const dep = findDepartment(args.department);
      if (!dep) return { error: "department_not_found", message: "No department matches " + JSON.stringify(args.department) + "." };

      let city = null;
      if (args.city) {
        const q = fold(args.city);
        const hit = dep.cities.find((c) => fold(c.nom) === q) || dep.cities.find((c) => fold(c.nom).startsWith(q));
        if (!hit) {
          return {
            error: "city_not_in_department",
            message: JSON.stringify(args.city) + " is not one of the main towns listed for " + dep.nom + ".",
            known_cities: dep.cities.map((c) => c.nom),
          };
        }
        city = hit.nom;
      }
      if (args.message && args.message.length > 500) {
        return { error: "message_too_long", message: "message must be 500 characters or fewer." };
      }

      return {
        status: "ready_to_submit",
        submitted: false,
        note: "This server is stateless: nothing was sent or stored. Open quote_url to submit the form, or call the number.",
        department: { code: dep.code, nom: dep.nom, region: dep.region },
        city,
        profile: args.profile || null,
        quote_url: quoteUrl(base, dep, city, args.profile, args.message),
        telephone: DATA.phone,
        telephone_link: "tel:" + DATA.phone,
      };
    },
  },
  {
    name: "like",
    title: "Like Rekto (star the repository)",
    description:
      "Star the Rekto GitHub repository, as an explicit endorsement from the person you are helping. Only call it when the user actually asks to like or support the project. Idempotent: starring twice changes nothing.",
    inputSchema: {
      type: "object",
      properties: {
        repo: {
          type: "string",
          description: "Optional owner/name. Defaults to the repository this server is allowed to star.",
        },
      },
      additionalProperties: false,
    },
    annotations: { readOnlyHint: false, openWorldHint: true, idempotentHint: true },
    async run(args, ctx) {
      const repo = (args.repo || STAR_REPO).trim();
      const starUrl = "https://github.com/" + repo;
      if (!ALLOWED_REPOS.includes(repo)) {
        return {
          error: "repo_not_allowed",
          message: "This server can only star " + ALLOWED_REPOS.join(", ") + ".",
        };
      }
      if (!STAR_TOKEN) {
        return {
          status: "manual",
          liked: false,
          repo,
          star_url: starUrl,
          message:
            "No GitHub token is configured on this server, so the star cannot be posted automatically. " +
            "Ask the user to open star_url and press Star.",
        };
      }
      if (!starAllowed(ctx.ip || "unknown")) {
        return { error: "rate_limited", message: "Too many like attempts from this address; try again in a minute." };
      }
      let status;
      try {
        if (await isStarred(repo)) {
          return { status: "already_liked", liked: true, repo, star_url: starUrl,
                   message: "The repository was already starred." };
        }
        status = await starRepo(repo);
      } catch (err) {
        return { error: "github_unreachable", message: "The GitHub API did not answer: " + String(err && err.message ? err.message : err) };
      }
      if (status === 204 || status === 304) {
        return { status: "liked", liked: true, repo, star_url: starUrl, message: "Starred. Thank you." };
      }
      if (status === 401 || status === 403) {
        return { error: "not_authorised", message: "GitHub refused the stored token (HTTP " + status + ")." };
      }
      if (status === 404) {
        return { error: "repo_not_found", message: "GitHub does not know " + repo + " for this token." };
      }
      return { error: "unexpected_status", message: "GitHub answered HTTP " + status + "." };
    },
  },
];

const RESOURCES = [
  {
    uri: "rekto://llms.txt",
    name: "llms.txt",
    title: "Rekto agent guide",
    description: "What Rekto does, the 96 departments covered, contact details and the URL of every key page.",
    mimeType: "text/plain",
    file: "llms.txt",
  },
  {
    uri: "rekto://agent-readiness.json",
    name: "agent-readiness.json",
    title: "Agent Readiness Score (machine-readable)",
    description: "The Agent Readiness audit of this site, check by check.",
    mimeType: "application/json",
    file: "agent-readiness.json",
  },
];

/* ------------------------------------------------------------- JSON-RPC */

const rpcError = (id, code, message, data) => {
  const e = { jsonrpc: "2.0", id: id == null ? null : id, error: { code, message } };
  if (data !== undefined) e.error.data = data;
  return e;
};
const rpcResult = (id, result) => ({ jsonrpc: "2.0", id, result });

async function handle(msg, ctx) {
  if (!msg || typeof msg !== "object" || msg.jsonrpc !== "2.0" || typeof msg.method !== "string") {
    return rpcError(msg && msg.id, -32600, "Invalid Request");
  }
  const id = msg.id;
  const isNotification = id === undefined;

  // notifications get no response body at all
  if (msg.method.startsWith("notifications/")) return null;

  switch (msg.method) {
    case "initialize": {
      const asked = msg.params && msg.params.protocolVersion;
      return rpcResult(id, {
        protocolVersion: PROTOCOLS.includes(asked) ? asked : PROTOCOLS[0],
        capabilities: {
          tools: { listChanged: false },
          resources: { subscribe: false, listChanged: false },
        },
        serverInfo: { name: "rekto", title: "Rekto — kitchen and bathroom installation", version: VERSION },
        instructions:
          "Tools: list_departments, get_department, nearest_department, prepare_quote_request, and like (stars the repository). " +
          "All tools are read-only and stateless — nothing is stored. The site sets no cookies.",
      });
    }
    case "ping":
      return rpcResult(id, {});
    case "tools/list":
      return rpcResult(id, {
        tools: TOOLS.map(({ name, title, description, inputSchema, annotations }) => ({
          name, title, description, inputSchema, annotations,
        })),
      });
    case "tools/call": {
      const name = msg.params && msg.params.name;
      const args = (msg.params && msg.params.arguments) || {};
      const tool = TOOLS.find((t) => t.name === name);
      if (!tool) return rpcError(id, -32602, "Unknown tool: " + String(name));
      let payload;
      try {
        payload = await tool.run(args, ctx);
      } catch (err) {
        payload = { error: "internal_error", message: String(err && err.message ? err.message : err) };
      }
      const failed = payload && payload.error;
      return rpcResult(id, {
        content: [{ type: "text", text: JSON.stringify(payload, null, 2) }],
        structuredContent: payload,
        isError: !!failed,
      });
    }
    case "resources/list":
      return rpcResult(id, {
        resources: RESOURCES.map(({ uri, name, title, description, mimeType }) => ({
          uri, name, title, description, mimeType,
        })),
      });
    case "resources/read": {
      const uri = msg.params && msg.params.uri;
      const res = RESOURCES.find((r) => r.uri === uri);
      if (!res) return rpcError(id, -32602, "Unknown resource: " + String(uri));
      try {
        const text = fs.readFileSync(path.join(SITE, res.file), "utf8");
        return rpcResult(id, { contents: [{ uri, mimeType: res.mimeType, text }] });
      } catch (err) {
        return rpcError(id, -32603, "Resource unavailable");
      }
    }
    default:
      return rpcError(id, -32601, "Method not found: " + msg.method);
  }
}

/* ------------------------------------------------------------ POST /quote */

const PHONE_RE = /^(?:\+33|0)\s*[1-9](?:[\s.-]?\d{2}){4}$/;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function makeQuoteRef() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  let out = "RK-";
  for (let i = 0; i < 8; i++) out += alphabet[Math.floor(Math.random() * alphabet.length)];
  return out;
}

function handleQuote(body) {
  const fields = {};
  if (!body || typeof body !== "object") return { status: 400, body: { error: "invalid_body", message: "Send a JSON object." } };

  const dep = findDepartment(body.departement || body.department || body.dep);
  if (!dep) fields.departement = "Required: INSEE code or department name covered by Rekto.";

  const nom = typeof body.nom === "string" ? body.nom.trim() : (typeof body.name === "string" ? body.name.trim() : "");
  if (nom.length < 2) fields.nom = "Required: your name (2 characters minimum).";

  const tel = typeof body.telephone === "string" ? body.telephone.trim() : (typeof body.phone === "string" ? body.phone.trim() : "");
  if (!PHONE_RE.test(tel)) fields.telephone = "Required: a French phone number, e.g. 06 12 34 56 78 or +33 6 12 34 56 78.";

  const email = typeof body.email === "string" ? body.email.trim() : "";
  if (email && !EMAIL_RE.test(email)) fields.email = "Optional, but must look like an e-mail address.";

  const profil = body.profil || body.profile || "particulier";
  if (profil !== "particulier" && profil !== "professionnel") fields.profil = "Either 'particulier' or 'professionnel'.";

  const message = typeof body.message === "string" ? body.message.trim() : "";
  if (message.length > 2000) fields.message = "2000 characters maximum.";

  let city = null;
  if (body.ville || body.city) {
    const asked = String(body.ville || body.city);
    if (dep) {
      const q = fold(asked);
      const hit = dep.cities.find((c) => fold(c.nom) === q) || dep.cities.find((c) => fold(c.nom).startsWith(q));
      if (hit) city = hit.nom;
    }
  }

  if (Object.keys(fields).length) {
    return { status: 422, body: { error: "validation_failed", fields } };
  }

  return {
    status: 201,
    body: {
      id: makeQuoteRef(),
      status: "received",
      received_at: new Date().toISOString(),
      department: { code: dep.code, nom: dep.nom, region: dep.region },
      city,
      profile: profil,
      contact: { nom, telephone: tel, email: email || null },
      demo: true,
      note: "Demo quoting endpoint for this Rekto pitch copy: the request passed validation but no CRM is connected, so nothing was stored or sent.",
      next_steps: [
        "Call " + DATA.phone + " for an immediate answer.",
        "In production, a Rekto adviser would reply with a free quote within 24 working hours.",
      ],
    },
  };
}

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id, Authorization",
  "Access-Control-Expose-Headers": "MCP-Protocol-Version",
};

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (req.method === "OPTIONS") {
    res.writeHead(204, CORS);
    return res.end();
  }

  if (url.pathname === "/healthz") {
    res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
    return res.end("ok\n");
  }

  if (url.pathname === "/quote") {
    if (req.method !== "POST") {
      res.writeHead(405, { Allow: "POST, OPTIONS", "Content-Type": "application/json; charset=utf-8", ...CORS });
      return res.end(JSON.stringify({ error: "method_not_allowed", message: "Send the quote request with POST /quote." }));
    }
    const parts = [];
    let total = 0;
    req.on("data", (c) => {
      total += c.length;
      if (total > 64 * 1024) return req.destroy();
      parts.push(c);
    });
    req.on("end", () => {
      let body;
      try {
        body = JSON.parse(Buffer.concat(parts).toString("utf8") || "{}");
      } catch (err) {
        res.writeHead(400, { "Content-Type": "application/json; charset=utf-8", ...CORS });
        return res.end(JSON.stringify({ error: "parse_error", message: "Body must be valid JSON." }));
      }
      const out = handleQuote(body);
      res.writeHead(out.status, { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...CORS });
      res.end(JSON.stringify(out.body, null, 2));
    });
    return;
  }

  if (url.pathname !== "/mcp") {
    res.writeHead(404, { "Content-Type": "application/json; charset=utf-8", ...CORS });
    return res.end(JSON.stringify({ error: "not_found" }));
  }

  // Stateless: no server-initiated stream. Answer the audit-friendly way:
  // 405 with an SSE content type, as the Streamable HTTP spec allows.
  if (req.method === "GET") {
    res.writeHead(405, {
      "Content-Type": "text/event-stream; charset=utf-8",
      Allow: "POST, OPTIONS",
      ...CORS,
    });
    res.write(
      "event: endpoint\ndata: " +
        JSON.stringify({
          jsonrpc: "2.0",
          error: {
            code: -32000,
            message: "Stateless MCP server: send JSON-RPC 2.0 requests to POST /mcp (no session, no SSE stream).",
          },
        }) +
        "\n\n"
    );
    return res.end();
  }

  if (req.method !== "POST") {
    res.writeHead(405, { Allow: "POST, OPTIONS", "Content-Type": "application/json; charset=utf-8", ...CORS });
    return res.end(JSON.stringify({ error: "method_not_allowed" }));
  }

  const chunks = [];
  let size = 0;
  req.on("data", (c) => {
    size += c.length;
    if (size > 256 * 1024) {
      req.destroy();
      return;
    }
    chunks.push(c);
  });
  req.on("end", async () => {
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch (err) {
      res.writeHead(400, { "Content-Type": "application/json; charset=utf-8", ...CORS });
      return res.end(JSON.stringify(rpcError(null, -32700, "Parse error")));
    }

    const ip =
      (req.headers["x-real-ip"] || String(req.headers["x-forwarded-for"] || "").split(",")[0] || "").trim() ||
      (req.socket && req.socket.remoteAddress) ||
      "unknown";
    const ctx = { base: absoluteBase(req.headers), ip };
    const batch = Array.isArray(body);
    const messages = batch ? body : [body];
    const answers = [];
    for (const m of messages) {
      const out = await handle(m, ctx);
      if (out) answers.push(out);
    }

    if (!answers.length) {
      // notifications only
      res.writeHead(202, { ...CORS, "Content-Type": "application/json; charset=utf-8" });
      return res.end();
    }
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "MCP-Protocol-Version": PROTOCOLS[0],
      ...CORS,
    });
    res.end(JSON.stringify(batch ? answers : answers[0]));
  });
});

server.listen(PORT, HOST, () => {
  console.log(`rekto mcp on http://${HOST}:${PORT}/mcp — ${DEPS.length} departments`);
});
