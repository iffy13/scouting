"""Offline tests for niched portfolio viewers. No network, no real credentials:
views_get is stubbed, lead_report/hq_state are fakes, password is a dummy string."""
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import types

ROOT = pathlib.Path(__file__).parent
os.environ["DASHBOARD_PASSWORD"] = "test-only"

lead_report = types.ModuleType("lead_report")
lead_report.where = lambda l: (l.get("source") or "Web", "tool")
hq_state = types.ModuleType("hq_state")
hq_state.lid = lambda email: "lid-" + hashlib.sha1((email or "").encode()).hexdigest()[:6]
sys.modules["lead_report"] = lead_report
sys.modules["hq_state"] = hq_state
sys.path.insert(0, str(ROOT))
import dashboard_stats as ds  # noqa: E402

# --- niche_group: every niche named in the spec, plus unknowns ---
for niche, group in [
    ("vtuber", "vtuber-characters"), ("characters", "vtuber-characters"), ("minis", "vtuber-characters"),
    ("unreal", "indie-games"), ("roblox", "indie-games"), ("minecraft", "indie-games"),
    ("fivem", "indie-games"), ("uefn", "indie-games"), ("fortnite", "indie-games"),
    ("valorant", "indie-games"), ("discord", "indie-games"),
    ("product", "product"), ("aivideo", "aivideo"), ("gaming", "gaming"),
    ("", "other"), (None, "other"), ("underwater-basketry", "other"), (" VTuber ", "vtuber-characters"),
]:
    assert ds.niche_group(niche) == group, (niche, ds.niche_group(niche))

def ref(email):
    return hashlib.sha1(email.strip().lower().encode()).hexdigest()[:7]

LEADS = [
    # A: vtuber, 2 today + 1 six days ago = 3 total / 3 in 7d, emailed, no reply -> hot
    {"email": "a@x.test", "channel": "Aiko", "niche": "vtuber", "country": "JP", "tier": "A",
     "batch": "2026-12-20", "source": "Muse quality batch", "status": "sent",
     "sent_at": "2026-12-20T09:00:00", "url": "https://example.test/aiko", "angle": "debuting soon"},
    # B: roblox, 5 views eight days ago, replied -> not hot, 0 today / 0 in 7d
    {"email": "b@x.test", "game": "Blocky", "niche": "roblox", "status": "replied",
     "sent_at": "2026-12-10T09:00:00", "replied_at": "2026-12-15T09:00:00", "url": "https://example.test/b"},
    # C: product, 1 view 20 days ago, never emailed -> group reply_rate must be None
    {"email": "c@x.test", "channel": "Candle Co", "niche": "product", "status": "new", "url": ""},
    # D: aivideo, 2 views inside 7d (not today), emailed -> hot via 7d rule, views < 3
    {"email": "d@x.test", "channel": "Deli Ads", "niche": "aivideo", "status": "followed_up",
     "sent_at": "2026-12-18T09:00:00", "url": "https://example.test/d"},
    # E: second indie-games viewer (unreal), emailed, no reply, 1 view today; also views a 2nd page
    {"email": "e@x.test", "game": "Echo", "niche": "unreal", "status": "sent",
     "sent_at": "2026-12-22T09:00:00", "url": "https://example.test/e"},
]
TODAY = "2026-12-23"
BY_DAY = {
    "2026-12-03": [[f"{ref('c@x.test')}|3d.html", 1]],
    "2026-12-15": [[f"{ref('b@x.test')}|dev.html", 5]],
    "2026-12-17": [[f"{ref('a@x.test')}|characters.html", 1]],
    "2026-12-21": [[f"{ref('d@x.test')}|ai-video.html", 2]],
    TODAY: [[f"{ref('a@x.test')}|characters.html", 2], [f"{ref('e@x.test')}|steam.html", 1],
            [f"{ref('e@x.test')}|dev.html", 1], ["unknownref|index.html", 9]],
}
OPENED = [[f"{ref('a@x.test')}|characters.html", 3], [f"{ref('b@x.test')}|dev.html", 5],
          [f"{ref('c@x.test')}|3d.html", 1], [f"{ref('d@x.test')}|ai-video.html", 2],
          [f"{ref('e@x.test')}|steam.html", 1], [f"{ref('e@x.test')}|dev.html", 1],
          ["unknownref|index.html", 9]]

ds.views_get = lambda days=30: {"total": 22, "daily": [{"day": TODAY, "views": 4}],
                                "pages": [["characters.html", 3]], "opened": OPENED,
                                "opened_by_day": BY_DAY, "countries": [], "refs": []}
out = ds.portfolio(LEADS)
rows = {(r["name"], r["page"]): r for r in out["opened_by"]}
assert out["opened_by_day_available"] is True
assert out["leads_opened"] == 5, out["leads_opened"]          # unknown ref dropped, E counted once
a = rows[("Aiko", "characters.html")]
assert (a["views"], a["views_today"], a["views_7d"], a["last_viewed"]) == (3, 2, 3, TODAY), a
assert a["group"] == "vtuber-characters" and a["group_label"] == "VTuber & characters"
assert a["emailed"] is True and a["replied"] is False and a["hot"] is True
assert (a["tier"], a["batch"], a["source"], a["country"]) == ("A", "2026-12-20", "Muse quality batch", "JP")
b = rows[("Blocky", "dev.html")]
assert (b["views_today"], b["views_7d"], b["last_viewed"]) == (0, 0, "2026-12-15"), b
assert b["replied"] is True and b["hot"] is False and b["group"] == "indie-games"
c = rows[("Candle Co", "3d.html")]
assert c["emailed"] is False and c["hot"] is False and c["last_viewed"] == "2026-12-03"
d = rows[("Deli Ads", "ai-video.html")]
assert (d["views"], d["views_today"], d["views_7d"], d["hot"]) == (2, 0, 2, True), d

summary = {g["group"]: g for g in out["niche_summary"]}
assert [g["group"] for g in out["niche_summary"]] == ["vtuber-characters", "indie-games", "product", "aivideo"]
assert summary["indie-games"]["viewers"] == 2 and summary["indie-games"]["views"] == 7  # E: 1 viewer, 2 pages
assert summary["indie-games"]["replied"] == 1 and summary["indie-games"]["reply_rate"] == 50.0
assert summary["product"]["reply_rate"] is None and summary["product"]["emailed"] == 0   # honest null, not 0
assert summary["vtuber-characters"]["hot"] == 1 and summary["aivideo"]["hot"] == 1

# --- old API (no opened_by_day): per-day fields are None, never fake zeros ---
ds.views_get = lambda days=30: {"total": 3, "daily": [], "pages": [], "opened": OPENED[:1],
                                "countries": [], "refs": []}
old = ds.portfolio(LEADS)
assert old["opened_by_day_available"] is False
assert old["opened_by"][0]["views_today"] is None
assert old["opened_by"][0]["views_7d"] is None
assert old["opened_by"][0]["last_viewed"] is None
assert old["opened_by"][0]["hot"] is True                       # 30d views >= 3 still works

# --- cap 100 rows, but summary still counts everyone ---
many = [{"email": f"m{i}@x.test", "channel": f"M{i}", "niche": "gaming", "status": "sent",
         "sent_at": "2026-12-22T09:00:00"} for i in range(105)]
ds.views_get = lambda days=30: {"total": 105, "daily": [], "pages": [], "countries": [], "refs": [],
                                "opened": [[f"{ref(f'm{i}@x.test')}|index.html", 1] for i in range(105)],
                                "opened_by_day": {TODAY: [[f"{ref(f'm{i}@x.test')}|index.html", 1] for i in range(105)]}}
capped = ds.portfolio(many)
assert len(capped["opened_by"]) == 100 and capped["leads_opened"] == 105
assert capped["niche_summary"][0]["viewers"] == 105

# --- views.js: opened_by_day added, aggregate kept (backward compatible) ---
views_js = (ROOT / "functions/api/views.js").read_text()
assert "opened_by_day" in views_js and 'opened: sum("opened")' in views_js
assert "opened_by_day[d] = Object.entries" in views_js

# --- dashboard wiring ---
html = (ROOT / "site/dashboard.html").read_text()
for needle in ['id="viewers-card"', 'id="viewer-summary"', 'id="viewer-controls"', 'id="viewer-more"',
               "🔥 Hot", '"Today"', '"7 days"', '"30 days"', "Draft follow-up",
               "Copies a draft — nothing is sent.", "Nothing was sent.", "limit: 50",
               "No lead has opened a sample link yet", "last viewed unknown",
               "reply rate — (no emailed viewers yet)", "drawViewers(p);"]:
    assert needle in html, needle
assert '<table id="opened">' not in html                        # flat table is gone

# --- pure JS helpers + views.js syntax, via node when available ---
node = shutil.which("node")
if node:
    subprocess.run([node, "--check", str(ROOT / "functions/api/views.js")], check=True)
    block = re.search(r"// VIEWERS_START.*?// VIEWERS_END", html, re.S).group(0)
    check = block + """
const assert = require("assert");
assert.equal(viewerGroup({niche: "minis"}), "vtuber-characters");
assert.equal(viewerGroup({niche: "valorant"}), "indie-games");
assert.equal(viewerGroup({niche: "???"}), "other");
assert.equal(viewerGroup({group: "gaming", niche: "vtuber"}), "gaming");
assert.equal(viewerHot({views: 3, replied: false}), true);
assert.equal(viewerHot({views: 2, views_7d: 2, replied: false}), true);
assert.equal(viewerHot({views: 9, replied: true}), false);
assert.equal(viewerHot({views: 2, views_7d: 1, replied: false}), false);
assert.equal(viewerInRange({views_today: 0, views_7d: 2}, "today"), false);
assert.equal(viewerInRange({views_today: 0, views_7d: 2}, "7d"), true);
assert.equal(viewerInRange({}, "30d"), true);
assert.equal(viewerRelDay("2026-12-23", "2026-12-23"), "viewed today");
assert.equal(viewerRelDay("2026-12-22", "2026-12-23"), "viewed yesterday");
assert.equal(viewerRelDay(null, "2026-12-23"), "last viewed unknown");
const s = viewerSummary([{lid: "1", niche: "product", views: 1, status: "new"}]);
assert.equal(s[0].reply_rate, null);
const draft = viewerDraft({name: "Aiko Chan", niche: "vtuber"}, {samples: "https://example.test/characters.html"});
assert.ok(draft.includes("Hi Aiko,"), draft);
assert.ok(draft.includes("3D character"), draft);
assert.ok(!/you (viewed|opened|looked)/i.test(draft), draft);
console.log("viewer JS helpers ok");
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(check)
        tmp = f.name
    subprocess.run([node, tmp], check=True)

    # render smoke test: drawViewers with DOM stubs (grouped sections, hot draft, empty states)
    render_block = re.search(r"// VIEWERS_START.*?(?=\n  /\* ---------- inbox)", html, re.S).group(0)
    smoke = """
const els = {};
const $ = id => els[id] || (els[id] = { innerHTML: "", textContent: "", hidden: false, dataset: {},
  addEventListener() {} });
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt = n => Number(n || 0).toLocaleString();
const safeUrl = u => /^https?:/.test(u || "") ? u : "";
const NICHE_LABEL = { vtuber: "VTuber", roblox: "Roblox", product: "Product renders" };
const toast = () => {}; const DATA = {};
""" + render_block + """
const assert = require("assert");
const rows = [
  { lid: "1", name: "Aiko", niche: "vtuber", group: "vtuber-characters", page: "characters.html",
    source: "Muse quality batch", tier: "A", batch: "2026-12-20", country: "JP", views: 3,
    views_today: 2, views_7d: 3, last_viewed: "2026-12-23", emailed: true, replied: false,
    status: "sent", url: "https://example.test/aiko" },
  { lid: "2", name: "Blocky", niche: "roblox", group: "indie-games", page: "dev.html", source: "Steam",
    views: 5, views_today: 0, views_7d: 0, last_viewed: "2026-12-15", emailed: true, replied: true,
    status: "replied", url: "" },
  { lid: "3", name: "Candle Co", niche: "product", group: "product", page: "3d.html", source: "Web",
    views: 1, views_today: 0, views_7d: 0, last_viewed: "2026-12-03", emailed: false, replied: false,
    status: "new", url: "" },
];
drawViewers({ opened_by: rows, opened_by_day_available: true });
assert.ok(els["opened"].innerHTML.includes("VTuber &amp; characters"), els["opened"].innerHTML);
assert.ok(els["opened"].innerHTML.includes("Indie games"));
assert.ok(els["opened"].innerHTML.includes("🔥"));
assert.ok(els["opened"].innerHTML.includes("Draft follow-up"));
assert.ok(els["opened"].innerHTML.includes("Tier A") && els["opened"].innerHTML.includes("Batch 2026-12-20"));
assert.ok(els["viewer-summary"].innerHTML.includes("reply rate — (no emailed viewers yet)"));
assert.ok(els["viewer-controls"].innerHTML.includes("🔥 Hot (1)"));
assert.equal((els["opened"].innerHTML.match(/Draft follow-up/g) || []).length, 1);  // hot only
VIEWER.group = "hot"; VIEWER.range = "today"; drawViewers({ opened_by: rows, opened_by_day_available: true });
assert.ok(els["opened"].innerHTML.includes("Aiko") && !els["opened"].innerHTML.includes("Blocky"));
VIEWER.group = "product"; drawViewers({ opened_by: rows, opened_by_day_available: true });
assert.ok(els["opened"].innerHTML.includes("No Product renders viewers today yet."));
VIEWER.group = "all"; VIEWER.range = "30d"; drawViewers({ opened_by: [], opened_by_day_available: false });
assert.ok(els["opened"].innerHTML.includes("No lead has opened a sample link yet."));
console.log("viewer render smoke ok");
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(smoke)
        tmp = f.name
    subprocess.run([node, tmp], check=True)

print("niched viewers ok")
