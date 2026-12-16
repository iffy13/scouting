#!/usr/bin/env python3
"""Send now: emails the leads you pressed Send on in the dashboard, straight away, without waiting for the queue.

  python send_now.py --lids 1a2b3c4d5e,6f7a8b9c0d [--box admin]

--box picks the mailbox the first emails go from (its address, or just the part before the @). Without it, the best
mailbox for each lead's line of work is used. Follow-ups always go from the mailbox that wrote first, in the same thread.

A lead id is the first 10 characters of the SHA-1 of the lead's email (never the email itself, so it can sit in the run's
title and logs). A waiting lead gets its first email; a lead already emailed once gets its follow-up, in the same thread,
from the same mailbox.

The sending run keeps its own copy of the leads, so what is sent here is recorded in manual_sends/sent.json (its own
cache). The sending run merges that record at its start, and before every email it checks which leads have a Send now run
in progress, so nobody is emailed twice.
"""
import json
import os
import sys
from datetime import datetime, timezone

import digest
import hq_state
import roblox_outreach as o

MANUAL_DIR = os.getenv("MANUAL_SENDS_DIR", "manual_sends")
MANUAL = os.path.join(MANUAL_DIR, "sent.json")


def load_manual():
    try:
        return json.load(open(MANUAL))
    except Exception:
        return {}


GAP_MIN = float(os.getenv("SEND_NOW_GAP_MIN", "150"))   # seconds between emails in a batch: one at a time, like the
GAP_MAX = float(os.getenv("SEND_NOW_GAP_MAX", "300"))   # regular sending, so a batch never looks like a blast


def wait_turn():
    """Batches go one after another: wait while an older Send now run is still going (up to 5 hours)."""
    import time
    me = int(os.getenv("GITHUB_RUN_ID") or 0)
    if not me:
        return
    for i in range(600):
        ahead = [r for r in o.gh_runs("send_lead.yml", 30)
                 if int(r.get("id") or 0) < me and r.get("status") in o.WAITING + ("in_progress",)]
        if o.test_batch_active():
            ahead.append({"test": True})   # a test batch is going: Send now waits for it too
        if not ahead:
            return
        if i % 10 == 0:
            print(f"waiting for {len(ahead)} earlier batch(es) to finish")
        time.sleep(30)


def main():
    args = sys.argv[1:]
    lids = [x.strip().lower() for x in (args[args.index("--lids") + 1] if "--lids" in args else "").split(",") if x.strip()][:20]
    if not lids:
        print("No lead ids given.")
        return 1
    want = (args[args.index("--box") + 1] if "--box" in args and args.index("--box") + 1 < len(args) else os.getenv("SEND_BOX", "")).strip().lower()
    wait_turn()
    leads, manual = o.load_leads(), load_manual()
    by = {hq_state.lid(l.get("email", "")): l for l in leads}
    from sender.gmail_client import MultiGmailService
    svc = MultiGmailService(mode="all")
    primary = o.pick_mailbox(svc)
    if not primary:
        print("The main mailbox is not connected.")
        digest.urgent("Send now failed: the main mailbox is not connected. Check the mailbox secrets.")
        return 1
    boxes = o.sending_boxes(svc, primary)
    cfg = o.box_settings(boxes, primary)
    try:   # the dashboard lists every connected mailbox straight away
        import roster
        roster.save({b: {"login": ((svc.accounts.get(b) or {}).get("cfg") or {}).get("user", b),
                         "host": ((svc.accounts.get(b) or {}).get("cfg") or {}).get("host", "")} for b in boxes})
    except Exception as e:
        print(f"mailbox list not saved ({type(e).__name__})")
    chosen = None
    if want:
        chosen = next((b for b in boxes if b == want or b.split("@")[0] == want.split("@")[0]), None)
        if not chosen:
            print(f"the chosen mailbox ({want.split('@')[0]}@) isn't connected")
            digest.urgent(f"Send now: the mailbox you picked ({want.split('@')[0]}@) isn't connected, so nothing was sent.", kind="none")
            try:
                import notify
                notify.push("problem", "Send now: not sent", f"The mailbox you picked ({want.split('@')[0]}@) isn't connected.", urgent=True)
            except Exception:
                pass
            return 1
        print(f"first emails go from the mailbox you picked: {o.mask(chosen)}")
    blocks = hq_state.blocked_sets(hq_state.load())
    today = o.today_key()   # the sending day runs on Lagos time
    try:   # a mailbox the bounce guard slowed today sends only a few here too
        resting = {b for b, d in json.load(open(os.path.join(o.STATE_DIR, "box_pause.json"))).items() if d == today and b != primary}
    except Exception:
        resting = set()
    if resting:
        print(f"slowed today (bounces): {', '.join(o.mask(b) for b in resting)}")
    # room left today in each extra mailbox (its warm-up limit minus what it sent today, here and in sending runs):
    # Send now uses hello@ and the other extra mailboxes first for their lines, so they're used every day
    caps = o.box_caps(boxes, primary)[0]
    used = {b: o.sent_by(leads, b, primary) + sum(1 for r in manual.values() for k in ("first", "followup")
                                                  if (r.get(k) or {}).get("sender") == b and o.day_of((r.get(k) or {}).get("at", "")) == today)
            for b in boxes}
    room = {b: (min(caps.get(b, 0), o.BOX_SLOW_DAY) if b in resting else caps.get(b, 0)) - used[b] for b in boxes}
    others = o.claimed(exclude_run=os.getenv("GITHUB_RUN_ID") or "self")   # leads other Send now runs have sent or are sending
    sent, failed = [], []
    for lid in lids:
        l = by.get(lid)
        if not l:
            failed.append((lid, "lead not found (it may have been removed)"))
            continue
        name = l.get("channel") or l.get("game") or l.get("name") or l["email"]
        rec = manual.get(lid) or {}
        first = rec.get("first") or {}
        status = l.get("status", "new")
        if first and status == "new":
            status = "sent"          # sent here earlier, not merged into the sending run's copy yet
        if rec.get("followup"):
            status = "followed_up"
        if hq_state.is_blocked(l.get("email"), *blocks) or l.get("no_followup"):
            failed.append((name, "blocked in the dashboard"))
            continue
        if status == "new" and lid in others:
            failed.append((name, "already sent from the dashboard (another Send now)"))
            continue
        if status == "new":
            ok, why = o.verify_address(l)
            if ok is None or not ok:
                failed.append((name, why if ok is not None else "the address couldn't be checked"))
                continue
            line = o.lead_line(l)
            own = [b for b in boxes if cfg[b]["on"] and line in cfg[b]["lines"]]
            extra = [b for b in own if b != primary and room.get(b, 0) > 0]
            box = extra[0] if extra else (primary if primary in own or not own else own[0])
            if chosen:
                box = chosen   # you picked the mailbox in the dashboard
            subject, body = o.compose(l)
            follow = False
        elif status == "sent":
            when = first.get("at") or l.get("sent_at") or ""
            try:
                age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(when)).total_seconds() / 3600
            except Exception:
                age_h = 999
            if age_h < 24:
                failed.append((name, "already emailed today; a follow-up is possible from tomorrow"))
                continue
            box = l.get("sender") or first.get("sender") or primary
            if box not in boxes:
                failed.append((name, "the mailbox that wrote first isn't connected"))
                continue
            subject, body = o.compose_followup(dict(l, **({"sent_subject": first["subject"]} if first.get("subject") else {})))
            follow = True
        else:
            failed.append((name, f"already {status.replace('_', ' ')}"))
            continue
        if sent:   # several at once: one at a time, a few minutes apart
            import random
            import time
            time.sleep(random.uniform(GAP_MIN, GAP_MAX))
        probs = o.lint(subject, body)
        if probs:
            failed.append((name, f"the email didn't pass the spam check ({', '.join(probs)})"))
            continue
        tid = l.get("thread_id") or first.get("thread_id")
        mid = l.get("message_id") or first.get("message_id")
        res = svc.send_email(l["email"], subject, body, from_account_email=box,
                             thread_id=tid if follow else None, in_reply_to=mid if follow else None)
        if not res:
            failed.append((name, f"the mail server refused it ({svc.last_failure or 'unknown'})"))
            continue
        room[box] = room.get(box, 0) - 1
        stamp = datetime.now(timezone.utc).isoformat()
        rec = manual.setdefault(lid, {})
        if follow:
            rec["followup"] = {"at": stamp, "sender": box}
        else:
            rec["first"] = {"at": stamp, "sender": box, "subject": subject, "body": body,
                            "thread_id": res.get("thread_id"), "message_id": res.get("message_id")}
        os.makedirs(MANUAL_DIR, exist_ok=True)
        json.dump(manual, open(MANUAL, "w"))
        sent.append((name, l["email"], box, follow))
        print(f"sent {'follow-up' if follow else 'first email'} to {o.mask(l['email'])} from {o.mask(box)}")
    if chosen and room.get(chosen, 1) < 0 and chosen != primary:
        print(f"{o.mask(chosen)} went {-room[chosen]} over its warm-up limit for today")
    lines = []
    if sent:
        lines.append("SENT NOW: " + "; ".join(f"{n} <{e}> ({'follow-up' if f else 'first email'} from {b})" for n, e, b, f in sent))
    if failed:
        lines.append("NOT SENT: " + "; ".join(f"{n}: {why}" for n, why in failed))
    for n, why in failed:
        print(f"not sent: {why}")
    if lines:
        digest.urgent("\n".join(lines), kind="none")
    # phone notification: this Send now batch is done, with how many went out and from which mailbox
    try:
        import notify
        total = len(sent) + len(failed)
        boxes = {}
        for _, _, b, _ in sent:
            boxes[b.split("@")[0] + "@"] = boxes.get(b.split("@")[0] + "@", 0) + 1
        title = f"Send now done: {len(sent)} of {total} sent" if total > 1 else ("Send now done: sent" if sent else "Send now: not sent")
        body = (" · ".join(f"{k} {v}" for k, v in boxes.items()) + (". " if boxes else "")) + \
            (f"{len(failed)} not sent: " + "; ".join(f"{n}: {why}" for n, why in failed[:3]) + ("…" if len(failed) > 3 else "") if failed else "All went out.")
        notify.push("sending", title, body, tag="sendnow-" + os.getenv("GITHUB_RUN_ID", "local"), urgent=True)
    except Exception as e:
        print(f"send-now notification skipped ({type(e).__name__})")
    if sent:
        o.refresh_dashboard("Send now batch done")   # the dashboard's Today and Activity show these within a few minutes
    return 0 if sent and not failed else (2 if sent else 1)   # 2: some sent, some not (Telegram lists which)


if __name__ == "__main__":
    sys.exit(main())
