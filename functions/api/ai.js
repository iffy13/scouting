// Dashboard -> Cloudflare Workers AI: looks at frames of an uploaded sample and fills in where it goes, a title, a short label
// and a caption. Served by Cloudflare Pages at https://portfolio.iffystudio.site/api/ai. Runs on your own Cloudflare account
// (the AI binding in wrangler.toml), so no AI key is kept on the phone.
//
// The caller proves who they are with the dashboard password, like /api/gh. It only answers the one question below: it is not
// an open AI endpoint.

const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });

function same(a, b) {
  const x = new TextEncoder().encode(a), y = new TextEncoder().encode(b);
  if (x.length !== y.length) return false;
  let d = 0;
  for (let i = 0; i < x.length; i++) d |= x[i] ^ y[i];
  return d === 0;
}

// vision models, best first: if one is busy or unavailable the next is tried
const MODELS = ["@cf/meta/llama-4-scout-17b-16e-instruct", "@cf/qwen/qwen3.8-27b", "@cf/meta/llama-3.2-11b-vision-instruct"];

function text(out) {
  if (!out) return "";
  if (typeof out === "string") return out;
  if (typeof out.response === "string") return out.response;
  if (out.response && typeof out.response === "object") return JSON.stringify(out.response);
  const c = out.choices && out.choices[0] && out.choices[0].message;
  return (c && c.content) || "";
}

async function ask(env, model, prompt, frames) {
  if (model.includes("llama-3.2")) {   // this one takes a single image, and asks once for the licence to be accepted
    const run = () => env.AI.run(model, { messages: [{ role: "user", content: prompt }], image: frames[0], max_tokens: 400 });
    try { return text(await run()); } catch (e) {
      if (!/agree/i.test(String(e && e.message))) throw e;
      await env.AI.run(model, { prompt: "agree" });
      return text(await run());
    }
  }
  const content = [{ type: "text", text: prompt }].concat(frames.map(f => ({ type: "image_url", image_url: { url: f } })));
  return text(await env.AI.run(model, { messages: [{ role: "user", content }], max_tokens: 400, temperature: 0.3 }));
}

export async function onRequest({ request, env }) {
  if (request.method === "OPTIONS") return new Response(null, { status: 204 });
  if (request.method !== "POST") return json({ message: "POST only" }, 405);
  if (!env.DASHBOARD_PASSWORD) return json({ message: "The secure link is not set up yet (missing DASHBOARD_PASSWORD on Cloudflare)." }, 503);
  if (!same(request.headers.get("x-dash-pass") || "", env.DASHBOARD_PASSWORD)) {
    await new Promise(r => setTimeout(r, 700));
    return json({ message: "Wrong dashboard password." }, 401);
  }
  if (!env.AI) return json({ message: "Cloudflare AI is not switched on for this site yet." }, 503);
  let body;
  try { body = await request.json(); } catch (e) { return json({ message: "Bad request" }, 400); }
  if (body.mode === "reply") return replyDraft(env, body);
  const prompt = String(body.prompt || "").slice(0, 6000);
  const frames = (Array.isArray(body.frames) ? body.frames : []).filter(f => typeof f === "string" && /^data:image\/(jpeg|png|webp);base64,/.test(f) && f.length < 1_500_000).slice(0, 3);
  if (!prompt || !frames.length) return json({ message: "Needs a prompt and at least one frame" }, 400);
  const tried = [];
  for (const model of MODELS) {
    try {
      const out = await ask(env, model, prompt, frames);
      const m = /\{[\s\S]*\}/.exec(out || "");
      if (!m) { tried.push(`${model}: no JSON`); continue; }
      return json({ model, result: JSON.parse(m[0]) });
    } catch (e) {
      tried.push(`${model}: ${String((e && e.message) || e).slice(0, 120)}`);
    }
  }
  return json({ message: "The AI couldn't read this one", tried }, 502);
}

// Buyer-realistic reply drafting: structured buyer + Samuel profile in, editable draft out.
// Server builds the prompt so guardrails can't be edited away by the caller. Never sends anything.
const clip = (v, n) => String(v || "").replace(/\s+/g, " ").trim().slice(0, n);
async function replyDraft(env, body) {
  const b = body.buyer || {}, given = body.profile || {};
  // Samuel's default About-Me (v1.2.2); any profile field the dashboard sends wins.
  const DEF = { studio: "Iffy Studio",
    services: "Samuel, founder of Iffy Studio: 3D VTuber characters (model + rig, ready to stream) first, 3D game characters/assets, indie capsule art and trailers, photoreal 3D product renders, short AI product/event videos, thumbnails/edits, AI agents, automation, websites/stores.",
    contact: "Reach me on Discord (Iffy Studio) \u2014 and if you have WhatsApp, we can chat there, it's faster for sharing files and updates. Samples: portfolio.iffystudio.site",
    tone: "Solution-first: bring a fix for the issue they're currently facing, never sound like I just want their money and to disappear. Friendly, direct, confident, short sentences. Their problem first, my work second, price last. No hype, no pressure, one clear question at the end.",
    quote: "Fixed quote before we start, full price upfront, no surprises; timeline confirmed honestly before payment.",
    notes: "Mirror the buyer's ask; sign off Samuel \u00b7 Iffy Studio; under ~90 words, one link, one question." };
  const me = {}; for (const k of Object.keys(DEF)) me[k] = clip(given[k], 900) ? given[k] : DEF[k];
  if (given.prices) me.prices = given.prices;
  const ask = clip(b.ask, 1500);
  if (!ask && !clip(b.angle, 300)) return json({ message: "Needs the buyer's words or an angle" }, 400);
  const tone = body.tone === "detailed" ? "detailed (5-8 short lines)" : "short (3-5 short lines)";
  const prompt = [
    "Write a reply draft for Samuel of Iffy Studio to send to a buyer. Output ONLY the message text, no preamble.",
    "Rules: mirror what the buyer actually asked (deliverable, style, quantity, platform).",
    "Never invent a price, deadline, budget, discount or promise. Only use price/turnaround/contact details given in PROFILE below; if none given, ask one easy next-step question instead.",
    "If the buyer opted out or said not interested, output exactly: DO_NOT_MESSAGE",
    "Plain text, warm and direct, sign off as Samuel. Tone: " + tone + ".",
    "PROFILE: " + clip(JSON.stringify(me), 2400),
    "BUYER: " + clip(JSON.stringify({ name: b.name, niche: b.niche, source: b.source, tier: b.tier, audience: b.subscribers, country: b.country, angle: clip(b.angle, 300), evidence: clip(b.evidence, 400), post: clip(b.post_title, 200), samples: clip(b.samples, 200) }), 1600),
    "BUYER SAID: " + ask,
  ].join("\n");
  const tried = [];
  for (const model of MODELS) {
    try {
      const out = await env.AI.run(model, { messages: [{ role: "user", content: prompt }], max_tokens: 500, temperature: 0.4 });
      const draft = text(out).trim();
      if (draft) return json({ model, draft: draft.slice(0, 3000) });
      tried.push(model + ": empty");
    } catch (e) { tried.push(model + ": " + String((e && e.message) || e).slice(0, 120)); }
  }
  return json({ message: "The AI couldn't draft this one", tried }, 502);
}
