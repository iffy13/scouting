#!/usr/bin/env python3
"""Lead scores (0-100) and what the replies teach.

learn(leads) looks at every lead already emailed and works out the reply rate for each source, line of work, kind of
business and country. score(lead, learned) then rates a waiting lead: how well it fits what you sell, whether the address
is the business's own, whether it's in a market that pays, how fresh it is, and how leads like it have replied so far.
The sending run emails the best scores first and holds the weakest; the dashboard shows the score on each lead and the
reply rates on the Leads page.

  python lead_score.py            print the reply rates from the saved leads
"""
import json
import math
import os
import re

STATE_DIR = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
PRIOR = 20          # a group needs about this many emails before its own reply rate counts fully
PAY_FIRST = {c.strip().upper() for c in os.getenv("PAY_FIRST_COUNTRIES", "US,CA,GB,AU,NZ,IE,NL,SE,NO,DK,FI,CH,BE,FR,SG,AE,JP").split(",") if c.strip()}
FREE = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "icloud.com", "me.com",
        "aol.com", "proton.me", "protonmail.com", "gmx.com", "mail.com", "yandex.com", "qq.com", "163.com"}
GENERIC_LOCAL = re.compile(r"^(info|contact|hello|hi|support|help|admin|office|team|sales|enquiries|inquiries|mail|general)$", re.I)


def groups(l):
    """The groups a lead belongs to, for the reply rates."""
    src = l.get("source") or "?"
    out = [("source", src), ("niche", l.get("niche") or "?")]
    if l.get("category"):
        out.append(("kind", l["category"]))
    if l.get("country"):
        out.append(("country", str(l["country"]).upper()))
    return out


def learn(leads):
    """{"overall": rate, "groups": {"source:web_studio": {"sent": n, "replied": r, "rate": smoothed}}, "emailed": n}"""
    sent = [l for l in leads if l.get("sent_at")]
    replied = [l for l in sent if l.get("replied_at") or l.get("status") == "replied"]
    overall = (len(replied) + 1) / (len(sent) + 20) if sent else 0.05
    g = {}
    for l in sent:
        hit = bool(l.get("replied_at") or l.get("status") == "replied")
        for k, v in groups(l):
            d = g.setdefault(f"{k}:{v}", {"sent": 0, "replied": 0})
            d["sent"] += 1
            d["replied"] += hit
    for d in g.values():
        d["rate"] = round((d["replied"] + PRIOR * overall) / (d["sent"] + PRIOR), 4)
    return {"overall": round(overall, 4), "groups": g, "emailed": len(sent)}


def score(l, learned=None):
    """0-100: how worth emailing this lead is, best first."""
    s = 50.0
    src, niche = l.get("source") or "", l.get("niche") or ""
    e = (l.get("email") or "").lower()
    local, dom = (e.split("@") + [""])[:2]
    # fit with what you sell now: job posts, game studios and developers, 3D and AI video buyers first
    if src == "forum":
        s += 30
    elif src in ("steam", "kickstarter", "roblox_game") or src.startswith("3d_") or niche in ("vtuber", "unreal", "characters", "aivideo", "product", "minis"):
        s += 10
    elif src == "youtube_daily":   # small creators posting very regularly: active, growing, likely to buy
        s += 5 + (5 if (l.get("uploads_7d") or 0) >= 5 else 0)
    elif src.startswith("youtube"):
        s -= 15
    # the business's own address beats a free mailbox, a named person beats info@
    if dom and dom not in FREE:
        s += 8
        s += 4 if not GENERIC_LOCAL.match(local) else 0
    # Muse seed quality tier: hand-verified beats signal-verified
    if src == "seed_muse":
        s += 5 if str(l.get("tier") or "").upper() == "A" else 2
    # markets that pay
    c = str(l.get("country") or "").upper()
    s += 8 if c in PAY_FIRST else (0 if not c else -4)
    # signs of activity found while scouting (recent uploads, a live store, an open campaign)
    try:
        s += min(10, float(l.get("need") or 0))
    except Exception:
        pass
    # freshness: a lead found this week is more likely still looking
    found = str(l.get("found") or "")
    if found:
        try:
            from datetime import date
            age = (date.today() - date.fromisoformat(found[:10])).days
            s += 5 if age <= 7 else (-10 if age > 60 else 0)
        except Exception:
            pass
    # what the replies teach: leads like this one reply more (or less) than average
    if learned and learned.get("groups"):
        base = learned.get("overall") or 0.05
        adj = []
        for k, v in groups(l):
            d = learned["groups"].get(f"{k}:{v}")
            if d and d["sent"] >= 5:
                adj.append(max(-15.0, min(15.0, 10 * math.log2(max(1e-3, d["rate"]) / base))))
        if adj:
            s += sum(adj) / len(adj)
    return int(max(0, min(100, round(s))))


def best_and_worst(learned, kind=None, n=3, min_sent=15):
    rows = [(k, d) for k, d in learned.get("groups", {}).items() if d["sent"] >= min_sent and (not kind or k.startswith(kind + ":"))]
    rows.sort(key=lambda x: -x[1]["rate"])
    return rows[:n], rows[-n:][::-1] if len(rows) > n else []


def weekly_summary(learned):
    """A short Telegram note: which sources and kinds of lead reply best and worst."""
    lines = [f"Weekly reply rates ({learned['emailed']} leads emailed, {round(100 * learned['overall'], 1)}% replied overall):"]
    for kind, label in (("source", "Sources"), ("niche", "Lines of work"), ("kind", "Kinds of business"), ("country", "Countries")):
        top, low = best_and_worst(learned, kind)
        if top:
            lines.append(f"{label}, best: " + ", ".join(f"{k.split(':', 1)[1]} {round(100 * d['replied'] / d['sent'], 1)}% ({d['replied']}/{d['sent']})" for k, d in top))
        if low:
            lines.append(f"{label}, weakest: " + ", ".join(f"{k.split(':', 1)[1]} {round(100 * d['replied'] / d['sent'], 1)}% ({d['replied']}/{d['sent']})" for k, d in low))
    lines.append("New leads that look like the best groups are now emailed first; the weakest are held back.")
    return "\n".join(lines)


if __name__ == "__main__":
    try:
        leads = json.load(open(os.path.join(STATE_DIR, "email_leads.json")))
    except Exception:
        leads = []
    print(weekly_summary(learn(leads)))
