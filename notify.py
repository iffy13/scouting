#!/usr/bin/env python3
"""Phone notifications from the dashboard app (Web Push).

Turning notifications on in the dashboard (Controls, Phone notifications) saves, inside the encrypted HQ_STATE:
  "push": {"vapid": {"public": "...", "private": "..."},          keys made once, in your browser
           "subs": [{"endpoint": ..., "keys": {...}, "device": "Android", "at": ...}],
           "prefs": {"reply": true, "sending": true, "job": true, "problem": true, "scout": false}}
Every job that has something to tell you calls push(kind, title, body). Nothing is sent for a kind you switched off.
Sends need HQ_STATE and DASHBOARD_PASSWORD in the job's environment (the encrypted settings) and pywebpush installed.

Every attempt is recorded in reply_watch/push_health.json (the reply-watch cache lane, which the dashboard
build reads): last attempt, last success, why the last 0-send happened, and the endpoints the push service
says are dead (404/410). HQ_STATE itself is only written by the dashboard, never by jobs, so dead endpoints
are surfaced there for the dashboard to prune on load instead of jobs racing to rewrite HQ_STATE.

  python notify.py --test                     send a test notification to every phone that turned them on
  python notify.py KIND "Title" "Body" [URL]  send one (used by the shell steps, e.g. the watchdog)
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

DASH = os.getenv("DASHBOARD_URL", "https://portfolio.iffystudio.site/dashboard.html")
KINDS = {"reply": "Replies", "sending": "Sending", "job": "Job posts", "problem": "Problems", "scout": "Scouting", "other": "Other"}
DEFAULT_PREFS = {"reply": True, "sending": True, "job": True, "problem": True, "scout": False, "other": True}
TAB = {"reply": "inbox", "job": "leads", "sending": "overview", "problem": "health", "scout": "leads", "other": "overview"}
_state = {"cfg": None, "dead": [], "last_reason": ""}


def _cfg():
    if _state["cfg"] is None:
        try:
            import hq_state
            _state["cfg"] = hq_state.load().get("push") or {}
        except Exception:
            _state["cfg"] = {}
    return _state["cfg"]


def dead_endpoints():
    """Endpoints the push service refused as gone (404/410) during this run."""
    return list(_state["dead"])


def health_path():
    if os.getenv("NOTIFY_HEALTH_FILE"):
        return os.getenv("NOTIFY_HEALTH_FILE")
    folder = os.getenv("NOTIFY_STATE_DIR") or os.getenv("REPLY_WATCH_DIR") or "reply_watch"
    return os.path.join(folder, "push_health.json")


def _record(kind, sent, reason, subs):
    """Merge this attempt into the local health file. Never raises, never touches HQ_STATE."""
    _state["last_reason"] = reason
    try:
        path = health_path()
        try:
            health = json.load(open(path))
            if not isinstance(health, dict):
                health = {}
        except Exception:
            health = {}
        now = datetime.now(timezone.utc).isoformat()
        health.update(last_attempt_at=now, last_kind=kind, last_sent=sent, last_reason=reason)
        if sent > 0:
            health["last_success_at"] = now
        dead = [e for e in health.get("dead_endpoints") or [] if isinstance(e, str)]
        for e in _state["dead"]:
            if e not in dead:
                dead.append(e)
        if subs:   # drop dead entries the dashboard has already pruned from HQ_STATE
            live = {s.get("endpoint") for s in subs if isinstance(s, dict)}
            dead = [e for e in dead if e in live]
        health["dead_endpoints"] = dead[-50:]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(health, f)
        os.replace(tmp, path)
    except Exception as e:
        print(f"notify: push health not recorded ({type(e).__name__})")


def _zero(kind, reason, subs):
    print(f"notify: 0 sent ({kind}): {reason}")
    _record(kind, 0, reason, subs)
    return 0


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
    """Sends one notification to every phone that turned them on. Returns how many it reached.
    A 0 always logs (and records) why: no HQ env, no subscriptions, no key, kind switched off, or every phone refused."""
    cfg = _cfg()
    subs, vapid = cfg.get("subs") or [], cfg.get("vapid") or {}
    prefs = {**DEFAULT_PREFS, **(cfg.get("prefs") or {})}
    if not os.getenv("HQ_STATE", "").strip() or not os.getenv("DASHBOARD_PASSWORD", ""):
        return _zero(kind, "no HQ_STATE/DASHBOARD_PASSWORD in this job's environment, so the saved phones cannot be read", subs)
    if not subs:
        return _zero(kind, "no phone subscriptions saved (turn notifications on in the dashboard, or HQ_STATE could not be read)", subs)
    if not vapid.get("private"):
        return _zero(kind, "no VAPID private key saved in HQ_STATE (turn notifications on again in the dashboard)", subs)
    if not prefs.get(kind, True):
        return _zero(kind, f"'{kind}' notifications are switched off in the dashboard", subs)
    try:
        from pywebpush import webpush, WebPushException
        from py_vapid import Vapid02
    except ImportError:
        return _zero(kind, "pywebpush is not installed in this job", subs)
    try:
        key = Vapid02.from_raw(vapid["private"].encode())
    except Exception as e:
        return _zero(kind, f"the saved VAPID key could not be read ({type(e).__name__})", subs)
    payload = json.dumps({"title": title[:120], "body": (body or "")[:400], "kind": kind, "tag": tag or kind,
                          "url": url or f"{DASH}#{TAB.get(kind, 'overview')}"})
    sent, refused = 0, []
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
            refused.append(str(code))
            if code in (404, 410) and s.get("endpoint") and s["endpoint"] not in _state["dead"]:
                _state["dead"].append(s["endpoint"])
            print(f"notify: a phone refused ({code}){' - its subscription has expired, turn notifications on again there' if code in (404, 410) else ''}")
        except Exception as e:
            refused.append(type(e).__name__)
            print(f"notify: send failed ({type(e).__name__})")
    if sent == 0:
        return _zero(kind, f"every phone refused ({', '.join(refused) or 'no attempt made'})", subs)
    _record(kind, sent, "", subs)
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
