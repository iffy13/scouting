#!/usr/bin/env python3
"""Quick reply check (every 10 minutes, its own lane): a lead's reply reaches your phone within minutes instead of
waiting for the next sending run.

It reads each sending mailbox's inbox from the last day (one login per mailbox), matches the messages to leads you
emailed, and for each new reply sends a phone notification and a Telegram message. It saves nothing to the leads: the
sending run records the reply as before, and skips its own notification for replies listed here (reply_watch/notified.json).
"""
import json
import os
import re
import sys

import digest
import notify
import roblox_outreach as o

SEEN = os.path.join(os.getenv("REPLY_WATCH_DIR", "reply_watch"), "notified.json")


def delivered(push_sent, telegram_ok):
    """A reply only counts as notified when it reached a phone or Telegram actually accepted it."""
    return (push_sent or 0) >= 1 or bool(telegram_ok)


def mark_if_delivered(seen, key, push_sent, telegram_ok, stamp):
    """Record key in seen only on confirmed delivery; otherwise leave it for the next check
    (the 1-day inbox window below caps how long an undelivered reply keeps retrying)."""
    if not delivered(push_sent, telegram_ok):
        return False
    seen[key] = stamp
    return True


def main():
    try:
        seen = json.load(open(SEEN))
    except Exception:
        seen = {}
    leads = o.load_leads()
    from sender.gmail_client import MultiGmailService
    svc = MultiGmailService(mode="all")
    boxes = [b for b in svc.accounts if any(l.get("sender") == b for l in leads)]
    found = o.inbox_matches(svc, leads, boxes, days=1)
    by_id = {id(l): l for l in leads}
    new = pending = 0
    for key, (status, text) in found.items():
        l = by_id.get(key)
        if not l or status != "replied" or l.get("status") == "replied":
            continue   # bounces wait for the sending run; replies it already recorded were notified then
        k = o.hashlib.sha1((l.get("email") or "").lower().encode()).hexdigest()[:12]
        if k in seen:
            continue
        who = l.get("channel") or l.get("game") or l["email"].split("@")[0]
        push_sent = notify.push("reply", f"New reply from {who}", re.sub(r"\s+", " ", (text or "").strip())[:300] or "Open the Inbox to read it.", tag="reply-" + k)
        telegram_ok = digest.urgent(o.reply_alert(l, text, l.get("sender") or ""), buttons=o.reply_buttons(l), kind="none")
        if mark_if_delivered(seen, k, push_sent, telegram_ok, o.now().isoformat()):
            new += 1
        else:
            pending += 1
            print(f"reply from {who} reached no phone and no Telegram; will try again next check")
    os.makedirs(os.path.dirname(SEEN), exist_ok=True)
    json.dump(dict(sorted(seen.items(), key=lambda x: x[1])[-2000:]), open(SEEN, "w"))
    print(f"reply check: {new} new {'reply' if new == 1 else 'replies'} notified" + (f", {pending} not delivered yet" if pending else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
