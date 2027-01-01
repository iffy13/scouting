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
// text models for reply drafting (vision list below is for sample frames; reusing it made drafts fail/generic)
const TEXT_MODELS = ["@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-4-scout-17b-16e-instruct", "@cf/qwen/qwen3-30b-a3b-fp8", "@cf/meta/llama-3.1-8b-instruct-fast"];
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
// New Year greeting (boss asked 2027-01-01): on 1 January (UTC) drafts open with the wish, like the
// bulk mail in v1.7.0. Date-gated, so it drops itself on 2 January with no code change.
const isNewYear = () => { const d = new Date(); return d.getUTCMonth() === 0 && d.getUTCDate() === 1; };
async function replyDraft(env, body) {
  const b = body.buyer || {}, given = body.profile || {};
  // Samuel's default About-Me (v1.2.2); any profile field the dashboard sends wins.
  const DEF = { studio: "Iffy Studio",
    services: "Samuel, founder of Iffy Studio: 3D VTuber characters (model + rig, ready to stream) first, 3D game characters/assets, indie capsule art and trailers, photoreal 3D product renders, short AI product/event videos, thumbnails/edits, AI agents, automation, websites/stores.",
    contact: "Easier on Discord? I'm @iffy_studio. Add me, or drop yours and I'll message you. WhatsApp works too if you prefer. Samples: portfolio.iffystudio.site",
    tone: "Offer, don't presume: say what I offer and ask if it would help, never tell them they need it or are looking for it unless they said so. No pressure, nothing pressed against their neck. Friendly, direct, short sentences, price last, one clear question.",
    quote: "Fixed quote before we start, full price upfront, no surprises; timeline confirmed honestly before payment.",
    notes: "Mirror the buyer's ask; sign off Samuel \u00b7 Iffy Studio; first message 60-75 words max, one link, one question." };
  const me = {}; for (const k of Object.keys(DEF)) me[k] = clip(given[k], 900) ? given[k] : DEF[k];
  if (given.prices) me.prices = given.prices;
  const ask = clip(b.ask, 1500);
  // First outreach (Leads -> click lead -> AI draft): buyer has said NOTHING yet.
  // Scout angle/evidence are Samuel's notes, never the buyer's words or need.
  const first = body.first === true || !ask;
  if (!ask && !clip(b.angle, 300)) return json({ message: "Needs the buyer's words or an angle" }, 400);
  const tone = body.tone === "detailed" ? "detailed (5-8 short lines)" : "short (3-5 short lines)";
  // Extracted buyer specifics from the dashboard (buyerAsk) — the facts the draft MUST mirror.
  const sp = b.specifics || {};
  const facts = [[first ? "offer that fits (buyer did NOT ask for this)" : "wants", sp.deliverable], ["quantity", sp.qty], ["style", sp.style], ["platform", sp.platform],
    ["their budget", sp.budget], ["their deadline", sp.deadline], ["references", sp.refs ? "they mentioned references" : ""],
    ["niche", b.niche], ["angle", clip(b.angle, 300)], ["why quality", clip(b.evidence, 400)],
    ["budget-sensitive/affordable", sp.signals && sp.signals.affordable ? "yes — answer affordability directly, starter scope, fixed quote" : ""],
    ["student", sp.signals && sp.signals.student ? "yes" : ""],
    ["2D and 3D versions", sp.signals && sp.signals.both2d3d ? "yes — design once, match across both" : ""],
    ["release/Steam pressure", sp.signals && sp.signals.releasePressure ? "yes — pushed release, updating Steam" : ""]]
    .filter(([, v]) => clip(v, 400)).map(([k, v]) => `- ${k}: ${clip(v, 400)}`);
  const vary = (first
    ? ["Open with one plain observation from the angle, then 'I offer ...'.", "Open 'Hi <name>,' then one observation, then the offer.",
       "Open with the observation, offer two options, ask which would help.", "Open short: observation, offer, one question."]
    : ["Open by naming their exact problem, then the fix.", "Open with a concrete observation about their project, then how you'd solve it.",
       "Open by confirming the scope in their words, then the next step.", "Open with the outcome they want, then how you'd get there."])[Math.abs(Number(body.vary) || 0) % 4];
  const prompt = [
    first ? "Write a FIRST outreach message for Samuel of Iffy Studio. The buyer has NOT asked for anything and has NOT stated any need. Output ONLY the message text, no preamble."
          : "Write a reply draft for Samuel of Iffy Studio to THIS buyer. Output ONLY the message text, no preamble.",
    first ? "SCOUT NOTES (Samuel's research only, NOT the buyer's words. Never turn these into 'you are looking for' or 'you need'):"
          : "BUYER FACTS (use at least two of these specifics, in their own words, in the first two lines — a draft that could be sent to anyone is a failure):",
    facts.length ? facts.join("\n") : "- (no extracted facts; use BUYER SAID below)",
    first ? "BUYER SAID: (nothing. They have not contacted Samuel. Do not invent a request, need or problem for them.)"
          : "BUYER SAID: " + ask,
    "Name: " + clip(b.name, 80) + " | samples link: " + clip(b.samples, 200),
    "Structure: " + vary + " Offer, don't presume: offer the work and ask if it would help. Never claim they need it, are looking for it, or that it will enhance anything, unless the buyer said so themselves. No pressure. Price last.",
    first ? "First-message shape, like Samuel's normal mails: 'Hi <name>, <one observation>. I offer <offer>. Would any of that help? Recent work: <samples link> Easier on Discord? I'm @iffy_studio. Add me, or drop yours and I'll message you. Samuel \u00b7 Iffy Studio' — 60-75 words total, MUST contain the words 'I offer' and a would-it-help question." : "",
    isNewYear() ? "Today is New Year's Day: open the message with the greeting plus the wish, exactly like 'Hi <name>, Happy New Year.' Keep the wish in the first line, before anything else." : "",
    "Classification: VTuber/streaming ONLY if buyer mentions vtuber/streaming/VTube Studio. Game/Steam/2D+3D characters = indie game characters, never VTuber.",
    "First response MUST include near the end: Easier on Discord? I'm @iffy_studio. Add me, or drop yours and I'll message you. WhatsApp as secondary.",
    "Write like a human texting: NO em dashes, single spaces, plain words. Banned: delve, leverage, landscape, elevate, seamless, robust, furthermore, moreover, in today's, game-changer, unlock, journey.",
    "Banned generic lines: 'I came across your project', 'I would love to help', 'hope you're well', 'don't hesitate', 'looking forward to hearing from you'.",
    "Never invent a price, deadline, budget, discount or promise beyond BUYER FACTS/PROFILE. If no price given, ask one easy next-step question.",
    "If the buyer opted out or said not interested, output exactly: DO_NOT_MESSAGE",
    "Plain text, warm and direct, sign off Samuel \u00b7 Iffy Studio. First message: 60-75 words maximum, short. Tone: " + tone + ".",
    "PROFILE: " + clip(JSON.stringify(me), 1600),
  ].join("\n");
  const tried = [];
  for (const model of TEXT_MODELS) {
    try {
      const out = await env.AI.run(model, { messages: [{ role: "user", content: prompt }], max_tokens: 500, temperature: 0.7 });
      const draft = text(out).trim().replace(/\s*[\u2014\u2013]\s*/g, ", ").replace(/,\s*,/g, ",").replace(/[ \t]{2,}/g, " ")
        .replace(/\b(delve( into)?|leverage|elevate|seamless|robust|furthermore,?|moreover,?)\b/gi, "")
        .replace(/[ \t]{2,}/g, " ").replace(/ ([,.!?])/g, "$1");
      // Hard guard: a presumptive draft never reaches the dashboard. Try the next model;
      // if all fail, dashboard falls back to the deterministic offer draft.
      const presumptive = /\b(you(?:'re| are)? (?:looking|searching)|looking for|you (?:still )?need|your need|enhance your|holding (?:it|you) back|slowing (?:down|you))\b/i.test(draft)
        && !(ask && /looking for|\bi need\b|\bwe need\b/i.test(ask));
      const words = draft.split(/\s+/).filter(Boolean).length;
      const bad = !draft ? "empty" : presumptive ? "presumptive wording rejected"
        : first && words > 80 ? `too long (${words} words)`
        : first && !/\bI offer\b/i.test(draft) ? "missing offer framing"
        : first && !draft.includes("@iffy_studio") ? "missing Discord" : "";
      if (!bad) {
        // Deterministic wish: even if the model forgot it, a draft on New Year's Day carries it,
        // riding on the greeting line like the bulk mail. Never past the first-message word guard.
        let out = draft;
        if (isNewYear() && !/happy new year/i.test(out)) {
          const g = /^(hi|hello|hey)\b/i.test(out) ? out.match(/^[^\n,]{1,40},/) : null;
          const wished = g ? out.replace(g[0], g[0] + " Happy New Year.") : "Happy New Year.\n\n" + out;
          if (!(first && wished.split(/\s+/).filter(Boolean).length > 80)) out = wished;
        }
        return json({ model, source: "ai", draft: out.slice(0, 3000) });
      }
      tried.push(model + ": " + bad); continue;
      tried.push(model + ": empty");
    } catch (e) { tried.push(model + ": " + String((e && e.message) || e).slice(0, 160)); }
  }
  return json({ message: "AI models unavailable: " + tried.join(" | "), tried }, 502);
}
