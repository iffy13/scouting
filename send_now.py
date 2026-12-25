#!/usr/bin/env python3
"""Send now: emails the leads you pressed Send on in the dashboard, straight away, without waiting for the queue.

  python send_now.py --lids 1a2b3c4d5e,6f7a8b9c0d [--box admin]

--box picks the mailbox the first emails go from (its address, or just the part before the @; every connected
mailbox is allowed, including admin@). Without it, the best mailbox for each lead's line of work is used.
Follow-ups always go from the mailbox that wrote first, in the same thread. A mailbox with no room left in
its shared daily budget (all tracks counted, mailbox_ledger.py) refuses with that reason -- it never sends
over the limit just because it was picked by hand.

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
import mailbox_ledger
import roblox_outreach as o
import suppression

MANUAL_DIR = os.getenv("MANUAL_SENDS_DIR", "manual_sends")
MANUAL = os.path.join(MANUAL_DIR, "sent.json")


def load_manual():
    try:
        return json.load(open(MANUAL))
    except Exception:
        return {}


GAP_MIN = float(os.getenv("SEND_NOW_GAP_MIN", "150"))   # seconds between emails in a batch: one at a time, like the
GAP_MAX = float(os.getenv("SEND_NOW_GAP_MAX", "300"))   # regular sending, so a batch never looks like a blast


def unusable_reason(want, accounts, boxes, primary):
    """Why a picked mailbox cannot send, distinguishing not-connected from connected-but-unusable
    (switched off, an alias of another mailbox, a different domain, not an SMTP login)."""
    local = want.split("@")[0]
    hit = next((a for a in accounts if a.lower() == want or a.split("@")[0].lower() == local), None)
    if hit is None:
        return f"the mailbox you picked ({local}@) isn't connected"
    import mailbox_pause
    if mailbox_pause.is_disabled(hit):
        return f"the mailbox you picked ({local}@) is paused for sending; pick hello@, info@ or admin@"
    if hit.lower() in {x.strip().lower() for x in os.getenv("ROBLOX_MAILBOXES_OFF", "").split(",") if x.strip()}:
        return f"the mailbox you picked ({local}@) is switched off (ROBLOX_MAILBOXES_OFF)"
    if (accounts.get(hit) or {}).get("type") != "smtp":
        return f"the mailbox you picked ({local}@) is connected but not as a sending (SMTP) mailbox"
    if hit.split("@")[-1].lower() != primary.split("@")[-1].lower():
        return f"the mailbox you picked ({local}@) is on a different domain from the main mailbox, so studio sending does not use it"
    return f"the mailbox you picked ({local}@) logs in through the same account as another mailbox (an alias), so it has no limit of its own"


def pick_box(own, primary, room, blocked, overflow=()):
    """Best automatic mailbox for a lead: an extra mailbox for its line with room first (so the
    extras are used every day), then the main one, then an overflow helper with room (the main
    mailbox and admin@ help out by default, as in the regular sending run). None if every
    candidate is out of room or resting -- the caller reports that instead of sending over."""
    ready = [b for b in own if room.get(b, 0) > 0 and not blocked(b)]
    extra = [b for b in ready if b != primary]
    if extra:
        return extra[0]
    if primary in ready:
        return primary
    if ready:
        return ready[0]
    helpers = [b for b in overflow if room.get(b, 0) > 0 and not blocked(b)]
    if helpers:
        return helpers[0]
    if not own and room.get(primary, 0) > 0 and not blocked(primary):
        return primary
    return None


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
            why = unusable_reason(want, svc.accounts, boxes, primary)
            print(why)
            digest.urgent(f"Send now: {why}, so nothing was sent.", kind="none")
            try:
                import notify
                notify.push("problem", "Send now: not sent", why[0].upper() + why[1:] + ".", urgent=True)
            except Exception:
                pass
            return 1
        print(f"first emails go from the mailbox you picked: {o.mask(chosen)}")
    blocks = suppression.load_sets()
    today = o.today_key()   # the sending day runs on Lagos time
    try:   # a mailbox the bounce guard slowed today sends only a few here too
        resting = {b for b, d in json.load(open(os.path.join(o.STATE_DIR, "box_pause.json"))).items() if d == today and b != primary}
    except Exception:
        resting = set()
    if resting:
        print(f"slowed today (bounces): {', '.join(o.mask(b) for b in resting)}")
    # Room left today in each mailbox under the SHARED daily budget: its cap (warm-up, a limit set
    # in Controls, plus any "send more today" extra) minus everything that mailbox sent today on
    # every track -- studio runs, Send now, admin@ buyer emails, the general track. The ledger
    # dedupes Send-now sends already merged into the studio leads.
    caps = o.box_caps(boxes, primary)[0]
    for b in boxes:
        if cfg[b]["cap"] is not None and b.split("@")[0].lower() not in o.cap_overrides():
            caps[b] = int(cfg[b]["cap"]) if b == primary else min(caps[b], int(cfg[b]["cap"]))
    try:
        extra = hq_state.load().get("extra") or {}
        if extra.get("date") == today:
            for b, n in (extra.get("boxes") or {}).items():
                if b in caps and int(n) > 0:
                    caps[b] += int(n)
    except Exception:
        pass
    counts = mailbox_ledger.counts_today(today)
    login_of = lambda b: ((svc.accounts.get(b) or {}).get("cfg") or {}).get("user", b)
    breakdown = {b: mailbox_ledger.breakdown([b, login_of(b)], counts=counts) for b in boxes}
    # The studio leads in hand can be fresher than the state file the ledger read; never undercount.
    studio_used = {b: max(o.sent_by(leads, b, primary), breakdown[b]["roblox"] + breakdown[b]["manual"]) for b in boxes}
    used = {b: studio_used[b] + breakdown[b]["marketers"] + breakdown[b]["general"] + breakdown[b]["author"]
            for b in boxes}
    room = {b: max(0, min(caps.get(b, 0) - studio_used[b],
                          mailbox_ledger.shared_cap(caps.get(b, 0)) - used[b])) for b in boxes}
    for b in boxes:
        other = used[b] - studio_used[b]
        print(f"{o.mask(b)}: {used[b]} of {caps[b]} sent today across all tracks"
              + (f" ({other} by other tracks)" if other else "") + f", room for {room[b]} more")

    dead = {}   # mailbox -> why it refused this run (no_capacity): rested, never hammered lead after lead
    def blocked(b):
        if b in dead:
            return f"{b.split('@')[0]}@ hit a sending limit this run ({dead[b]}); it is resting"
        if not cfg[b]["on"]:
            return f"{b.split('@')[0]}@ is switched off in the dashboard (Controls, Mailboxes)"
        return mailbox_ledger.block_reason(f"{b.split('@')[0]}@", room.get(b, 0), caps.get(b, 0), used.get(b, 0),
                                           resting=b in resting, studio_used=studio_used.get(b, 0),
                                           slow_day=o.BOX_SLOW_DAY)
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
        if __import__("countries").lead_excluded(l) or suppression.is_suppressed(l.get("email"), blocks) or l.get("no_followup") or status in ("opted_out", "blocked", "bounced") or l.get("invalid"):
            failed.append((name, "opted out / blocked (shared suppression)"))
            continue
        if status != "new" and (l.get("replied_at") or status == "replied"):
            failed.append((name, "already replied: no follow-up"))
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
            if chosen:
                box = chosen   # you picked the mailbox in the dashboard: it is used, or refused below
            else:
                box = pick_box(own, primary, room, blocked,
                               overflow=[b for b in boxes if cfg[b]["on"] and cfg[b]["overflow"]])
                if box is None:
                    why = next((blocked(b) for b in own + [primary] if blocked(b)),
                               "no mailbox for this line of work is switched on")
                    failed.append((name, why))
                    continue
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
                failed.append((name, unusable_reason(box.lower(), svc.accounts, boxes, primary)
                               .replace("the mailbox you picked", "the mailbox that wrote first")))
                continue
            subject, body = o.compose_followup(dict(l, **({"sent_subject": first["subject"]} if first.get("subject") else {})))
            follow = True
        else:
            failed.append((name, f"already {status.replace('_', ' ')}"))
            continue
        why = blocked(box)   # shared daily budget, enforced for picked, automatic and follow-up mail alike
        if why:
            failed.append((name, why))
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
        # A mailbox that refuses with no_capacity (provider limit / 4xx / unreachable) rests for the
        # rest of this run. An automatic first email reroutes to another mailbox with room instead of
        # failing every remaining lead the same way; a mailbox picked by hand and follow-ups (same
        # thread, same sender) are not rerouted.
        while not res and svc.last_failure in ("no_capacity", "mailbox_disabled"):
            dead[box] = svc.last_failure_detail or "no_capacity"
            room[box] = 0
            if chosen or follow:
                break
            own_now = [b for b in boxes if cfg[b]["on"] and line in cfg[b]["lines"]]
            nxt = pick_box(own_now, primary, room, blocked,
                           overflow=[b for b in boxes if cfg[b]["on"] and cfg[b]["overflow"]])
            if not nxt or blocked(nxt):
                break
            print(f"{o.mask(box)} refused ({dead[box]}); rerouting {name} to {o.mask(nxt)}")
            box = nxt
            res = svc.send_email(l["email"], subject, body, from_account_email=box)
        if not res:
            failed.append((name, f"the mail server refused it from {box} ({svc.failure_text()})"))
            continue
        room[box] = room.get(box, 0) - 1
        used[box] = used.get(box, 0) + 1
        studio_used[box] = studio_used.get(box, 0) + 1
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
    if chosen:
        print(f"{o.mask(chosen)}: {used.get(chosen, 0)} of {caps.get(chosen, 0)} used today across all tracks, "
              f"room for {room.get(chosen, 0)} more")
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
