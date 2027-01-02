"""Relevance fix (v1.8.1): drafts must answer what the buyer actually said.

Offline: extracts the pure JS blocks (dashboard BUYER_DRAFT block and the ai.js
RELEVANCE block) and runs them in node against fixtures, plus string checks on
the wiring. Fixtures: the RIT regression case, a multi-ask buyer, a buyer with
constraints, a spelled-out quantity, and a follow-up reply where context matters.
"""
import json, pathlib, re, subprocess

ROOT = pathlib.Path(__file__).parent
html = (ROOT / "site/dashboard.html").read_text()
ai = (ROOT / "functions/api/ai.js").read_text()
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

check("VERSION is 1.9.0", (ROOT / "VERSION").read_text().strip() == "1.9.0")
check("ai.js reads the full reply (clip 4000)", "clip(b.ask, 4000)" in ai)
check("ai.js has a checklist pass with deterministic fallback", "aiChecklist" in ai and "extractChecklist" in ai)
check("ai.js prompt forces point-by-point answers", "answer EVERY point" in ai)
check("ai.js verifier rewrites once with missed points named", "REWRITE: your last draft missed" in ai and "relevanceMisses" in ai)
check("scout context labelled as not buyer words in ai.js", "NOT the buyer's words" in ai)
check("dashboard sends expanded specifics + separate snippet", "deliverables: a.deliverables" in html and 'snippet: m.snippet || ""' in html)
check("buyer panel shows the checklist", '"Asked"' in html and '"Constraints"' in html and '"Also wants"' in html)
check("existing guards kept", "presumptive wording rejected" in ai and "DO_NOT_MESSAGE" in ai and "@iffy_studio" in ai)

m1 = re.search(r"// BUYER_DRAFT_START.*?// BUYER_DRAFT_END", html, re.S)
m2 = re.search(r"// RELEVANCE_START.*?// RELEVANCE_END", ai, re.S)
check("pure blocks present", bool(m1) and bool(m2))
harness = m1.group(0) + "\n" + m2.group(0) + r"""
const RIT = "Hi, I'm a student at RIT studying computer and electrical engineering, finishing my game. I pushed the release date and I'm updating my Steam page. I need affordable characters, I'm working on both a 2D and 3D version of the game.";
const cases = {
  rit: {name:"RIT Dev", their_reply: RIT},
  multi: {name:"Multi", their_reply:"Hi, I need two characters and a trailer for my game. How much would that cost and how long would it take? Can I see samples of your past work? How many revisions are included?"},
  constrained: {name:"Con", their_reply:"I need a VTuber model in Live2D, no chibi style please, and I need the source files at the end. What do you deliver the files in?"},
  spelled: {name:"Spell", their_reply:"I need three thumbnails for my YouTube channel, how much?"},
  followup: {name:"Fol", post_title:"[Hiring] game characters", snippet:"indie dev post", their_reply:"That sounds good, but can you do it by next Friday and include the source files?"},
};
const out = {};
for (const [k,v] of Object.entries(cases)) out[k] = {ask: buyerAsk(v),
  draft: realisticDraft(v, {tone:"short", samples:"https://portfolio.iffystudio.site/characters.html", quote:"Fixed quote before we start."})};
const clRit = extractChecklist(RIT, {});
const goodRit = "Hi there, the characters in a style that matches across both the 2D and 3D versions, got it. On keeping it affordable as a student: a smaller starter set first, fixed quote upfront. With the release pushed and Steam being updated, I can scope it to your Steam screenshots. Easier on Discord? I'm @iffy_studio. Samuel";
const generic = "Hi there, thanks for getting back to me. I do 3D work and can help with your project. Let me know if you want to talk. Samuel";
const clMulti = extractChecklist(cases.multi.their_reply, {});
const clCon = extractChecklist(cases.constrained.their_reply, {});
const goodCon = "Hi, a VTuber model in Live2D, noted, and no chibi style. I can include the source files, tell me the formats you need and I will confirm. Samuel";
out._cl = {rit: clRit, multi: clMulti, con: clCon,
  ritGoodMisses: relevanceMisses(goodRit, clRit, false), ritGenericMisses: relevanceMisses(generic, clRit, false),
  conGoodMisses: relevanceMisses(goodCon, clCon, false), conGenericMisses: relevanceMisses(generic, clCon, false),
  firstMisses: relevanceMisses(generic, clRit, true)};
console.log(JSON.stringify(out));
"""
r = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
check("node harness runs", r.returncode == 0)
if r.returncode: print(r.stderr[:800])
out = json.loads(r.stdout) if r.returncode == 0 else {}

rit = out.get("rit", {})
check("RIT: wants are indie game characters, NOT VTuber", "indie game characters" in rit.get("ask", {}).get("deliverables", []) and not any("VTuber" in d for d in rit.get("ask", {}).get("deliverables", [])))
check("RIT: signals affordable/student/2D+3D/Steam all seen", all(rit.get("ask", {}).get("signals", {}).get(k) for k in ["affordable", "student", "both2d3d", "releasePressure"]))
check("RIT: fallback draft mirrors affordable + 2D and 3D + Steam, no VTuber", all(w in rit.get("draft", "") for w in ["affordable", "2D and 3D", "Steam"]) and "VTuber" not in rit.get("draft", "VTuber"))
cl = out.get("_cl", {})
check("RIT checklist: wants + signals extracted server-side", "indie game characters" in cl.get("rit", {}).get("wants", []) and cl.get("rit", {}).get("signals", {}).get("both2d3d") is True)
check("verifier passes a relevant RIT draft", cl.get("ritGoodMisses") == [])
check("verifier rejects a generic RIT draft", len(cl.get("ritGenericMisses") or []) >= 2)
check("verifier never blocks first outreach", cl.get("firstMisses") == [])

multi = out.get("multi", {})
mq = [q["cat"] for q in multi.get("ask", {}).get("questions", [])]
check("multi-ask: questions price/time/samples/revisions all extracted", all(c in mq for c in ["price", "time", "samples", "revisions"]))
check("multi-ask: BOTH deliverables extracted", "indie game characters" in multi.get("ask", {}).get("deliverables", []) and "game trailer" in multi.get("ask", {}).get("deliverables", []))
check("multi-ask: spelled quantity 'two characters' extracted", "two characters" in multi.get("ask", {}).get("quantities", []))
check("multi-ask: fallback draft mentions the trailer and answers price/time/revisions",
      "trailer" in multi.get("draft", "") and "On price" in multi.get("draft", "") and "On timing" in multi.get("draft", "") and "revisions" in multi.get("draft", ""))
check("multi-ask checklist: 4 questions, 2 wants server-side", len(cl.get("multi", {}).get("questions", [])) >= 4 and len(cl.get("multi", {}).get("wants", [])) >= 2)

con = out.get("constrained", {})
check("constraints: Live2D software seen", any("live2d" in x.lower() for x in con.get("ask", {}).get("software", [])))
check("constraints: no-chibi + source files captured", any("chibi" in c.lower() for c in con.get("ask", {}).get("constraints", [])) and any("source" in c.lower() for c in con.get("ask", {}).get("constraints", [])))
check("constraints: fallback draft notes them and answers source files", "Noted:" in con.get("draft", "") and "source files" in con.get("draft", ""))
check("verifier passes a draft that honours the constraints", cl.get("conGoodMisses") == [])
check("verifier rejects a draft that ignores the constraints", len(cl.get("conGenericMisses") or []) >= 1)

sp = out.get("spelled", {})
check("spelled quantity: 'three thumbnails' extracted and used, not duplicated", "three thumbnails" in sp.get("ask", {}).get("quantities", []) and "three thumbnails" in sp.get("draft", "") and "thumbnails thumbnails" not in sp.get("draft", ""))

fol = out.get("followup", {})
check("follow-up: deadline 'next Friday' + source question from the reply itself", "Friday" in fol.get("ask", {}).get("deadline", "") and "source" in [q["cat"] for q in fol.get("ask", {}).get("questions", [])])
check("follow-up: wants come from their reply, not the scout post", fol.get("ask", {}).get("deliverables", []) == [])
check("follow-up: draft answers deadline + source files", "Friday" in fol.get("draft", "") and "source files" in fol.get("draft", ""))

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
