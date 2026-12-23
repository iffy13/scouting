#!/usr/bin/env python3
"""Lead report: every lead and reply with where it came from, sent to your Telegram as files (never printed in the
public Actions log). Run it from the "Lead report" workflow.

  where it came from   the source (YouTube search, YouTube comments, Steam, Roblox games, server lists, forum posts...)
  which tool found it  the API or search behind it (YouTube Data API, Serper, Steam store, Roblox API...)
  what happened        waiting, sent, followed up, replied, bounced, invalid, skipped or duplicate
"""
import csv
import io
import json
import os
import sys
from collections import Counter, defaultdict

import digest

STATE = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
SOURCE = {   # source -> (where it came from, which tool found it)
    "youtube_daily": ("Small creator, posts often", "YouTube API"),
    "youtube_api": ("YouTube search", "YouTube Data API (free)"),
    "youtube_comments": ("YouTube comment sections", "YouTube Data API (free)"),
    "youtube_search": ("YouTube pages found by Google", "Serper"),
    "steam": ("Steam coming-soon games", "Steam store (free)"),
    "forum": ("Hiring or request post", "Serper search or DevForum (free)"),
    "roblox_game": ("Busy Roblox games", "Roblox API (free)"),
    "kickstarter": ("Kickstarter campaigns", "Serper"),
    "web_server": ("Minecraft server", "Server lists (free) or Serper"),
    "web_studio": ("Studio website", "Serper"), "web_agency": ("Agency website", "Serper"), "web_ugc": ("UGC shop website", "Serper"),
    "web_edu": ("Class or school website", "Serper"), "web_creator": ("Creator website or link page", "Serper"),
    "3d_minis": ("Miniature or STL brand", "Serper"), "3d_product": ("E-commerce brand", "Serper"),
    "3d_aivideo": ("AI video buyer (brands, restaurants, artists, authors...)", "Serper"),
    "3d_vtuber": ("VTuber (web)", "Serper"),
    "3d_characters": ("Game studio needing 3D characters", "Serper"),
    "youtube": ("YouTube search", "YouTube Data API (free)"),
    "seed_muse": ("Muse quality batch", "Muse research"),
}


def where(l):
    src = l.get("source", "")
    if src.startswith("youtube") and l.get("lang") not in (None, "", "en"):
        return SOURCE.get(src, (src, "?"))[0] + f" ({l['lang']})", SOURCE.get(src, (src, "?"))[1]
    return SOURCE.get(src, (src or "unknown", "unknown"))


def build(leads):
    by_src, by_status, replies = defaultdict(Counter), Counter(), []
    for l in leads:
        w, tool = where(l)
        st = l.get("status", "new")
        by_src[(w, tool)][st] += 1
        by_status[st] += 1
        if st == "replied":
            replies.append(l)
    sent = lambda c: c["sent"] + c["followed_up"] + c["replied"] + c["bounced"]
    lines = [f"Leads: {len(leads)} saved", "Status: " + ", ".join(f"{k} {v}" for k, v in by_status.most_common()), "",
             "By where they came from (emailed / replied / waiting):"]
    for (w, tool), c in sorted(by_src.items(), key=lambda kv: -sent(kv[1])):
        rate = f" ({100 * c['replied'] // max(1, sent(c))}% replied)" if sent(c) else ""
        lines.append(f"- {w} [{tool}]: {sent(c)} emailed, {c['replied']} replied{rate}, {c['new']} waiting, {c['bounced']} bounced")
    lines += ["", f"Replies ({len(replies)}):"]
    for l in sorted(replies, key=lambda x: x.get("replied_at", ""), reverse=True):
        w, tool = where(l)
        lines += [f"\n{l.get('channel') or l.get('game') or ''} <{l['email']}>", f"Found via: {w} [{tool}], found {l.get('found', '?')}, "
                  f"emailed {(l.get('sent_at') or '')[:10]}, replied {(l.get('replied_at') or '')[:10]}", l.get("url", ""),
                  f"Our email subject: {l.get('sent_subject', '')}", f"Their reply: {(l.get('reply_text') or '(text not saved for older replies, see your inbox)')[:600]}"]
    out = io.StringIO()
    wr = csv.writer(out)
    wr.writerow(["found", "status", "where it came from", "which tool", "name", "email", "niche", "language", "subscribers",
                 "url", "sent_at", "replied_at", "reply"])
    for l in leads:
        w, tool = where(l)
        wr.writerow([l.get("found", ""), l.get("status", "new"), w, tool, l.get("channel") or l.get("game") or "", l.get("email", ""),
                     l.get("niche", ""), l.get("lang", ""), l.get("subscribers") or "", l.get("url", ""), (l.get("sent_at") or "")[:16],
                     (l.get("replied_at") or "")[:16], (l.get("reply_text") or "")[:300].replace("\n", " ")])
    return "\n".join(lines), out.getvalue()


def replies_text(replies):
    out = [f"YOUR REPLIES ({len(replies)})"]
    for l in sorted(replies, key=lambda x: x.get("replied_at", ""), reverse=True):
        w, tool = where(l)
        out += ["", f"{l.get('channel') or l.get('game') or l['email']}", f"Email: {l['email']}",
                f"Came from: {w} (found with {tool})", f"Emailed {(l.get('sent_at') or '')[:10]}, replied {(l.get('replied_at') or '')[:10]}",
                l.get("url", ""), f"Their reply: {(l.get('reply_text') or 'see your inbox (older reply, text not saved)')[:400]}"]
    return "\n".join(x for x in out if x is not None)


def main():
    try:
        leads = json.load(open(os.path.join(STATE, "email_leads.json")))
    except Exception:
        leads = []
    replies = [l for l in leads if l.get("status") == "replied"]
    # counts only (no names or emails), safe for the public log: how each source performs
    summary, _ = build(leads)
    print(summary.split("\nReplies (")[0])
    from collections import Counter as C
    sent = C((l.get("country") or "unknown") for l in leads if l.get("status") in ("sent", "followed_up", "replied", "bounced"))
    rep = C((l.get("country") or "unknown") for l in leads if l.get("status") == "replied")
    print("\nBy channel country (emailed / replied):")
    for c, n in sent.most_common(15):
        print(f"- {c}: {n} emailed, {rep[c]} replied")
    if "--dry" in sys.argv or not (digest.TG_TOKEN and digest.TG_CHAT):
        print(f"{len(replies)} replies; report not printed here because this log is public")
        return
    if "--all" in sys.argv:          # the full version, only when asked for
        summary, table = build(leads)
        digest._send_document("lead_report.txt", summary.encode("utf-8"), "Lead report: where every lead and reply came from")
        digest._send_document("all_leads.csv", table.encode("utf-8"), "Every lead with its source and status")
    elif not replies:
        digest.urgent("Replies report: no replies recorded yet.")
    else:
        chunk = ""
        for block in replies_text(replies).split("\n\n"):   # Telegram messages hold about 4,000 characters
            if len(chunk) + len(block) > 3700:
                digest.urgent(chunk)
                chunk = ""
            chunk += ("\n\n" if chunk else "") + block
        if chunk:
            digest.urgent(chunk)
    print(f"replies report sent to Telegram ({len(replies)} replies)")


if __name__ == "__main__":
    main()
