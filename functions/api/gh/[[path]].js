// Dashboard -> GitHub bridge, served by Cloudflare Pages at https://portfolio.iffystudio.site/api/gh/...
//
// Why it exists: the dashboard used to call api.github.com straight from the phone, with a GitHub key kept on the phone. On networks that
// cannot reach GitHub (Glo) every button failed. Now the phone only talks to this site, and this function talks to GitHub with a key kept
// as a Cloudflare secret. The caller proves who they are with the dashboard password (the same one that decrypts the numbers).
//
// It is NOT an open proxy: only the handful of GitHub calls the dashboard needs are allowed, on this one repository. Workflow
// dispatches are allowlisted per workflow with validated inputs (see DISPATCH below), so holding the dashboard password does not
// mean being able to run any workflow with any input. Anything else is refused before GitHub is contacted.
//
// Secrets (set on the Pages project by the deploy workflow): GH_TOKEN (a fine-grained key for iffy13/scouting with Actions, Contents and
// Variables read and write) and DASHBOARD_PASSWORD.

const REPO = "iffy13/scouting";

const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
const deny = (status = 403) => json({ message: "Not allowed." }, status);

function same(a, b) {                                   // constant-time string compare
  const x = new TextEncoder().encode(a), y = new TextEncoder().encode(b);
  if (x.length !== y.length) return false;
  let d = 0;
  for (let i = 0; i < x.length; i++) d |= x[i] ^ y[i];
  return d === 0;
}

// ---- what the dashboard may dispatch, and with which inputs ----
// Each validator returns true only for the exact shapes dashboard.html / publish.js send.
// ref is always "main" (checked separately); unknown input keys are always refused.
const isBool = v => v === true || v === false || v === "true" || v === "false";
const oneOf = (...vals) => v => vals.includes(v);
const match = re => v => typeof v === "string" && re.test(v);
const HEX_ID = /^[0-9a-f]{12}$/;                        // dashboard reply ids (rid(): 6 random bytes as hex)

function validSpec(v) {                                 // publish_sample spec: JSON built by publish.js
  if (typeof v !== "string" || v.length > 4000) return false;
  let s; try { s = JSON.parse(v); } catch (e) { return false; }
  if (!s || typeof s !== "object" || Array.isArray(s)) return false;
  const keys = ["src", "title", "meta", "caption", "first", "gallery", "page", "section", "section_title", "eyebrow"];
  if (Object.keys(s).some(k => !keys.includes(k))) return false;
  if (typeof s.src !== "string" || !/^inbox\/[A-Za-z0-9._/-]+$/.test(s.src) || s.src.includes("..")) return false;
  if (!/\.(mp4|mov|webm|m4v|mkv|png|jpe?g|webp|gif)(\.part\d{3})?$/i.test(s.src)) return false;
  if (typeof s.title !== "string" || !s.title.trim() || s.title.length > 80 || /[\r\n]/.test(s.title)) return false;
  if (s.meta !== undefined && (typeof s.meta !== "string" || s.meta.length > 40)) return false;
  if (s.caption !== undefined && (typeof s.caption !== "string" || s.caption.length > 300)) return false;
  if (s.first !== undefined && typeof s.first !== "boolean") return false;
  if (s.gallery !== undefined && !["roblox", "minecraft"].includes(s.gallery)) return false;
  const pages = ["index.html", "ai-video.html", "animation.html", "dev.html", "characters.html", "3d.html", "steam.html", "minecraft.html", "games.html", "gaming.html", "thumbnails.html"];
  if (s.page !== undefined && !pages.includes(s.page)) return false;
  if (s.section !== undefined && (typeof s.section !== "string" || !/^[a-z0-9-]{0,60}$/.test(s.section))) return false;
  for (const k of ["section_title", "eyebrow"]) if (s[k] !== undefined && (typeof s[k] !== "string" || s[k].length > 60)) return false;
  return true;
}

// workflow file -> { input name: validator, ... }; inputs not listed here are refused.
// "required" inputs must be present. This mirrors the dashboard buttons exactly:
// Send now / Preview, Scout now, Check now, Refresh, Send now (leads), Send reply,
// marketer scout/send/watch + reply, Test email / mailbox check, push test, Publish sample.
const DISPATCH = {
  "roblox_outreach.yml": { dry_run: isBool, any_hour: isBool },
  "roblox_scout.yml": { only: oneOf("auto", "posts", "emails", "langs") },
  "roblox_hot.yml": {},
  "portfolio_site.yml": {},
  "send_lead.yml": {
    lids: { required: true, ok: match(/^[0-9a-f]{10}(,[0-9a-f]{10}){0,19}$/) },
    box: match(/^[A-Za-z0-9._-]{1,64}$/),
  },
  "send_reply.yml": { id: { required: true, ok: match(HEX_ID) } },
  "marketers.yml": { reply: match(HEX_ID), mode: oneOf("scout", "send", "watch") },
  "test_email.yml": { check: isBool },
  "notify_test.yml": {},
  "publish_sample.yml": { spec: { required: true, ok: validSpec } },
};
// workflows whose run list the dashboard reads (dispatchable ones + job-status tiles)
const RUNS_READ = new Set([...Object.keys(DISPATCH), "job_posts_fast.yml", "watchdog.yml"]);
// Actions variables the dashboard reads/writes: Controls settings + encrypted HQ state
const VARIABLES = new Set(["ROBLOX_OUTREACH_PAUSED", "ROBLOX_DAILY_CAP", "ROBLOX_SEND_FROM_HOUR", "ROBLOX_SEND_TO_HOUR",
  "SKIP_COUNTRIES", "MAILBOX_MAX", "YT_SHARE", "ROBLOX_MAILBOXES_OFF", "NICHE_SHARES", "HQ_STATE"]);

function validDispatch(wf, body) {
  const spec = DISPATCH[wf];
  if (!spec || !body || typeof body !== "object" || Array.isArray(body)) return false;
  if (Object.keys(body).some(k => !["ref", "inputs"].includes(k))) return false;
  if (body.ref !== "main") return false;
  const inputs = body.inputs === undefined ? {} : body.inputs;
  if (!inputs || typeof inputs !== "object" || Array.isArray(inputs)) return false;
  for (const [k, v] of Object.entries(inputs)) {
    const rule = spec[k];
    if (!rule) return false;
    if (!(typeof rule === "function" ? rule(v) : rule.ok(v))) return false;
  }
  for (const [k, rule] of Object.entries(spec)) if (rule.required && !(k in inputs)) return false;
  if (wf === "marketers.yml" && ("reply" in inputs) === ("mode" in inputs)) return false;   // exactly one of reply / mode
  return true;
}

function validQuery(url) {                              // only the query params the dashboard sends
  for (const [k, v] of url.searchParams) {
    if (k === "per_page") { if (!/^\d{1,3}$/.test(v) || +v < 1 || +v > 100) return false; }
    else if (k === "status") { if (!["queued", "in_progress", "completed", "waiting", "pending"].includes(v)) return false; }
    else if (k === "ref") { if (!["main", "inbox"].includes(v)) return false; }
    else if (k === "t") { if (!/^\d{1,20}$/.test(v)) return false; }
    else return false;
  }
  return true;
}

export async function onRequest({ request, env }) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/^\/api\/gh/, "") || "/";
  if (request.method === "OPTIONS") return new Response(null, { status: 204 });

  if (!env.GH_TOKEN || !env.DASHBOARD_PASSWORD) return json({ message: "The secure link is not set up yet (missing GH_TOKEN or DASHBOARD_PASSWORD on Cloudflare)." }, 503);
  if (!same(request.headers.get("x-dash-pass") || "", env.DASHBOARD_PASSWORD)) {
    await new Promise(r => setTimeout(r, 700));         // slows down password guessing
    return json({ message: "Wrong dashboard password." }, 401);
  }
  if (path === "/ping") return json({ ok: true });
  if (/%2e|%2f|%5c|\.\./i.test(path) || !validQuery(url)) return deny(400);

  const gh = (p, opts = {}) => fetch(`https://api.github.com/repos/${REPO}${p}`, {
    ...opts,
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "iffy-dashboard",
      ...(opts.body ? { "Content-Type": "application/json" } : {}),
    },
  });
  const forward = async (p, opts) => {
    const up = await gh(p, opts);
    return new Response(up.body, { status: up.status, headers: { "content-type": up.headers.get("content-type") || "application/json", "cache-control": "no-store" } });
  };
  const readJson = async () => {
    const buf = await request.arrayBuffer();
    if (buf.byteLength > 16 * 1024 * 1024) return null;    // upload parts are 8 MB; nothing legitimate is bigger
    try { return { buf, j: JSON.parse(new TextDecoder().decode(buf)) }; } catch (e) { return null; }
  };

  let m;
  if (request.method === "GET" && path === "/") return forward("");                                     // is the key alive
  if (request.method === "GET" && (m = path.match(/^\/actions\/workflows\/([A-Za-z0-9_.-]+\.yml)\/runs$/))) {
    if (!RUNS_READ.has(m[1])) return deny();
    return forward(path + url.search);                                                                  // when did things last run
  }
  if (request.method === "POST" && (m = path.match(/^\/actions\/workflows\/([A-Za-z0-9_.-]+\.yml)\/dispatches$/))) {
    const body = await readJson();
    if (!body) return deny(400);
    if (!validDispatch(m[1], body.j)) return deny();
    return forward(path, { method: "POST", body: body.buf });
  }
  if (request.method === "POST" && (m = path.match(/^\/actions\/runs\/(\d{1,20})\/cancel$/))) {
    // "apply settings now" cancels the current sending run only; verify the run really is that workflow
    const run = await gh(`/actions/runs/${m[1]}`);
    if (!run.ok) return deny();
    const info = await run.json().catch(() => null);
    if (!info || info.path !== ".github/workflows/roblox_outreach.yml") return deny();
    return forward(path, { method: "POST" });
  }
  if ((m = path.match(/^\/actions\/variables(?:\/([A-Z0-9_]+))?$/))) {
    const name = m[1];
    if (request.method === "GET" && name && VARIABLES.has(name)) return forward(path);
    if ((request.method === "POST" && !name) || (request.method === "PATCH" && name && VARIABLES.has(name))) {
      const body = await readJson();
      if (!body) return deny(400);
      const j = body.j, cap = j && j.name === "HQ_STATE" ? 512 * 1024 : 2000;
      if (!j || Object.keys(j).some(k => !["name", "value"].includes(k)) || !VARIABLES.has(j.name)
          || (name && j.name !== name) || typeof j.value !== "string" || j.value.length > cap) return deny();
      return forward(path, { method: request.method, body: body.buf });
    }
    return deny();
  }
  if (request.method === "GET" && /^\/contents\/(inbox|inbox-log)(\/.*)?$/.test(path)) return forward(path + url.search);
  if ((request.method === "PUT" && /^\/contents\/(inbox\/.+|inbox-log\/uploads\.json)$/.test(path))
      || (request.method === "DELETE" && /^\/contents\/inbox\/.+$/.test(path))) {
    // writes may only touch the upload branch (and the history file on main)
    const body = await readJson();
    if (!body) return deny(400);
    const j = body.j;
    if (!j || typeof j !== "object" || Object.keys(j).some(k => !["message", "content", "branch", "sha"].includes(k))) return deny();
    if (path.startsWith("/contents/inbox/") && j.branch !== "inbox") return deny();
    if (path === "/contents/inbox-log/uploads.json" && j.branch !== "main") return deny();
    if (typeof j.message !== "string" || j.message.length > 500) return deny();
    if (request.method === "PUT" && (typeof j.content !== "string" || !/^[A-Za-z0-9+/=\s]*$/.test(j.content))) return deny();
    if (j.sha !== undefined && !/^[0-9a-f]{40}$/.test(j.sha)) return deny();
    return forward(path, { method: request.method, body: body.buf });
  }
  if (request.method === "GET" && /^\/git\/ref\/heads\/(main|inbox)$/.test(path)) return forward(path);
  if (request.method === "POST" && path === "/git/refs") {
    const body = await readJson();
    if (!body) return deny(400);
    const j = body.j;
    if (!j || Object.keys(j).some(k => !["ref", "sha"].includes(k)) || j.ref !== "refs/heads/inbox"
        || !/^[0-9a-f]{40}$/.test(j.sha || "")) return deny();
    return forward(path, { method: "POST", body: body.buf });
  }
  if (request.method === "DELETE" && path === "/git/refs/heads/inbox") return forward(path, { method: "DELETE" });

  return deny();
}
