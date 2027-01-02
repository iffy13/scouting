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
// RELEVANCE_START (pure: no env, no fetch; unit-tested offline by test_relevance_drafts.py)
// v1.8.0 relevance fix: the old flow squeezed the buyer's words through the dashboard's
// regex lists (one deliverable, digit quantities, a few styles/platforms, 4 signals) and the
// prompt only forced mirroring 2 specifics, so a draft could pass every guard while ignoring
// half the buyer's email. Now: a checklist is extracted from the FULL buyer text (questions,
// multiple wants, constraints, numbers, concerns), the draft must answer it point by point,
// and a deterministic verifier rejects a draft that drops a point the buyer actually made.
const AI_DELIVERABLES = [[/\b(game|steam|indie|release|2d and 3d|both 2d)\b[^.]{0,120}\bcharacters?\b|\bcharacters?\b[^.]{0,120}\b(game|steam|release)\b/i, "indie game characters", /character/i],
  [/vtuber|vrm|vtube studio|vsee ?face|stream(ing)? (model|avatar)|model for (my )?stream/i, "3D VTuber model, rigged and ready to stream", /vtuber|model/i],
  [/capsule|key art|store art|steam (page )?art/i, "Steam capsule and key art", /capsule|key art/i], [/trailer/i, "game trailer", /trailer/i],
  [/thumbnail/i, "thumbnails", /thumbnail/i], [/ai (video|commercial|ad)|ugc|music video|lyric video|visualizer/i, "AI video", /video/i],
  [/product render|3d render|renders?\b/i, "3D product renders", /render/i], [/miniature|stl|print[- ]ready/i, "print-ready miniature sculpt", /miniature|sculpt/i],
  [/animation|animated|emote/i, "animation", /animat/i], [/logo|branding|banner|overlay|emotes?\b/i, "branding and stream assets", /logo|brand|overlay|emote|banner/i],
  [/website|landing page|store|shopify/i, "website or store", /website|store|site/i], [/\b(bot|automation|scripts?|plugins?|developer|programmer|scripter)\b/i, "development work", /script|bot|automat|develop|plugin/i],
  [/character (art|design|model)|3d character|3d model|rig(ged|ging)?\b/i, "3D character", /character|model/i]];
const AI_QUESTIONS = [["price", /how much|price|pricing|prices|rates?|cost|charge|quote|budget|\$\s?\d|\b\d+\s?(usd|dollars?|eur)\b/i, /price|quote|cost|\$\s?\d|confirm/i, "what it costs / a quote"],
  ["time", /how long|turnaround|deadline|when (can|could|will) you|time ?frame|how soon|how fast|\beta\b/i, /day|week|timeline|deadline|confirm|start/i, "how long it takes / timing"],
  ["samples", /portfolio|examples? of your|samples?|previous work|past work|show me|see (some|more|your) work|have you (made|done)/i, /iffystudio|samples|portfolio|recent work|work:/i, "seeing samples / past work"],
  ["process", /how (does|would|do) (it|this|you) work|what('s| is) the process|what do you need( from me)?|how do we start|what happens (next|first)/i, /step|start|first|need from you|send me|references/i, "how the process works"],
  ["payment", /payment|paypal|upfront|deposit|invoice|milestone|how (do|would) i pay|\bwise\b|crypto/i, /pay|milestone|upfront|invoice|deposit/i, "how payment works"],
  ["revisions", /revision|revise|changes? (included|after)|how many (changes|rounds)|redo|tweaks?/i, /revision|changes|rounds|tweak/i, "revisions / changes included"],
  ["source", /source files?|project files?|\.blend|blend files?|\bfbx\b|\bobj\b|\bpsd\b|layered files?|editable files?/i, /source|files?|blend|fbx|format/i, "source / project files"],
  ["chat", /discord|whatsapp|telegram|\bzoom\b|\bcall\b|dm me|add me/i, /discord|whatsapp|telegram|call/i, "moving to chat"]];
const NUMW = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12 };
function extractChecklist(buyerText, sp) {
  sp = sp || {};
  const raw = String(buyerText || "");
  const t = " " + raw.replace(/\s+/g, " ") + " ";
  const questions = AI_QUESTIONS.filter(([, re]) => re.test(t)).map(([cat, , , label]) => ({ cat, label }));
  const wants = [];
  for (const [re, label] of AI_DELIVERABLES) if (re.test(t) && !wants.includes(label)) wants.push(label);
  if (sp.deliverable && !wants.includes(sp.deliverable)) wants.unshift(sp.deliverable);
  if (Array.isArray(sp.deliverables)) for (const d of sp.deliverables) if (d && !wants.includes(d)) wants.push(d);
  const quantities = [];
  const qre = /\b(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s*(thumbnails?|videos?|renders?|emotes?|characters?|models?|capsules?|trailers?|illustrations?|seconds?|minutes?)\b/gi;
  let qm; while ((qm = qre.exec(t))) { const q = qm[0].trim().replace(/\s+/g, " "); if (!quantities.includes(q)) quantities.push(q); }
  if (sp.qty && !quantities.includes(sp.qty)) quantities.unshift(sp.qty);
  const constraints = [];
  const pushC = c => { c = String(c || "").replace(/\s+/g, " ").trim().slice(0, 90); if (c && !constraints.includes(c)) constraints.push(c); };
  for (const sent of raw.split(/[.!?\n]+/)) {
    const x = sent.trim();
    if (/\b(no|not|never|without|avoid|don'?t want|do not want|must|only|has to|needs? to be)\b/i.test(x) && x.length <= 160 && /chibi|ai|style|files?|format|live ?2d|rig|deadline|budget|revision|source|hand|stock|template/i.test(x)) pushC(x);
  }
  if (/source files?|project files?|\.blend|\bfbx\b/i.test(t)) pushC("source/project files mentioned");
  const sw = t.match(/\b(live ?2d|cubism|blender|maya|unity|unreal engine|after effects|premiere|clip studio|photoshop|substance|vtube studio|vsee ?face)\b/gi);
  if (sw) pushC("software/format: " + [...new Set(sw.map(x => x.trim()))].slice(0, 3).join(", "));
  if (Array.isArray(sp.constraints)) sp.constraints.forEach(pushC);
  const budget = sp.budget || (t.match(/(budget[^.]{0,40}?(?:\$|usd|eur|£|₦|robux)\s?[\d,]+(?:\s?[-–]\s?[\d,]+)?|(?:\$|usd|eur|£|₦)\s?[\d,]+(?:\s?[-–]\s?[\d,]+)?|[\d,]+\s*(?:robux|usd|dollars?))/i) || [""])[0].trim();
  const deadline = sp.deadline || (t.match(/\b(by|before|deadline[: ]+|need(?:ed)? (?:it )?by|launch(?:ing)?(?: on)?|release(?:s|d)?(?: on)?)\s+((?:next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|next (?:week|month)|\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}(?:st|nd|rd|th)?|in (?:\d+|one|two|three|four) (?:days?|weeks?))\b/i) || [""])[0].trim();
  const signals = Object.assign({}, sp.signals || {}, {
    affordable: /\b(affordable|cheap|budget[- ]friendly|student budget|tight budget|low budget|not much money)\b/i.test(t),
    student: /\b(student|university|college|school|rit|degree|studying|engineering)\b/i.test(t),
    both2d3d: /\b(2d and 3d|2d \+ 3d|both 2d|2d version|3d version)\b/i.test(t),
    releasePressure: /\b(pushed (the )?release|release date|finishing (my|the) game|updating (my )?steam|steam page|launch)\b/i.test(t) });
  return { questions, wants: wants.slice(0, 4), quantities, constraints: constraints.slice(0, 4),
    budget, deadline, style: sp.style || "", platform: sp.platform || "", refs: !!sp.refs, signals };
}
function relevanceMisses(draft, cl, first) {
  if (first || !cl) return [];
  const d = String(draft || ""), miss = [];
  for (const q of cl.questions) {
    const row = AI_QUESTIONS.find(a => a[0] === q.cat);
    if (row && !row[2].test(d)) miss.push("buyer asked about " + q.label + " and the draft does not answer it");
  }
  const covered = cl.wants.filter(w => { const row = AI_DELIVERABLES.find(a => a[1] === w); if (row) return row[2].test(d); const kw = (String(w).match(/[a-z]{4,}/i) || [""])[0]; return kw && new RegExp(kw, "i").test(d); });
  if (cl.wants.length > 1 && covered.length < cl.wants.length) miss.push("draft does not mention: " + cl.wants.filter(w => !covered.includes(w)).join(", "));
  if (cl.wants.length === 1 && !covered.length) miss.push("draft does not mention what they want: " + cl.wants[0]);
  for (const c of cl.constraints) {
    const stem = c.match(/live ?2d|chibi|source|blend|fbx|unity|unreal|blender|maya/i);
    if (stem && !new RegExp(stem[0].replace(/\s/g, " ?"), "i").test(d) && !/noted|stick to|keep that|exactly that/i.test(d)) miss.push("draft ignores their constraint: " + c.slice(0, 60));
  }
  if (cl.signals.affordable && !/affordable|starter|scope|fixed quote|fit/i.test(d)) miss.push("buyer is budget-sensitive and the draft does not answer affordability");
  if (cl.signals.both2d3d && !(/2d/i.test(d) && /3d/i.test(d))) miss.push("buyer works on 2D and 3D versions and the draft does not cover both");
  if (cl.signals.releasePressure && !/steam|release/i.test(d)) miss.push("buyer has release/Steam pressure and the draft does not mention it");
  if (cl.budget && !/budget|quote|scope|fit|confirm/i.test(d)) miss.push("buyer stated a budget and the draft does not respond to it");
  if (cl.deadline && !/deadline|timeline|confirm|by then|start/i.test(d)) miss.push("buyer stated a deadline and the draft does not respond to it");
  return miss;
}
// RELEVANCE_END
// First AI pass: read the buyer's full text and return the checklist as JSON. Any failure
// (busy model, bad JSON) falls back to the deterministic checklist above, so drafting never breaks.
async function aiChecklist(env, askText, det) {
  const prompt = ["Read this buyer message and list what the reply MUST cover. Output ONLY JSON, no preamble:",
    '{"questions":["price|time|samples|process|payment|revisions|source|chat"], "wants":["deliverables they asked for"], "constraints":["must/must-not, formats, software, dislikes"]}',
    "questions: use only those category words, and only for questions the buyer actually asked.",
    "wants/constraints: copy the buyer's own key phrases, short. Nothing they did not say.",
    "BUYER SAID: " + String(askText || "").slice(0, 4000)].join("\n");
  for (const model of TEXT_MODELS.slice(0, 2)) {
    try {
      const out = await env.AI.run(model, { messages: [{ role: "user", content: prompt }], max_tokens: 350, temperature: 0.2 });
      const m = /\{[\s\S]*\}/.exec(text(out) || "");
      if (!m) continue;
      const j = JSON.parse(m[0]);
      const cl = JSON.parse(JSON.stringify(det));
      const cats = new Set(cl.questions.map(q => q.cat));
      for (const q of (Array.isArray(j.questions) ? j.questions : [])) {
        const row = AI_QUESTIONS.find(a => a[0] === String(q).toLowerCase() || a[3].includes(String(q).toLowerCase()));
        if (row && !cats.has(row[0])) { cl.questions.push({ cat: row[0], label: row[3] }); cats.add(row[0]); }
      }
      for (const w of (Array.isArray(j.wants) ? j.wants : [])) { const v = clip(w, 90); if (v && !cl.wants.includes(v)) cl.wants.push(v); }
      cl.wants = cl.wants.slice(0, 4);
      for (const c of (Array.isArray(j.constraints) ? j.constraints : [])) { const v = clip(c, 90); if (v && !cl.constraints.includes(v)) cl.constraints.push(v); }
      cl.constraints = cl.constraints.slice(0, 4);
      return cl;
    } catch (e) { continue; }
  }
  return null;
}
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
  const ask = clip(b.ask, 4000);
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
  // v1.8.0: checklist from the FULL buyer text (replies only; first outreach has no buyer words).
  const detChecklist = first ? null : extractChecklist(ask, sp);
  let checklist = detChecklist;
  if (!first) { const aiCl = await aiChecklist(env, ask, detChecklist); if (aiCl) checklist = aiCl; }
  const clLines = checklist ? [
    ...checklist.questions.map(q => "- buyer asked: " + q.label),
    ...(checklist.wants.length ? ["- buyer wants: " + checklist.wants.join(" + ")] : []),
    ...(checklist.quantities.length ? ["- quantities: " + checklist.quantities.join(", ")] : []),
    ...checklist.constraints.map(c => "- constraint: " + c),
    ...(checklist.budget ? ["- their budget: " + checklist.budget] : []),
    ...(checklist.deadline ? ["- their deadline: " + checklist.deadline] : [])] : [];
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
    first ? "" : "BUYER CHECKLIST (answer EVERY point, point by point, in the buyer's own key phrases where natural. Never invent a price, deadline or budget to answer a point: if the answer is not in PROFILE, say honestly what you need from them to confirm it. A draft that drops a checklist point is a failure):",
    ...clLines,
    first ? "" : "SCOUT CONTEXT (Samuel's research / the post title, NOT the buyer's words; never quote it back as something they said): " + clip([b.post_title, b.snippet].filter(Boolean).join(" | "), 600),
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
  const cleanDraft = raw => text(raw).trim().replace(/\s*[\u2014\u2013]\s*/g, ", ").replace(/,\s*,/g, ",").replace(/[ \t]{2,}/g, " ")
    .replace(/\b(delve( into)?|leverage|elevate|seamless|robust|furthermore,?|moreover,?)\b/gi, "")
    .replace(/[ \t]{2,}/g, " ").replace(/ ([,.!?])/g, "$1");
  for (const model of TEXT_MODELS) {
    try {
      let prompt2 = prompt;
      for (let attempt = 0; attempt < 2; attempt++) {
        const out = await env.AI.run(model, { messages: [{ role: "user", content: prompt2 }], max_tokens: 500, temperature: 0.7 });
        const draft = cleanDraft(out);
        if (draft === "DO_NOT_MESSAGE") return json({ model, source: "ai", draft });
        // Hard guard: a presumptive draft never reaches the dashboard. Try the next model;
        // if all fail, dashboard falls back to the deterministic offer draft.
        const presumptive = /\b(you(?:'re| are)? (?:looking|searching)|looking for|you (?:still )?need|your need|enhance your|holding (?:it|you) back|slowing (?:down|you))\b/i.test(draft)
          && !(ask && /looking for|\bi need\b|\bwe need\b/i.test(ask));
        const words = draft.split(/\s+/).filter(Boolean).length;
        let bad = !draft ? "empty" : presumptive ? "presumptive wording rejected"
          : first && words > 80 ? `too long (${words} words)`
          : first && !/\bI offer\b/i.test(draft) ? "missing offer framing"
          : first && !draft.includes("@iffy_studio") ? "missing Discord" : "";
        // Relevance verifier (v1.8.0): a reply that drops a point the buyer actually made
        // gets one rewrite with the missed points named, then the next model.
        const miss = bad ? [] : relevanceMisses(draft, checklist, first);
        if (!bad && miss.length) bad = "relevance: " + miss.join("; ");
        if (!bad) {
          // Deterministic wish: even if the model forgot it, a draft on New Year's Day carries it,
          // riding on the greeting line like the bulk mail. Never past the first-message word guard.
          let finalDraft = draft;
          if (isNewYear() && !/happy new year/i.test(finalDraft)) {
            const g = /^(hi|hello|hey)\b/i.test(finalDraft) ? finalDraft.match(/^[^\n,]{1,40},/) : null;
            const wished = g ? finalDraft.replace(g[0], g[0] + " Happy New Year.") : "Happy New Year.\n\n" + finalDraft;
            if (!(first && wished.split(/\s+/).filter(Boolean).length > 80)) finalDraft = wished;
          }
          return json({ model, source: "ai", draft: finalDraft.slice(0, 3000),
            checklist: checklist ? { questions: checklist.questions.map(q => q.label), wants: checklist.wants, constraints: checklist.constraints } : null });
        }
        if (attempt === 0 && miss.length) {
          prompt2 = prompt + "\n\nREWRITE: your last draft missed these buyer points: " + miss.join("; ") +
            ". Rewrite the reply covering EVERY one of them, in the buyer's own key phrases where natural, keeping every rule above.";
          continue;
        }
        tried.push(model + ": " + bad); break;
      }
    } catch (e) { tried.push(model + ": " + String((e && e.message) || e).slice(0, 160)); }
  }
  return json({ message: "AI models unavailable: " + tried.join(" | "), tried }, 502);
}
