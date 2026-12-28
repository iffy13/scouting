#!/usr/bin/env python3
"""Builds the scouting dashboard data and encrypts it with DASHBOARD_PASSWORD (AES-GCM, key from PBKDF2-SHA256), so the
public site only ever holds an encrypted file. The page decrypts it in your browser after you type the password.

Writes site/dashboard/stats.enc.json. Without DASHBOARD_PASSWORD it writes nothing.
"""
import base64
import json
import os
import urllib.error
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


def gc_get(path):
    code, token = os.getenv("GOATCOUNTER_CODE", ""), os.getenv("GOATCOUNTER_TOKEN", "")
    req = urllib.request.Request(f"https://{code}.goatcounter.com/api/v0/{path}",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=25))


def views_get(days=30):
    """Portfolio views counted on the site itself (functions/api/views.js), read with the dashboard password."""
    site = os.getenv("PORTFOLIO_URL", "https://portfolio.iffystudio.site").rstrip("/")
    req = urllib.request.Request(f"{site}/api/views?days={days}", headers={"X-Dash-Pass": os.getenv("DASHBOARD_PASSWORD", ""),
                                                                          "User-Agent": "dashboard-build"})
    return json.load(urllib.request.urlopen(req, timeout=25))


# Portfolio viewers are grouped by the line of work they were pitched, not by raw niche string:
# a VTuber, a 3D-character buyer and a miniatures brand all want characters; the game niches all
# want game art/dev. Order here is the order the dashboard shows the groups in.
NICHE_GROUPS = [
    ("vtuber-characters", "VTuber & characters", {"vtuber", "characters", "character", "minis", "mini", "miniatures"}),
    ("indie-games", "Indie games", {"unreal", "roblox", "minecraft", "fivem", "uefn", "fortnite", "valorant", "discord"}),
    ("product", "Product renders", {"product", "products"}),
    ("aivideo", "AI video", {"aivideo", "ai-video", "ai_video"}),
    ("gaming", "Gaming", {"gaming"}),
    ("other", "Other", set()),
]
NICHE_GROUP_LABEL = {key: label for key, label, _ in NICHE_GROUPS}


def niche_group(niche):
    """Group key for a lead's niche (see NICHE_GROUPS); anything unlisted is "other", never dropped."""
    n = str(niche or "").strip().lower().replace(" ", "-")
    for key, _label, niches in NICHE_GROUPS:
        if n in niches:
            return key
    return "other"


def _viewer_summary(rows):
    """Per-group viewer summary over ALL viewer rows (before the display cap).

    viewers/emailed/replied count distinct leads (one lead viewing two pages is one viewer);
    views sums page views. reply_rate is replied / emailed viewers, and None -- not 0 -- when no
    viewer in the group was emailed, so the dashboard can show an honest dash.
    """
    out = []
    for key, label, _niches in NICHE_GROUPS:
        mine = [r for r in rows if r["group"] == key]
        if not mine:
            continue
        viewers = {r["lid"] or r["name"] for r in mine}
        emailed = {r["lid"] or r["name"] for r in mine if r["emailed"]}
        replied = {r["lid"] or r["name"] for r in mine if r["replied"]}
        out.append({"group": key, "label": label, "viewers": len(viewers),
                    "views": sum(r["views"] for r in mine), "emailed": len(emailed),
                    "replied": len(replied),
                    "reply_rate": round(100 * len(replied) / len(emailed), 1) if emailed else None,
                    "hot": len({r["lid"] or r["name"] for r in mine if r["hot"]})})
    return out


def portfolio(leads):
    """Page views counted on the portfolio site itself, and which leads opened your samples (the r= code in their link)."""
    if not os.getenv("DASHBOARD_PASSWORD"):
        return {"configured": False, "error": "", "views_30d": None, "daily": [], "pages": [], "opened_by": [],
                "niche_summary": [], "opened_by_day_available": False,
                "leads_opened": None, "countries": [], "referrers": []}
    import hashlib
    out = {"configured": True, "error": ""}
    try:
        v = views_get(30)
    except Exception as e:
        # A failed read is NOT zero views: say so, with the real HTTP status/message, so the
        # dashboard shows an error state and alerts() fires instead of a believable-looking 0.
        status, detail = None, type(e).__name__
        if isinstance(e, urllib.error.HTTPError):
            status = e.code
            detail = f"HTTP {e.code}"
            try:
                msg = (json.loads(e.read().decode("utf-8", "ignore")) or {}).get("message")
            except Exception:
                msg = None
            if msg:
                detail += f": {str(msg)[:160]}"
        return {"configured": False, "error": f"views: {detail}", "error_status": status, "views_30d": None,
                "daily": [], "pages": [], "opened_by": [], "niche_summary": [], "opened_by_day_available": False,
                "leads_opened": None, "countries": [], "referrers": []}
    out["views_30d"] = v.get("total", 0)
    out["daily"] = (v.get("daily") or [])[-21:]
    pages, opened = Counter(), Counter()
    for page, n in v.get("pages") or []:
        pages[page] += n
    for key, n in v.get("opened") or []:
        ref, _, page = key.partition("|")
        opened[(ref, page)] += n
    by_ref = {hashlib.sha1((l.get("email") or "").strip().lower().encode()).hexdigest()[:7]: l for l in leads if l.get("email")}
    # Per-day split (newer /api/views). An older API omits opened_by_day entirely: then today/7d/
    # last-viewed are None ("unknown"), never a believable-looking 0 or a guessed date.
    by_day = v.get("opened_by_day")
    by_day = by_day if isinstance(by_day, dict) else None
    per_key = {}   # (ref, page) -> {day: count}
    if by_day is not None:
        for day, entries in by_day.items():
            for key, n in entries or []:
                ref, _, page = str(key).partition("|")
                per_key.setdefault((ref, page), {})[str(day)] = per_key.get((ref, page), {}).get(str(day), 0) + (n or 0)
    # "Today" is the last day of the API's own window (its Lagos-shifted day), so the numbers line
    # up with the counter even if this build runs either side of midnight.
    try:
        today = max(datetime.fromisoformat(d).date() for d in by_day) if by_day else None
    except Exception:
        today = None
    import lead_report
    rows = []
    for (ref, page), n in opened.most_common():
        l = by_ref.get(ref)
        if not l:
            continue
        import hq_state
        days_seen = per_key.get((ref, page), {}) if by_day is not None else None
        if days_seen is None or today is None:
            views_today = views_7d = last_viewed = None
        else:
            views_today = days_seen.get(today.isoformat(), 0)
            views_7d = sum(c for d, c in days_seen.items()
                           if c and today - timedelta(days=6) <= datetime.fromisoformat(d).date() <= today)
            seen = [d for d, c in days_seen.items() if c]
            last_viewed = max(seen) if seen else None
        status = l.get("status", "")
        emailed = bool(l.get("sent_at")) or status in ("sent", "followed_up", "replied", "bounced")
        replied = bool(l.get("replied_at")) or status == "replied"
        group = niche_group(l.get("niche", ""))
        rows.append({"lid": hq_state.lid(l.get("email", "")), "name": l.get("channel") or l.get("game") or l.get("name") or "",
                     "niche": l.get("niche", ""), "group": group, "group_label": NICHE_GROUP_LABEL[group],
                     "country": l.get("country", ""), "tier": l.get("tier", ""),
                     "batch": l.get("batch", ""), "source": lead_report.where(l)[0], "page": page, "views": n,
                     "views_today": views_today, "views_7d": views_7d, "last_viewed": last_viewed,
                     "emailed": emailed, "replied": replied,
                     "hot": not replied and (n >= 3 or (views_7d or 0) >= 2),
                     "angle": (l.get("angle") or "")[:160],
                     "status": status, "url": l.get("url", "")})
    out["pages"] = pages.most_common(12)
    out["niche_summary"] = _viewer_summary(rows)
    out["opened_by_day_available"] = by_day is not None
    out["opened_by"] = rows[:100]
    out["leads_opened"] = len({r["lid"] or r["name"] for r in rows})
    out["countries"] = [[c or "?", n] for c, n in (v.get("countries") or [])[:10]]
    out["referrers"] = [[r, n] for r, n in (v.get("refs") or [])[:10]]
    return out


def alerts(stats, health, now):
    """Plain-language list of what needs your attention, most important first."""
    a = []
    if health:
        if health.get("smtp_host") == "smtp.gmail.com" and not health.get("login_is_mailbox", True):
            a.append(["medium", "Your emails go out through a free Gmail", "So DKIM for iffystudio.site can't be added, and Google can suspend a free Gmail that sends a lot of cold email. A real mailbox on your domain (Zoho Mail or Google Workspace) fixes both. See Mail health."])
        elif not health.get("dkim"):
            a.append(["high", "DKIM is missing on your domain", "Gmail trusts your mail less without it. Turn it on with your mail provider and add the TXT record it gives you in Cloudflare."])
        if health.get("paused_by_bounces"):
            a.append(["high", "Sending is paused: too many bounces", "Tell Claude; the lead checks need tightening before sending resumes."])
        if health.get("gmail_login_errors"):
            a.append(["low", "An old Gmail connection doesn't log in", "It isn't used for sending (both mailboxes send through their own login). Run add_account.py on your computer to reconnect it, or ask Claude to remove it."])
        rs = health.get("recent_sent") or 0
        if rs >= 20 and (health.get("recent_bounced") or 0) / rs > 0.05:
            a.append(["medium", f"Bounces are {100 * health['recent_bounced'] // rs}% of recent emails", "Above 5% hurts your domain. MillionVerifier or ZeroBounce would catch bad addresses first."])
    mv = (health or {}).get("mv_credits")
    if mv is not None and mv < 200 and os.getenv("STRICT_FREE_MAIL", "0") == "1":
        a.append(["high" if mv < 20 else "medium", f"MillionVerifier: {mv} credits left",
                  "Without credits, Gmail, Yahoo and Hotmail leads are held back so they can't bounce. Top up at millionverifier.com."])
    bal = (stats.get("serper") or {}).get("balance")
    if bal is not None and bal < 300:
        a.append(["medium", f"Serper credits are low ({bal})", "Hiring posts, job boards and brand searches stop when they run out."])
    r = (stats.get("runs") or {}).get("Sending") or {}
    if r.get("at"):
        hours = (now - datetime.fromisoformat(r["at"].replace("Z", "+00:00"))).total_seconds() / 3600
        if hours > 3 and 6 <= now.hour < 22 and r.get("status") == "completed":
            a.append(["high", f"No sending run for {int(hours)} hours", "Press Send now in Controls, or tell Claude."])
    if stats["today"]["replies"]:
        a.append(["good", f"{stats['today']['replies']} new replies today", "Answer them within the hour, they are your best chance of a sale."])
    sp = stats.get("spamtest") or {}
    last = (sp.get("history") or [])[-1:] 
    if sp.get("error"):
        a.append(["high", "The spam test inbox won't log in", sp["error"]])
    elif last and last[0]["result"] in ("spam", "missing"):
        a.append(["high", "Today's test email " + ("landed in spam" if last[0]["result"] == "spam" else "never arrived"),
                  "Lower the daily cap in Controls until tests land in the inbox again, and tell Claude so the email text and links get checked."])
    elif not sp.get("configured"):
        a.append(["low", "Set up the daily spam test", "Make a fresh Gmail with an app password and add it as the SPAM_TEST_INBOX_JSON secret. See Health."])
    port = stats.get("portfolio") or {}
    if port.get("error"):
        a.append(["medium", "Portfolio views can't be read",
                  f"The view counter couldn't be read ({port['error']}), so the Portfolio tab shows an error instead of a number. "
                  "503 usually means the counter store (KV) isn't attached to the site; 401 means the dashboard password doesn't match."])
    elif port.get("configured") is False:
        a.append(["low", "Portfolio views can't be read", "The dashboard build couldn't read the view counter on the portfolio site."])
    mk = stats.get("marketers") or {}
    if mk.get("last_outcome") in ("mailbox_not_connected", "bounce_hold", "gmail_held_back", "all_skipped"):
        a.append(["medium", "Marketer emails aren't sending", f"Last run: {mk.get('stop_reason') or mk['last_outcome']}. Check the Market tab."])
    return a


COUNTRY_NAMES = {"US": "United States", "GB": "United Kingdom", "CA": "Canada", "AU": "Australia", "NZ": "New Zealand", "IE": "Ireland",
    "FR": "France", "ES": "Spain", "PT": "Portugal", "BR": "Brazil", "MX": "Mexico", "AR": "Argentina", "CL": "Chile", "CO": "Colombia",
    "IT": "Italy", "NL": "Netherlands", "BE": "Belgium", "CH": "Switzerland", "SE": "Sweden", "NO": "Norway", "DK": "Denmark", "FI": "Finland",
    "PL": "Poland", "CZ": "Czechia", "JP": "Japan", "SG": "Singapore", "AE": "United Arab Emirates", "SA": "Saudi Arabia", "IL": "Israel",
    "ZA": "South Africa", "NG": "Nigeria", "PH": "Philippines", "ID": "Indonesia", "MY": "Malaysia", "TR": "Turkey", "UA": "Ukraine",
    "RO": "Romania", "HU": "Hungary", "GR": "Greece", "IN": "India", "PK": "Pakistan", "VN": "Vietnam", "TH": "Thailand", "HK": "Hong Kong", "TW": "Taiwan"}
TLD_COUNTRY = {"uk": "GB", "au": "AU", "ca": "CA", "nz": "NZ", "ie": "IE", "fr": "FR", "es": "ES", "pt": "PT", "br": "BR", "mx": "MX",
    "ar": "AR", "cl": "CL", "co": "CO", "it": "IT", "nl": "NL", "be": "BE", "ch": "CH", "se": "SE", "no": "NO", "dk": "DK", "fi": "FI",
    "pl": "PL", "cz": "CZ", "jp": "JP", "sg": "SG", "ae": "AE", "za": "ZA", "ng": "NG", "ph": "PH", "id": "ID", "my": "MY", "tr": "TR",
    "ua": "UA", "ro": "RO", "hu": "HU", "gr": "GR", "in": "IN", "pk": "PK", "vn": "VN", "th": "TH", "hk": "HK", "tw": "TW"}
LANG_NAMES = {"en": "English", "pt": "Portuguese", "es": "Spanish", "fr": "French", "ja": "Japanese", "it": "Italian", "de": "German", "ko": "Korean"}


def place(l):
    """Country for a lead: the one we found, else a guess from their email's ending (.co.uk, .fr ...)."""
    c = (l.get("country") or "").upper()
    if c:
        return c, COUNTRY_NAMES.get(c, c), False
    tld = (l.get("email") or "").rsplit(".", 1)[-1].lower()
    g = TLD_COUNTRY.get(tld)
    return (g, COUNTRY_NAMES.get(g, g), True) if g else ("", "", False)


def tests_log():
    """Test emails sent from the dashboard (newest first), to mark where each one landed."""
    try:
        t = json.load(open(os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "tests.json")))
    except Exception:
        return []
    return list(reversed(t[-40:]))


def inbox(leads):
    """Every reply, newest first, with who they are, where they're from, what we sent and what they said."""
    import hq_state
    import lead_report
    out = []
    import lead_score as _ls; _learned = _ls.learn(leads)
    try:   # answers sent from the dashboard (Send reply): those replies count as answered on every device
        answered = {}
        for r in json.load(open(os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "replies.json"))).values():
            if r.get("lid") and r.get("at"):
                answered[r["lid"]] = max(answered.get(r["lid"], ""), r["at"])
    except Exception:
        answered = {}
    for l in sorted((l for l in leads if l.get("status") == "replied" or l.get("replied_at")),
                    key=lambda l: l.get("replied_at") or "", reverse=True)[:200]:
        code, cname, guessed = place(l)
        out.append({
            "lid": hq_state.lid(l.get("email", "")),
            "name": l.get("channel") or l.get("game") or l.get("name") or "",
            "email": l.get("email", ""), "url": l.get("url", ""),
            "country": code, "country_name": cname, "country_guessed": guessed,
            "lang": LANG_NAMES.get(l.get("lang") or "en", l.get("lang") or ""),
            "source": lead_report.where(l)[0], "niche": l.get("niche", ""),
            "subscribers": l.get("subscribers"), "discord": l.get("discord", ""), "whatsapp": l.get("whatsapp", ""),
            "found": (l.get("found") or "")[:10], "sent": (l.get("sent_at") or "")[:16], "followup": (l.get("followup_at") or "")[:16],
            "replied": (l.get("replied_at") or "")[:16], "from_box": l.get("sender", ""),
            "msgid": l.get("message_id") if str(l.get("message_id") or "").startswith("<") else "",
            "subject": l.get("sent_subject", ""), "our_email": (l.get("sent_body") or "")[:3000],
            "their_reply": (l.get("reply_text") or "")[:1500],
            "answered": (answered.get(hq_state.lid(l.get("email", "")), "") or l.get("answered_at") or "")[:16],
            "angle": (l.get("angle") or "")[:300], "evidence": (l.get("evidence") or "")[:500],
            "tier": l.get("tier", ""), "batch": l.get("batch", ""),
            "post_title": (l.get("post_title") or l.get("title") or "")[:200],
            "snippet": (l.get("snippet") or "")[:500], "latest_title": (l.get("latest_title") or "")[:160],
            "score": _ls.score(l, _learned),
        })
    return out


TODO = [  # your own to-do list, shown on the Overview tab; delete a line once done
    ["Fill in your quick replies", "Controls, Quick replies: your prices, WhatsApp number and payment details, so answering a buyer takes two taps."],
    ["Turn on the daily spam test", "A fresh Gmail with an app password, added as the SPAM_TEST_INBOX_JSON secret. Steps on the Health tab."],
    ["Move your mail to Zoho for DKIM", "Both mailboxes are free Gmails, so iffystudio.site has no DKIM. Zoho Mail Lite (about $1 a mailbox a month) fixes it. Ask Claude to walk you through it."],
    ["Send Claude your Roblox game links", "A Play button next to each game on the Game dev page convinces buyers more than any clip."],
]


LEAD_FIELDS = ["lid", "name", "email", "source", "niche", "country", "status", "found", "sent", "followup", "replied",
               "subject", "url", "reason", "box", "score", "tier", "batch", "angle", "post_title", "snippet"]


def lead_index(leads, limit=6000):
    """Every lead (newest first) in a compact form for the dashboard's search and history view."""
    import hq_state
    import lead_report
    import lead_score
    learned = lead_score.learn(leads)
    rows = []
    for l in sorted(leads, key=lambda l: l.get("found") or "", reverse=True)[:limit]:
        rows.append([hq_state.lid(l.get("email", "")), l.get("channel") or l.get("game") or l.get("name") or "", l.get("email", ""),
                     lead_report.where(l)[0], l.get("niche", ""), place(l)[0], l.get("status", "new"), (l.get("found") or "")[:16],
                     (l.get("sent_at") or "")[:16], (l.get("followup_at") or "")[:16], (l.get("replied_at") or "")[:16],
                     l.get("sent_subject", ""), l.get("url", ""), l.get("skip_reason") or l.get("invalid_reason") or "",
                     l.get("sender", ""), lead_score.score(l, learned) if l.get("status", "new") == "new" else "",
                     l.get("tier", ""), l.get("batch", ""), (l.get("angle") or "")[:160],
                     (l.get("post_title") or l.get("title") or "")[:200], (l.get("snippet") or "")[:300]])
    return {"fields": LEAD_FIELDS, "rows": rows}


def learning(leads):
    """Reply rates per source, line of work, kind of business and country (lead_score.learn), biggest groups first."""
    import lead_score
    import lead_report
    lr = lead_score.learn(leads)
    out = {"overall": lr["overall"], "emailed": lr["emailed"], "groups": []}
    for k, d in lr["groups"].items():
        if d["sent"] >= 10:
            kind, val = k.split(":", 1)
            if kind == "source":   # the friendly name the rest of the dashboard uses ("Roblox studio site", not web_studio)
                val = (getattr(lead_report, "SOURCE", {}).get(val) or (val,))[0]
            out["groups"].append([kind, val, d["sent"], d["replied"]])
    out["groups"].sort(key=lambda r: -r[2])
    return out


# Friendlier names for the performance table; anything not listed keeps lead_report's label.
PERF_LABELS = {
    "muse": "✦ Muse quality batch", "youtube_vtuber": "YouTube VTuber",
    "youtube_daily": "Daily creators (YouTube)", "forum": "Hiring posts",
    "steam": "Steam coming-soon games", "kickstarter": "Kickstarter campaigns",
    "3d_vtuber": "VTuber (web)", "3d_characters": "3D characters (web)",
    "3d_product": "3D product brands (web)", "3d_minis": "Miniature / STL brands (web)",
    "3d_aivideo": "AI video buyers (web)", "unknown": "Unknown source",
}


def _batch_week(batch, found=""):
    """Monday (ISO date) of the week a seed batch belongs to, from its batch id or the found date."""
    for stamp in (batch, found):
        try:
            d = datetime.fromisoformat(str(stamp or "")[:10]).date()
            return (d - timedelta(days=d.weekday())).isoformat()
        except Exception:
            continue
    return ""


def source_performance(leads, opened_by=None, seed=None):
    """Per-source performance: waiting / emailed / replies / reply % / bounces / samples opened.

    Muse seed leads get a total row (always present, even before the first import) plus a
    breakdown by tier (A/B) and batch week. Paid/deal outcomes live in HQ state, which the
    dashboard reads live, so the page joins those in by row key -- they are not baked in here.
    opened_by=None means the view counter could not be read: opened stays None ("no data"),
    never a fake zero. Rows sort by reply % (best first); no emails yet sorts last.
    """
    try:
        import lead_report
        friendly = lambda l: lead_report.where(l)[0]
    except Exception:
        friendly = lambda l: l.get("source") or "unknown"

    def blank(key, label, group="source", match=()):
        return {"key": key, "label": label, "group": group, "match": list(match), "waiting": 0,
                "emailed": 0, "replies": 0, "bounced": 0, "total": 0,
                "_opened": set(), "opened_views": 0}

    rows = {}

    def ensure(key, label, group="source", match=()):
        if key not in rows:
            rows[key] = blank(key, label, group, match)
        return rows[key]

    # Muse rows exist from day one so the card can show zeros + last batch before any import.
    ensure("muse", PERF_LABELS["muse"], match=["Muse quality batch"])
    ensure("muse:A", "✦ Muse · Tier A (hand-verified)", "seed", ["Muse quality batch"])
    ensure("muse:B", "✦ Muse · Tier B (signal-verified)", "seed", ["Muse quality batch"])

    def keys_for(l):
        src = str(l.get("source") or "").strip()
        if src == "seed_muse":
            tier = str(l.get("tier") or "B").upper()
            tier = tier if tier in ("A", "B") else "B"
            week = _batch_week(l.get("batch"), l.get("found"))
            keys = ["muse", f"muse:{tier}"]
            if week:
                ensure(f"muse:week:{week}", f"✦ Muse · week of {week}", "seed", ["Muse quality batch"])
                keys.append(f"muse:week:{week}")
            return keys
        if src.startswith("youtube") and str(l.get("niche") or "").lower() == "vtuber":
            ensure("youtube_vtuber", PERF_LABELS["youtube_vtuber"], match=[friendly(l)])
            return ["youtube_vtuber"]
        key = src or "unknown"
        ensure(key, PERF_LABELS.get(key) or friendly(l), match=[friendly(l)])
        return [key]

    lead_keys = {}
    try:
        import hq_state
        lid_of = lambda l: hq_state.lid(l.get("email", ""))
    except Exception:
        lid_of = lambda l: ""
    for l in leads or []:
        if not isinstance(l, dict):
            continue
        st = str(l.get("status") or "new")
        emailed = bool(l.get("sent_at")) or st in ("sent", "followed_up", "replied", "bounced")
        replied = bool(l.get("replied_at")) or st == "replied"
        bounced = bool(l.get("bounced_at")) or st == "bounced"
        ks = keys_for(l)
        if lid_of(l):
            lead_keys[lid_of(l)] = ks
        for k in ks:
            r = rows[k]
            r["total"] += 1
            r["waiting"] += st == "new"
            r["emailed"] += emailed
            r["replies"] += replied
            r["bounced"] += bounced

    if opened_by is not None:
        by_label = {r["label"]: r for r in rows.values() if r["group"] == "source"}
        for o in opened_by or []:
            if not isinstance(o, dict):
                continue
            views = int(o.get("views") or 0)
            ks = lead_keys.get(o.get("lid") or "")
            if ks:
                for k in ks:
                    rows[k]["_opened"].add(o.get("lid"))
                    rows[k]["opened_views"] += views
            else:   # older stats without lid: attribute views by source label, count distinct names
                r = by_label.get(o.get("source") or "")
                if r is not None:
                    if o.get("name"):
                        r["_opened"].add(o["name"])
                    r["opened_views"] += views

    def finish(r):
        em = r["emailed"]
        return {"key": r["key"], "label": r["label"], "group": r["group"], "match": r["match"],
                "waiting": r["waiting"], "emailed": em, "replies": r["replies"],
                "reply_rate": round(100 * r["replies"] / em, 1) if em else None,
                "bounced": r["bounced"],
                "bounce_rate": round(100 * r["bounced"] / em, 1) if em else None,
                "opened": len(r["_opened"]) if opened_by is not None else None,
                "opened_views": r["opened_views"] if opened_by is not None else None,
                "total": r["total"]}

    main = [finish(r) for r in rows.values() if r["group"] == "source"]
    main.sort(key=lambda r: (r["reply_rate"] is None, -(r["reply_rate"] or 0),
                             -r["emailed"], -r["waiting"], r["label"]))
    seed_rows = [finish(rows[k]) for k in ("muse:A", "muse:B")]
    seed_rows += [finish(r) for k, r in sorted(rows.items(), reverse=True)
                  if k.startswith("muse:week:")]
    sd = seed if isinstance(seed, dict) else {}
    return {"rows": main, "seed_rows": seed_rows,
            "seed_last": {"batch_id": sd.get("batch_id", ""), "at": sd.get("at", ""),
                          "accepted": sd.get("accepted"), "rejected": sd.get("rejected"),
                          "error": sd.get("error", "")},
            "opened_available": opened_by is not None}


def activity(leads):
    """Everything that happened today (Lagos day), newest first: first emails and follow-ups (which mailbox, who),
    replies, bounces, and how many leads were scouted from each source."""
    import lead_report
    now = datetime.now(timezone.utc) + timedelta(hours=1)
    today = now.date().isoformat()
    ev, scouted = [], {}
    for l in leads:
        who = l.get("channel") or l.get("game") or l.get("name") or (l.get("email") or "").split("@")[0]
        src = lead_report.where(l)[0]
        for field, kind in (("sent_at", "sent"), ("followup_at", "followup"), ("replied_at", "reply")):
            t = l.get(field)
            if t and _day(t) == today:
                if kind == "sent" and l.get("status") == "bounced":
                    kind = "bounced"
                ev.append([str(t)[:19], kind, (l.get("sender") or "").split("@")[0], who[:60], src, l.get("niche", "")])
        if str(l.get("found") or "")[:10] == today:
            scouted[src] = scouted.get(src, 0) + 1
    ev.sort(key=lambda e: e[0], reverse=True)
    return {"day": today, "events": ev[:400], "scouted": sorted(scouted.items(), key=lambda x: -x[1]),
            "counts": {k: sum(1 for e in ev if e[1] == k) for k in ("sent", "followup", "reply", "bounced")}}


def box_days(leads, days=14):
    """Per mailbox, per day (Lagos), for the last two weeks: first emails sent, bounces among them, replies received."""
    now = datetime.now(timezone.utc) + timedelta(hours=1)
    keys = [(now - timedelta(days=i)).date().isoformat() for i in range(days - 1, -1, -1)]
    out = {}
    for l in leads:
        b = l.get("sender")
        if not b:
            continue
        d = out.setdefault(b, {k: [0, 0, 0] for k in keys})
        if l.get("sent_at"):
            k = _day(l["sent_at"])
            if k in d:
                d[k][0] += 1
                d[k][1] += l.get("status") == "bounced"
        if l.get("replied_at"):
            k = _day(l["replied_at"])
            if k in d:
                d[k][2] += 1
    return {"days": keys, "boxes": {b: [d[k] for k in keys] for b, d in out.items()}}


def funnel_by(leads):
    """Emailed and replied, per line of work and per mailbox (the dashboard adds deal stages and money from HQ)."""
    import roblox_outreach as o
    import hq_state
    line, box, lids = {}, {}, {}
    for l in leads:
        if not l.get("sent_at"):
            continue
        ln, bx = o.lead_line(l), l.get("sender") or "?"
        r = bool(l.get("replied_at") or l.get("status") == "replied")
        for d, k in ((line, ln), (box, bx)):
            d.setdefault(k, [0, 0])
            d[k][0] += 1
            d[k][1] += r
        if r:   # deals only exist for people who replied
            lids[hq_state.lid(l.get("email", ""))] = [ln, bx]
    return {"line": line, "box": box, "lids": lids}


def upcoming(leads):
    """The sending run's own list of who gets emailed next and which follow-ups are due."""
    import hq_state
    up = load("upcoming.json", {})
    by = {(l.get("email") or "").lower(): l for l in leads}
    box_for = {str(e).lower(): b for e, b in (up.get("boxes") or {}).items()}
    def row(e, due=""):
        l = by.get((e or "").lower())
        if not l:
            return None
        return {"lid": hq_state.lid(e), "name": l.get("channel") or l.get("game") or l.get("name") or "", "email": e, "box": box_for.get(e.lower(), ""),
                "niche": l.get("niche", ""), "country": place(l)[0], "url": l.get("url", ""), "due": due,
                "status": l.get("status", "new"), "subject": l.get("sent_subject", "")}
    return {"at": up.get("at", ""), "send_hours": up.get("send_hours"),
            "first": [r for r in (row(e) for e in up.get("first", [])) if r],
            "followups": [r for r in (row(e, d) for e, d in up.get("followups", [])) if r]}


def _day(stamp):
    """Lagos date of a UTC time stamp: the sending day (and its counts) runs on Lagos time."""
    try:
        t = datetime.fromisoformat(str(stamp))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return (t + timedelta(hours=1)).date().isoformat()
    except Exception:
        return str(stamp or "")[:10]


def with_box_counts(health, leads, today):
    """Per-mailbox numbers straight from the leads, so they are current even between sending runs.

    Every mailbox is tracked, including admin@: it sends for all tracks (studio, digital-marketer
    buyer emails, general), so its card counts all of them via the shared ledger. The card total
    is the dashboard total -- marketers sends are inside it, never added again elsewhere."""
    # mailboxes connected since the last sending run (seen by Send now or the login check) show straight away
    try:
        roster = json.load(open(os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "mailboxes.json")))
    except Exception:
        roster = {}
    mk_local = os.getenv("MARKETERS_BOX", "admin").strip().lower()
    try:
        import mailbox_ledger
        ledger_counts = mailbox_ledger.counts_today(today)
        mk_cap = mailbox_ledger.marketers_cap_today(today)
        mk_totals = mailbox_ledger.marketers_totals()
    except Exception:
        mailbox_ledger, ledger_counts, mk_cap, mk_totals = None, {}, None, {}
    have = {m.get("address") for m in health.get("mailboxes") or []}
    for addr, r in (roster.get("boxes") or {}).items():
        if addr not in have and r.get("ok", True):
            is_mk = bool(mk_local) and addr.split("@")[0].lower() == mk_local
            cap = r.get("cap") or (mk_cap or 10)
            health.setdefault("mailboxes", []).append(
                {"address": addr, "main": False, "cap": cap, "base_cap": cap,
                 # admin@ defaults to every line + overflow (roblox_outreach.box_settings); say so
                 # here too so the Controls editor does not show/save it with no lines ticked.
                 "settings": {"lines": ["gamedev", "3d_chars", "art", "3d_other", "aivideo", "youtube", "other"],
                              "overflow": True} if is_mk else {},
                 "login": r.get("login", addr), "host": r.get("host", ""),
                 "since": r.get("since", ""), "new": True})
    # Caps in health.json are only as fresh as the last sending run: a paused mailbox kept its
    # pre-pause cap (samuel@ showed 0/78) and override boxes kept warm-up caps. Re-derive live.
    ov = {}
    for part in os.getenv("MAILBOX_CAP_OVERRIDES", "hello=100,info=100,admin=100").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            if v.strip().isdigit():
                ov[k.strip().lower()] = int(v)
    try:
        import mailbox_pause
    except Exception:
        mailbox_pause = None
    for m in health.get("mailboxes") or []:
        b = m.get("address")
        local = str(b or "").split("@")[0].lower()
        if mailbox_pause and mailbox_pause.is_disabled(b):
            m.update(paused=True, main=False, cap=0, base_cap=0)
        elif local in ov:
            m.update(paused=False, cap=ov[local], base_cap=ov[local])
        is_mk = bool(mk_local) and str(b or "").split("@")[0].lower() == mk_local
        if is_mk:
            health["marketers_box"] = b   # which mailbox the buyer-email line uses (also a normal card)
        m["role"] = "paused" if m.get("paused") else "main" if m.get("main") else "all tracks" if is_mk else "studio"
        mine = [l for l in leads if l.get("sender") == b]
        studio_today = sum(1 for l in mine if l.get("sent_at") and _day(l["sent_at"]) == today) + \
            sum(1 for l in mine if l.get("followup_at") and _day(l["followup_at"]) == today)
        # Other tracks from the same mailbox (buyer emails, general, author). Studio/manual are
        # excluded: `leads` already has Send-now sends merged in, so counting them again would double.
        other_today = mailbox_ledger.external_count([b, m.get("login", "")],
                                                    exclude_sources={"roblox", "manual"},
                                                    counts=ledger_counts) if mailbox_ledger else 0
        m["sent_studio_today"] = studio_today
        m["sent_other_today"] = other_today
        m["sent_today"] = studio_today + other_today
        m["sent_total"] = sum(1 for l in mine if l.get("sent_at")) + (mk_totals.get("sent_total", 0) if is_mk else 0)
        m["replies"] = sum(1 for l in mine if l.get("status") == "replied") + (mk_totals.get("replies", 0) if is_mk else 0)
        m["bounced"] = sum(1 for l in mine if l.get("status") == "bounced") + (mk_totals.get("bounced", 0) if is_mk else 0)
        if is_mk and mk_cap and not (m.get("settings") or {}).get("cap"):
            # An old health file may still carry the pre-unreserve warm-up cap (10/day); the shared
            # budget for admin@ is at least the marketers cap. A cap set in Controls still wins.
            m["cap"] = max(m.get("cap") or 0, mk_cap)
            m["base_cap"] = max(m.get("base_cap") or 0, mk_cap)
    if health.get("mailboxes"):
        health["sent_today"] = sum(m.get("sent_today") or 0 for m in health["mailboxes"])
        health["base_cap"] = sum(m.get("base_cap") or 0 for m in health["mailboxes"])
        health["cap_today"] = health["base_cap"]
    return health


def wording_samples(leads):
    """For Controls, Email wording: a real example per line of work of what goes out now (built-in wording, before your
    own), plus its follow-up, so you can see what you're replacing."""
    try:
        import roblox_outreach as o
    except Exception:
        return {}
    o.DRY = True
    out, keep = {}, dict(o._WORDING)
    o._WORDING["off"] = True   # show the built-in emails
    try:
        for line in o.LINES:
            first = next((l for l in leads if l.get("status", "new") == "new" and not o.lang_of(l) and o.lead_line(l) == line), None)
            sent = next((l for l in reversed(leads) if l.get("status") == "sent" and l.get("sent_subject") and not o.lang_of(l) and o.lead_line(l) == line), None)
            row = {}
            try:
                if first:
                    row["subject"], row["body"] = o.compose(first)
                    row["who"] = o.clean_name(first)
                if sent:
                    row["fu_subject"], row["followup"] = o.compose_followup(sent)
            except Exception as e:
                row["error"] = type(e).__name__
            if row:
                out[line] = row
    finally:
        o._WORDING.clear(); o._WORDING.update(keep)
    return out


def marketers():
    """The digital-marketer line (marketers.py): today's count against its limit, and every seller with the audit, the
    first email, the ready replies and the conversation."""
    try:
        import marketers as mk
    except Exception:
        return {}
    mk.settings()
    leads, meta = mk.load("leads.json", []), mk.load("meta.json", {})
    mk.merge_replies(leads)
    cap, start = mk.cap_today(meta)
    keep = ("id", "email", "name", "first", "handle", "platform", "profile", "store", "course", "audit", "status", "found",
            "sent_at", "followup_at", "replied_at", "bounced_at", "skip", "subject", "body", "messages", "thread", "used", "by")
    rows = [{k: l.get(k) for k in keep if l.get(k) not in (None, "", [])} for l in leads]
    rows.sort(key=lambda r: (r.get("replied_at") or "", r.get("sent_at") or "", r.get("found") or ""), reverse=True)
    t = mk.today()
    sample = next((l for l in leads if l.get("status") == "new" and l.get("by") != "yours"), None)
    return {"sample": {"subject": sample.get("subject"), "body": sample.get("body")} if sample else None,
            "cap": cap, "start": start, "step": mk.STEP, "first": mk.START, "max": mk.MAX, "paused": mk.PAUSED,
            "sent_today": mk.sent_today(leads), "hours": mk.HOURS,
            "last_sent_at": mk.last_sent_at(leads),
            "last_reply_at": mk.last_reply_at(leads) or meta.get("last_reply_at", ""),
            "last_reply_check": meta.get("last_reply_check", ""),
            "last_run_at": meta.get("last_run_at", ""), "last_outcome": meta.get("last_outcome", ""),
            "stop_reason": meta.get("stop_reason", ""), "pool_ready": mk.pool_ready(leads),
            "health": mk.health(leads, dict(meta)), "box": mk.BOX,
            "totals": {k: sum(1 for l in leads if l.get("status") == k) for k in ("new", "sent", "replied", "bounced", "skipped")},
            "found_today": sum(1 for l in leads if mk.day_of(l.get("found")) == t), "leads": rows[:400]}


def push_health():
    """Phone-notification health for the Controls card: how many devices are saved, when a push last
    actually reached one, why the last attempt sent nothing, and which saved subscriptions the push
    service says are dead (404/410) so the dashboard can prune them. The attempt record is written by
    notify.py into the reply_watch cache lane; HQ_STATE is only read here, never written by jobs."""
    path = os.getenv("NOTIFY_HEALTH_FILE") or os.path.join(
        os.getenv("NOTIFY_STATE_DIR") or os.getenv("REPLY_WATCH_DIR") or "reply_watch", "push_health.json")
    try:
        health = json.load(open(path))
        if not isinstance(health, dict):
            health = {}
    except Exception:
        health = {}
    subs, readable = None, bool(os.getenv("HQ_STATE", "").strip() and os.getenv("DASHBOARD_PASSWORD", ""))
    if readable:
        try:
            import hq_state
            saved = (hq_state.load().get("push") or {}).get("subs") or []
            subs = len(saved)
            live = {x.get("endpoint") for x in saved if isinstance(x, dict)}
            dead = [e for e in health.get("dead_endpoints") or [] if e in live]
        except Exception:
            subs, dead = None, list(health.get("dead_endpoints") or [])
    else:
        dead = list(health.get("dead_endpoints") or [])
    return {"subs": subs, "hq_readable": readable,
            "dead_count": len(dead), "dead_endpoints": dead,
            "expired": bool(dead),
            "message": "A phone subscription has expired. Turn notifications on again on that phone." if dead else "",
            "last_attempt_at": health.get("last_attempt_at", ""), "last_success_at": health.get("last_success_at", ""),
            "last_sent": health.get("last_sent"), "last_kind": health.get("last_kind", ""),
            "last_reason": health.get("last_reason", "")}


def optouts(leads):
    """Recorded opt-outs (any track) for the dashboard to fold into HQ blocked on load,
    so suppression becomes permanent and shared. Emails/domains only inside encrypted stats."""
    emails, domains = set(), set()
    try:
        import suppression
        e, d = suppression._read_file()
        emails |= e; domains |= d
    except Exception:
        pass
    for l in leads:
        if (l.get("status") in ("opted_out", "bounced") or l.get("invalid")) and l.get("email"):
            emails.add(l["email"].strip().lower())
    try:
        mk = load("mk_leads.json", []) or []
    except Exception:
        mk = []
    for l in mk if isinstance(mk, list) else []:
        if isinstance(l, dict) and (l.get("status") in ("opted_out", "bounced") or l.get("invalid")) and l.get("email"):
            emails.add(l["email"].strip().lower())
    return {"emails": sorted(emails)[:500], "domains": sorted(domains)[:500]}


def build():
    import lead_report
    leads = load("email_leads.json", [])
    try:   # emails sent with Send now (dashboard) count straight away, before a sending run copies them in
        import roblox_outreach
        roblox_outreach.DRY = True        # read only here: nothing is saved
        roblox_outreach.merge_manual(leads)
    except Exception as e:
        print(f"Send now record not merged ({type(e).__name__})")
    now = datetime.now(timezone.utc)
    days = [(now + timedelta(hours=1) - timedelta(days=i)).date().isoformat() for i in range(20, -1, -1)]   # Lagos days
    daily = {d: {"found": 0, "sent": 0, "followups": 0, "replies": 0} for d in days}
    for l in leads:
        for field, key in (("found", "found"), ("sent_at", "sent"), ("followup_at", "followups"), ("replied_at", "replies")):
            d = _day(l.get(field)) if l.get(field) else ""
            if d in daily:
                daily[d][key] += 1
    emailed = lambda l: l.get("status") in ("sent", "followed_up", "replied", "bounced")
    lagos_today = (now + timedelta(hours=1)).date().isoformat()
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
            table[key]["total"] += 1
            table[key]["today"] += _day(l.get("found")) == lagos_today if l.get("found") else 0
    rows = lambda t: sorted(([k, v["emailed"], v["replied"], v["waiting"], v["bounced"], v["total"], v["today"]] for k, v in t.items()), key=lambda r: (-r[1], -r[3]))
    replies = sorted([l for l in leads if l.get("status") == "replied"], key=lambda l: l.get("replied_at", ""), reverse=True)[:20]
    today = (now + timedelta(hours=1)).date().isoformat()   # Lagos day
    try:
        import roblox_outreach
        cap = roblox_outreach.todays_cap()
    except Exception:
        cap = None
    port, seed_info = portfolio(leads), load("seed_last.json", {})
    return {
        "generated_at": now.isoformat(),
        "totals": dict(Counter(l.get("status", "new") for l in leads)),
        "leads": len(leads),
        "today": {"sent": sum(1 for l in leads if l.get("sent_at") and _day(l["sent_at"]) == today),
                  "followups": sum(1 for l in leads if l.get("followup_at") and _day(l["followup_at"]) == today),
                  "replies": sum(1 for l in leads if l.get("replied_at") and _day(l["replied_at"]) == today), "cap": cap},
        "daily": [{"day": d, **v} for d, v in daily.items()],
        "sources": rows(by_src), "niches": rows(by_niche), "countries": rows(by_country)[:15], "languages": rows(by_lang),
        "inbox": inbox(leads),
        "tests": tests_log(),
        "todo": TODO,
        "replies": [{"name": l.get("channel") or l.get("game") or "", "source": lead_report.where(l)[0], "niche": l.get("niche", ""),
                     "country": l.get("country", ""), "lang": l.get("lang", ""), "replied": (l.get("replied_at") or "")[:10],
                     "url": l.get("url", ""), "text": (l.get("reply_text") or "")[:220]} for l in replies],
        "serper": load("serper_balance.json", {}),
        "seed": seed_info,
        "runs": runs(),
        "health": with_box_counts(load("health.json", {}), leads, today),
        "portfolio": port,
        "source_performance": source_performance(leads, port.get("opened_by") if port.get("configured") and not port.get("error") else None, seed_info),
        "lead_index": lead_index(leads),
        "learning": learning(leads),
        "box_days": box_days(leads),
        "activity": activity(leads),
        "marketers": marketers(),
        "wording": wording_samples(leads),
        "funnel_by": funnel_by(leads),
        "upcoming": upcoming(leads),
        "spamtest": spamtest(),
        "push_health": push_health(),
        "hq": hq(),
        "optouts": optouts(leads),
    }


def spamtest():
    st = load("spamtest.json", {})
    try:
        import spam_test
        configured = bool(spam_test.seeds()) or bool(st.get("configured"))
    except Exception:
        configured = bool(st.get("configured"))
    return {"configured": configured, "history": (st.get("history") or [])[-30:], "pending": len(st.get("pending") or []),
            "error": st.get("error", "")}


def hq():
    """Deals, blocks and quick replies as saved from the dashboard (the page reads the live copy when it can)."""
    import hq_state
    return hq_state.load()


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
    stats["alerts"] = alerts(stats, stats.get("health") or {}, datetime.now(timezone.utc))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    import hq_state
    json.dump(hq_state.encrypt(stats, pw, compress=True), open(OUT, "w"))
    print(f"dashboard data written for {stats['leads']} leads (encrypted)")


if __name__ == "__main__":
    main()
