// Dashboard -> GitHub bridge, served by Cloudflare Pages at https://portfolio.iffystudio.site/api/gh/...
//
// Why it exists: the dashboard used to call api.github.com straight from the phone, with a GitHub key kept on the phone. On networks that
// cannot reach GitHub (Glo) every button failed. Now the phone only talks to this site, and this function talks to GitHub with a key kept
// as a Cloudflare secret. The caller proves who they are with the dashboard password (the same one that decrypts the numbers).
//
// It is NOT an open proxy: only the handful of GitHub calls the dashboard needs are allowed, on this one repository.
//
// Secrets (set on the Pages project by the deploy workflow): GH_TOKEN (a fine-grained key for iffy13/scouting with Actions, Contents and
// Variables read and write) and DASHBOARD_PASSWORD.

const REPO = "iffy13/scouting";
const W = "[A-Za-z0-9_.-]+";

const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });

function same(a, b) {                                   // constant-time string compare
  const x = new TextEncoder().encode(a), y = new TextEncoder().encode(b);
  if (x.length !== y.length) return false;
  let d = 0;
  for (let i = 0; i < x.length; i++) d |= x[i] ^ y[i];
  return d === 0;
}

// method + path (after /repos/iffy13/scouting) the dashboard is allowed to use
const RULES = [
  ["GET", new RegExp("^/?$")],                                                              // is the key alive
  ["GET", new RegExp(`^/actions/(runs|workflows)(/${W})?(/runs)?$`)],                       // when did things last run
  ["POST", new RegExp(`^/actions/workflows/${W}\\.yml/dispatches$`)],                       // Send now, Scout now, Check now, Refresh, Test email
  ["GET", new RegExp("^/actions/variables(/[A-Z0-9_]+)?$")],                                // settings
  ["POST", new RegExp("^/actions/variables$")],
  ["PATCH", new RegExp("^/actions/variables/[A-Z0-9_]+$")],
  ["GET", new RegExp("^/contents/(inbox|inbox-log)(/.*)?$")],                               // upload inbox + history
  ["PUT", new RegExp("^/contents/(inbox/.+|inbox-log/uploads\\.json)$")],
  ["DELETE", new RegExp("^/contents/inbox/.+$")],
  ["GET", new RegExp("^/git/ref/heads/(main|inbox)$")],
  ["POST", new RegExp("^/git/refs$")],
  ["DELETE", new RegExp("^/git/refs/heads/inbox$")],
];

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

  if (/%2e|%2f|\.\./i.test(path)) return json({ message: "Not allowed." }, 400);
  if (!RULES.some(([m, re]) => m === request.method && re.test(path))) return json({ message: `Not allowed: ${request.method} ${path}` }, 403);

  let body;
  if (request.method !== "GET" && request.method !== "HEAD") {
    body = await request.arrayBuffer();
    // writes may only touch the upload branch (and the history file on main)
    if (path === "/git/refs" || path.startsWith("/contents/")) {
      let j; try { j = JSON.parse(new TextDecoder().decode(body)); } catch (e) { return json({ message: "Bad request body." }, 400); }
      if (path === "/git/refs" && j.ref !== "refs/heads/inbox") return json({ message: "Not allowed." }, 403);
      if (path.startsWith("/contents/inbox/") && j.branch !== "inbox") return json({ message: "Not allowed." }, 403);
      if (path === "/contents/inbox-log/uploads.json" && j.branch !== "main") return json({ message: "Not allowed." }, 403);
    }
  }

  const up = await fetch(`https://api.github.com/repos/${REPO}${path === "/" ? "" : path}${url.search}`, {
    method: request.method,
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "iffy-dashboard",
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body,
  });
  return new Response(up.body, { status: up.status, headers: { "content-type": up.headers.get("content-type") || "application/json", "cache-control": "no-store" } });
}
