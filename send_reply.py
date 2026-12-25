#!/usr/bin/env python3
"""Reply from the dashboard: sends the answer you wrote on an Inbox card, from the mailbox the person wrote to, in the
same email thread. No Gmail needed.

  python send_reply.py --id 3f9a1c0b7d2e

The reply text never goes through the public repo: the dashboard saves it, encrypted, in HQ_STATE under
"outbox" -> {id: {"lid": lead id, "text": reply, "at": time}}, and only the random id appears in the run's title.
Telegram confirms (or says why not). The dashboard removes the text from the outbox once it sees the run succeed.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

import digest
import hq_state
import roblox_outreach as o
import suppression

REPLIES = os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "replies.json")


def main():
    args = sys.argv[1:]
    rid = (args[args.index("--id") + 1] if "--id" in args else "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{6,32}", rid):
        print("A reply id (hex) is needed.")
        return 1
    st = hq_state.load()
    item = (st.get("outbox") or {}).get(rid)
    if not item or not str(item.get("text") or "").strip():
        print("That reply isn't in the outbox (already sent, or not saved).")
        return 1
    text = str(item["text"]).strip()
    if re.search(r"\[[A-Z][A-Z0-9 ,'/-]{2,}\]", text):
        digest.urgent("Reply NOT sent: it still has [BRACKETS] to fill in. Edit it on the Inbox card and send again.")
        print("not sent: unfilled [brackets]")
        return 1
    leads = o.load_leads()
    lead = next((l for l in leads if hq_state.lid(l.get("email", "")) == item.get("lid")), None)
    if not lead:
        print("not sent: lead not found")
        digest.urgent("Reply NOT sent: that person isn't in the saved leads any more.")
        return 1
    if __import__("countries").lead_excluded(lead) or suppression.is_suppressed(lead.get("email")) or lead.get("status") in ("opted_out", "blocked", "bounced") or lead.get("invalid"):
        print("not sent: blocked")
        digest.urgent(f"Reply NOT sent to {lead['email']}: they're blocked in the dashboard (Don't message again).")
        return 1
    from sender.gmail_client import MultiGmailService
    svc = MultiGmailService(mode="all")
    primary = o.pick_mailbox(svc)
    import mailbox_pause
    box = lead.get("sender") if lead.get("sender") in svc.accounts and not mailbox_pause.is_disabled(lead.get("sender")) else primary
    if not box:
        print("not sent: no mailbox connected")
        digest.urgent("Reply NOT sent: no sending mailbox is connected.")
        return 1
    subj = lead.get("sent_subject") or "your reply"
    subject = subj if subj.lower().startswith("re:") else "Re: " + subj
    res = svc.send_email(lead["email"], subject, text, from_account_email=box,
                         thread_id=lead.get("thread_id"), in_reply_to=lead.get("message_id"))
    name = lead.get("channel") or lead.get("game") or lead.get("name") or lead["email"]
    if not res:
        print(f"not sent: the mail server refused it ({svc.last_failure})")
        digest.urgent(f"Reply NOT sent to {name} <{lead['email']}>: the mail server refused it from {box} ({svc.failure_text()}).")
        return 1
    try:
        done = json.load(open(REPLIES))
    except Exception:
        done = {}
    done[rid] = {"lid": item.get("lid"), "at": datetime.now(timezone.utc).isoformat(), "from": box,
                 "message_id": res.get("message_id")}
    os.makedirs(os.path.dirname(REPLIES), exist_ok=True)
    json.dump(done, open(REPLIES, "w"))
    print(f"reply sent to {o.mask(lead['email'])} from {o.mask(box)}")
    digest.urgent(f"REPLY SENT to {name} <{lead['email']}> from {box}:\n\n{text[:1200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
