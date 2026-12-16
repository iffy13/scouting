// Portfolio view counter, on this site itself (no outside service: GoatCounter is blocked on some Nigerian networks).
// Each portfolio page sends one beacon here when it opens. One record per day in the VIEWS store:
// {total, pages, refs, countries, opened: {"<lead code>|<page>": n}}. No cookies, no IP addresses, no personal data:
// the lead code is the short hash already in the email's link.
const BOT = /bot|crawl|spider|slurp|preview|fetch|monitor|headless|lighthouse|python|curl|wget|facebookexternalhit|whatsapp|telegram/i;

export async function onRequestPost({ request, env }) {
  const ok = new Response(null, { status: 204, headers: { "cache-control": "no-store" } });
  if (!env.VIEWS || BOT.test(request.headers.get("user-agent") || "")) return ok;
  let b = {};
  try { b = JSON.parse((await request.text()).slice(0, 2000) || "{}"); } catch (e) { return ok; }
  const page = String(b.p || "/").replace(/[^\w\-./]/g, "").slice(0, 80) || "/";
  if (/dashboard|upload/.test(page)) return ok;
  const ref = /^[0-9a-f]{7}$/.test(String(b.r || "")) ? b.r : "";
  let from = "";
  try { const h = new URL(String(b.f || "")).hostname.replace(/^www\./, ""); if (h && !h.endsWith("iffystudio.site") && !h.endsWith("pages.dev")) from = h.slice(0, 60); } catch (e) {}
  const country = (request.cf && request.cf.country) || "";
  const day = new Date(Date.now() + 36e5).toISOString().slice(0, 10);   // Lagos day, like the rest of the dashboard
  const key = "d:" + day;
  const rec = (await env.VIEWS.get(key, "json")) || { total: 0, pages: {}, refs: {}, countries: {}, opened: {} };
  const inc = (o, k) => { if (k) o[k] = (o[k] || 0) + 1; };
  rec.total += 1; inc(rec.pages, page); inc(rec.refs, from || "direct"); inc(rec.countries, country); if (ref) inc(rec.opened, ref + "|" + page);
  await env.VIEWS.put(key, JSON.stringify(rec), { expirationTtl: 400 * 86400 });
  return ok;
}

export const onRequestGet = () => new Response("POST only", { status: 405 });
