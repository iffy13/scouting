#!/usr/bin/env python3
"""Builds the scouting dashboard data and encrypts it with DASHBOARD_PASSWORD (AES-GCM, key from PBKDF2-SHA256), so the
public site only ever holds an encrypted file. The page decrypts it in your browser after you type the password.

Writes site/dashboard/stats.enc.json. Without DASHBOARD_PASSWORD it writes nothing.
"""
import base64
import json
import os
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

STATE = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
OUT = os.path.join("site", "dashboard", "stats.enc.json")
ITER = 210_000


def load(name, default):
    try:
        return json.load(open(os.path.join(STATE, name)))
    except Exception:
        return default


def runs():
    repo, token = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GITHUB_TOKEN", "")
    out = {}
    for wf, label in (("roblox_outreach.yml", "Sending"), ("roblox_scout.yml", "Scout"), ("roblox_hot.yml", "Hot posts")):
        try:
            req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/runs?per_page=1",
                                         headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
            r = json.load(urllib.request.urlopen(req, timeout=20))["workflow_runs"][0]
            out[label] = {"at": r["created_at"], "status": r["status"], "result": r.get("conclusion") or ""}
        except Exception:
            out[label] = {"at": "", "status": "unknown", "result": ""}
    return out


def build():
    import lead_report
    leads = load("email_leads.json", [])
    now = datetime.now(timezone.utc)
    days = [(now - timedelta(days=i)).date().isoformat() for i in range(20, -1, -1)]
    daily = {d: {"found": 0, "sent": 0, "followups": 0, "replies": 0} for d in days}
    for l in leads:
        for field, key in (("found", "found"), ("sent_at", "sent"), ("followup_at", "followups"), ("replied_at", "replies")):
            d = (l.get(field) or "")[:10]
            if d in daily:
                daily[d][key] += 1
    emailed = lambda l: l.get("status") in ("sent", "followed_up", "replied", "bounced")
    by_src, by_niche, by_country, by_lang = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for l in leads:
        st = l.get("status", "new")
        w, tool = lead_report.where(l)
        for table, key in ((by_src, f"{w} ({tool})"), (by_niche, l.get("niche") or "roblox"),
                           (by_country, (l.get("country") or "not listed").upper() if l.get("country") else "not listed"),
                           (by_lang, l.get("lang") or "en")):
            table[key]["emailed"] += emailed(l)
            table[key]["replied"] += st == "replied"
            table[key]["waiting"] += st == "new"
            table[key]["bounced"] += st == "bounced"
    rows = lambda t: sorted(([k, v["emailed"], v["replied"], v["waiting"], v["bounced"]] for k, v in t.items()), key=lambda r: (-r[1], -r[3]))
    replies = sorted([l for l in leads if l.get("status") == "replied"], key=lambda l: l.get("replied_at", ""), reverse=True)[:20]
    today = now.date().isoformat()
    try:
        import roblox_outreach
        cap = roblox_outreach.todays_cap()
    except Exception:
        cap = None
    return {
        "generated_at": now.isoformat(),
        "totals": dict(Counter(l.get("status", "new") for l in leads)),
        "leads": len(leads),
        "today": {"sent": sum(1 for l in leads if (l.get("sent_at") or "")[:10] == today),
                  "followups": sum(1 for l in leads if (l.get("followup_at") or "")[:10] == today),
                  "replies": sum(1 for l in leads if (l.get("replied_at") or "")[:10] == today), "cap": cap},
        "daily": [{"day": d, **v} for d, v in daily.items()],
        "sources": rows(by_src), "niches": rows(by_niche), "countries": rows(by_country)[:15], "languages": rows(by_lang),
        "replies": [{"name": l.get("channel") or l.get("game") or "", "source": lead_report.where(l)[0], "niche": l.get("niche", ""),
                     "country": l.get("country", ""), "lang": l.get("lang", ""), "replied": (l.get("replied_at") or "")[:10],
                     "url": l.get("url", ""), "text": (l.get("reply_text") or "")[:220]} for l in replies],
        "serper": load("serper_balance.json", {}),
        "runs": runs(),
    }


def encrypt(obj, password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(password.encode())
    data = AESGCM(key).encrypt(iv, json.dumps(obj).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "iter": ITER, "salt": b(salt), "iv": b(iv), "data": b(data)}


def main():
    pw = os.getenv("DASHBOARD_PASSWORD", "")
    if not pw:
        print("DASHBOARD_PASSWORD is not set: dashboard data not written")
        return
    stats = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(encrypt(stats, pw), open(OUT, "w"))
    print(f"dashboard data written for {stats['leads']} leads (encrypted)")


if __name__ == "__main__":
    main()
