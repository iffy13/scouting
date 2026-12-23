// Portfolio views for the dashboard (counted by /api/hit). Needs the dashboard password, like /api/gh.
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
function same(a, b) {
  const x = new TextEncoder().encode(a), y = new TextEncoder().encode(b);
  if (x.length !== y.length) return false;
  let d = 0; for (let i = 0; i < x.length; i++) d |= x[i] ^ y[i];
  return d === 0;
}

export async function onRequestGet({ request, env }) {
  if (!env.DASHBOARD_PASSWORD || !same(request.headers.get("x-dash-pass") || "", env.DASHBOARD_PASSWORD)) {
    await new Promise(r => setTimeout(r, 700));
    return json({ message: "Wrong dashboard password." }, 401);
  }
  if (!env.VIEWS) return json({ message: "The view counter isn't switched on for this site yet." }, 503);
  const days = Math.min(90, Math.max(1, parseInt(new URL(request.url).searchParams.get("days") || "30", 10)));
  const now = Date.now() + 36e5, list = [];
  for (let i = days - 1; i >= 0; i--) list.push(new Date(now - i * 864e5).toISOString().slice(0, 10));
  const recs = await Promise.all(list.map(d => env.VIEWS.get("d:" + d, "json")));
  const sum = (k) => { const o = {}; recs.forEach(r => r && Object.entries(r[k] || {}).forEach(([n, v]) => { o[n] = (o[n] || 0) + v; })); return Object.entries(o).sort((a, b) => b[1] - a[1]); };
  // opened_by_day keeps the per-day split the aggregate `opened` throws away, so the dashboard can
  // show today / last-7-days / last-viewed per lead. Every day in the window is present (possibly
  // empty) so a reader can tell "no views that day" from an older API that never sent the field.
  const opened_by_day = {};
  list.forEach((d, i) => { opened_by_day[d] = Object.entries((recs[i] && recs[i].opened) || {}).sort((a, b) => b[1] - a[1]); });
  return json({ days, total: recs.reduce((a, r) => a + ((r && r.total) || 0), 0),
    daily: list.map((d, i) => ({ day: d, views: (recs[i] && recs[i].total) || 0 })),
    pages: sum("pages"), refs: sum("refs"), countries: sum("countries"), opened: sum("opened"), opened_by_day });
}
