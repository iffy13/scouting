"""Offline tests: buyer-realistic drafts, buyer panel, AI reply route, Samuel profile.
Extracts the pure JS block from dashboard.html and runs it in node with fake data."""
import json, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).parent
html = (ROOT / "site/dashboard.html").read_text()
ai = (ROOT / "functions/api/ai.js").read_text()
stats = (ROOT / "dashboard_stats.py").read_text()
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

m = re.search(r"// BUYER_DRAFT_START.*?// BUYER_DRAFT_END", html, re.S)
check("pure block present", bool(m))
harness = m.group(0) + r"""
const cases = {
  vtuber: {name:"Aliza G", their_reply:"Hi! I need a 3D VTuber model, anime style, rigged for VTube Studio. Budget is $400-600, need it by Friday. I have a reference sheet."},
  capsule: {name:"Dev", post_title:"[Hiring] Steam capsule art, cozy style, launch next month", snippet:"budget $300"},
  seed: {name:"Glam", angle:"collection drops 26 Dec, static carousels only", niche:"aivideo"},
  plain: {name:"Sam", their_reply:"how much?"},
  rit: {name:"RIT Dev", their_reply:"Hi, I'm a student at RIT studying computer and electrical engineering, finishing my game. I pushed the release date and I'm updating my Steam page. I need affordable characters, I'm working on both a 2D and 3D version of the game."},
};
const out = {};
for (const [k,v] of Object.entries(cases)) out[k] = {ask: buyerAsk(v),
  short: realisticDraft(v, {tone:"short", samples:"https://portfolio.iffystudio.site/characters.html"}),
  detailed: realisticDraft(v, {tone:"detailed", services:"3D VTuber characters", contact:"WhatsApp +234000", quote:"Fixed quote, first draft in 48 hours"})};
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
check("node harness runs", r.returncode == 0)
if r.returncode: print(r.stderr[:500])
out = json.loads(r.stdout) if r.returncode == 0 else {}
v = out.get("vtuber", {})
check("extracts deliverable/style/platform", "VTuber" in v.get("ask", {}).get("deliverable", "") and v["ask"]["style"].startswith("anime") and "vtube" in v["ask"]["platform"].lower())
check("extracts stated budget+deadline", "400" in v["ask"]["budget"] and "Friday" in v["ask"]["deadline"])
check("draft mirrors buyer words", "anime" in v["short"] and "$400" in v["short"] and "Friday" in v["short"])
check("no invented price when none set", "$450" not in v["short"] and "48 hours" not in v["short"])
check("detailed uses profile only when given", "WhatsApp" in v["detailed"] and "48 hours" in v["detailed"])
c = out.get("capsule", {})
check("hiring post capsule+budget", "capsule" in c.get("ask", {}).get("deliverable", "") and "300" in c["ask"]["budget"])
check("seed angle hook", "collection drops" in out.get("seed", {}).get("short", ""))
rit = out.get("rit", {})
check("RIT game dev NOT vtuber", "VTuber" not in rit.get("ask", {}).get("deliverable", "VTuber") and "VTuber" not in rit.get("short", "VTuber") and "indie game characters" in rit["ask"]["deliverable"])
check("RIT draft answers affordable/2D+3D/Steam", all(w in rit["short"] for w in ["affordable", "2D and 3D", "Steam"]))
check("discord move in draft", "@iffy_studio" in rit["short"] and "drop yours" in rit["short"])
check("no autofill draft box", "draftFor(m, asks, order)}</textarea>" not in html and "esc(realisticDraft(l" not in html)
check("draft preserved across refresh", "captureDrafts" in html and "restoreDrafts" in html and "DRAFT_STATE" in html)
check("no em dash in fallback draft", "\u2014" not in rit["short"] and "—" not in rit["short"])
check("scroll preserved on refresh", html.count("window.scrollTo(0, sy)") >= 2)
check("plain reply invents nothing", "$" not in out.get("plain", {}).get("short", "$"))
# dashboard wiring
for name, needle in [("buyer panel", "buyerPanel(m)"), ("AI button", 'data-ai="1"'), ("tone buttons", 'data-tone="detailed"'),
                     ("copy button", 'data-copyqr="1"'), ("profile controls", 'id="prof-services"'), ("profile save", "h.profile ="),
                     ("AI fallback", "NOT AI — fallback template"), ("sheet draft", "sheet-draft"), ("opt-out guard", "DO_NOT_MESSAGE")]:
    check("dashboard: " + name, needle in html)
for name, needle in [("default profile", "DEFAULT_PROFILE"), ("default contact Discord+WhatsApp", "Discord (@iffy_studio)"),
                     ("offer tone, no presumption", "Offer, don't presume"), ("saved profile wins", "saved[k]"),
                     ("default label", "default profile")]:
    check("dashboard: " + name, needle in html)
check("AI route default profile", "@iffy_studio" in ai and "Offer, don't presume" in ai and "60-75 words" in ai)
bare = re.compile(r"@iffy(?!\w)")
site_pages = "".join(p.read_text() for p in sorted((ROOT / "site").glob("*.html")))
check("no bare @iffy anywhere (handle is @iffy_studio)",
      not bare.search(html) and not bare.search(ai) and not bare.search(site_pages)
      and "@iffy_studio" in site_pages)
check("AI route password-gated", "x-dash-pass" in ai and 'body.mode === "reply"' in ai)
check("AI prompt guardrails", "Never invent a price" in ai and "DO_NOT_MESSAGE" in ai)
check("stats buyer fields", '"angle"' in stats and '"post_title"' in stats and '"tier", "batch"' in stats)
# inline script syntax
scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
ok = True
for sc in scripts:
    pathlib.Path("/tmp/_dash.js").write_text(sc); rr = subprocess.run(["node", "--check", "/tmp/_dash.js"], capture_output=True, text=True)
    if rr.returncode: ok = False; print(rr.stderr[:400])
check("dashboard inline JS node --check", ok)
print("FAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
