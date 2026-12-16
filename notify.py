#!/usr/bin/env python3
"""Phone notifications from the dashboard app (Web Push).

Turning notifications on in the dashboard (Controls, Phone notifications) saves, inside the encrypted HQ_STATE:
  "push": {"vapid": {"public": "...", "private": "..."},          keys made once, in your browser
           "subs": [{"endpoint": ..., "keys": {...}, "device": "Android", "at": ...}],
           "prefs": {"reply": true, "sending": true, "job": true, "problem": true, "scout": false}}
Every job that has something to tell you calls push(kind, title, body). Nothing is sent for a kind you switched off.
Sends need HQ_STATE and DASHBOARD_PASSWORD in the job's environment (the encrypted settings) and pywebpush installed.

  python notify.py --test                     send a test notification to every phone that turned them on
  python notify.py KIND "Title" "Body" [URL]  send one (used by the shell steps, e.g. the watchdog)
"""
import json
import os
import re
import sys

DASH = os.getenv("DASHBOARD_URL", "https://portfolio.iffystudio.site/dashboard.html")
KINDS = {"reply": "Replies", "sending": "Sending", "job": "Job posts", "problem": "Problems", "scout": "Scouting", "other": "Other"}
DEFAULT_PREFS = {"reply": True, "sending": True, "job": True, "problem": True, "scout": False, "other": True}
TAB = {"reply": "inbox", "job": "leads", "sending": "overview", "problem": "health", "scout": "leads", "other": "overview"}
_state = {"cfg": None, "dead": []}


def _cfg():
    if _state["cfg"] is None:
        try:
            import hq_state
            _state["cfg"] = hq_state.load().get("push") or {}
        except Exception:
            _state["cfg"] = {}
    return _state["cfg"]


def kind_of(text):
    """Guess the kind of an alert from its words (for messages sent through digest.urgent without a kind)."""
    t = (text or "").lower()
    if re.search(r"\breplied\b|new reply|replies? (came|in)|answered your email", t):
        return "reply"
    if re.search(r"job post|buyer post|hiring", t):
        return "job"
    if re.search(r"watchdog|stopped|failed|paused|slowed|bounce|refused|not sent|error|expired|won't log in|can't|could not", t):
        return "problem"
    if re.search(r"sending (started|finished|done)|daily limit|emails? (went|sent) today", t):
        return "sending"
    if re.search(r"scout|new leads", t):
        return "scout"
    return "other"


def push(kind, title, body="", url=None, tag=None, urgent=None):
    """Sends one notification to every phone that turned them on. Returns how many it reached."""
    cfg = _cfg()
    subs, vapid = cfg.get("subs") or [], cfg.get("vapid") or {}
    prefs = {**DEFAULT_PREFS, **(cfg.get("prefs") or {})}
    if not subs or not vapid.get("private") or not prefs.get(kind, True):
        return 0
    try:
        from pywebpush import webpush, WebPushException
        from py_vapid import Vapid02
    except ImportError:
        print("notify: pywebpush is not installed in this job")
        return 0
    key = Vapid02.from_raw(vapid["private"].encode())
    payload = json.dumps({"title": title[:120], "body": (body or "")[:400], "kind": kind, "tag": tag or kind,
                          "url": url or f"{DASH}#{TAB.get(kind, 'overview')}"})
    sent = 0
    for s in subs:
        try:
            # "Urgency: high" makes Android deliver it at once even when the phone is idle or saving battery;
            # without it, the push service may hold it for minutes and deliver it in a batch
            webpush({"endpoint": s["endpoint"], "keys": s["keys"]}, payload, vapid_private_key=key,
                    vapid_claims={"sub": "mailto:notifications@iffystudio.site"}, ttl=6 * 3600, timeout=15,
                    headers={"Urgency": "high" if urgent or (urgent is None and kind not in ("sending", "scout")) else "normal"})
            sent += 1
        except WebPushException as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            print(f"notify: a phone refused ({code}){' - its subscription has expired, turn notifications on again there' if code in (404, 410) else ''}")
        except Exception as e:
            print(f"notify: send failed ({type(e).__name__})")
    return sent


def from_text(text, kind=None):
    """A notification from a Telegram-style alert: first line as the title, the rest as the text."""
    lines = [l.strip() for l in (text or "").strip().splitlines() if l.strip()]
    if not lines:
        return 0
    k = kind or kind_of(text)
    return push(k, lines[0][:120], " ".join(lines[1:])[:400])


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "--test":
        n = push("other", "Scouting HQ notifications are on", "This is a test. You'll get replies, sending updates, job posts and problems here.")
        print(f"test notification sent to {n} phone(s)")
    else:
        n = push(a[0], a[1] if len(a) > 1 else "", a[2] if len(a) > 2 else "", a[3] if len(a) > 3 else None)
        print(f"notification sent to {n} phone(s)")
