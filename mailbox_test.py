#!/usr/bin/env python3
"""Sends a test email from one of your sending mailboxes, started from the dashboard (Controls, Send a test email) through the Test email workflow.

The recipients, the mailbox and the kind of email are read from the encrypted dashboard state (HQ_STATE, key "test"),
so no address appears in this public repository or its run logs. Logs and Telegram show masked addresses only.

  "test": {"from": "hello@iffystudio.site", "to": ["a@b.com"], "kind": "plain" | "sample", "at": "..."}

plain:  a short note saying it's a test of the sending setup.
sample: a copy of your most recent real outreach email (same subject and text), to see exactly what leads receive.
"""
import json
import os
import sys

import digest
import hq_state

STATE_DIR = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
MAX_TO = 10


def mask(e):
    u, _, d = (e or "").partition("@")
    return (u[:2] + "***@" + d) if d else "***"


def main():
    t = hq_state.load().get("test") or {}
    to = [e.strip().lower() for e in t.get("to", []) if "@" in str(e)][:MAX_TO]
    frm = str(t.get("from") or "").strip().lower()
    kind = t.get("kind") or "plain"
    if not to:
        print("No test recipients saved. Add them in the dashboard (Controls, Send a test email) and press Send.")
        return 1
    from sender.gmail_client import MultiGmailService
    svc = MultiGmailService(mode="all")
    connected = sorted(svc.accounts)
    if frm not in svc.accounts:
        msg = (f"Test email NOT sent: {mask(frm)} is not connected. Connected mailboxes: "
               f"{', '.join(mask(a) for a in connected) or 'none'}. For an extra mailbox, check its MAILBOX_2_JSON secret "
               "(email, provider, user, password).")
        print(msg)
        digest.urgent(msg)
        return 1
    subject = "Test email from Iffy Studio"
    body = (f"Hi,\n\nThis is a test email from {frm}, sent by the Iffy Studio outreach system to check that sending works.\n\n"
            "No need to reply.\n\nSamuel")
    if kind == "sample":
        try:
            leads = json.load(open(os.path.join(STATE_DIR, "email_leads.json")))
            last = max((l for l in leads if l.get("sent_at") and l.get("sent_body")), key=lambda l: l["sent_at"])
            subject, body = last.get("sent_subject") or subject, last["sent_body"]
        except Exception:
            print("No real outreach email saved yet: sending the plain test instead.")
    ok, bad = [], []
    for e in to:
        res = svc.send_email(e, subject, body, from_account_email=frm)
        (ok if res else bad).append(e)
        print(f"{'sent' if res else 'NOT sent'}: {mask(frm)} -> {mask(e)}")
    lines = [f"Test email ({'copy of a real outreach email' if kind == 'sample' else 'plain test'}) from {frm}:",
             f"Sent to {len(ok)}: " + ", ".join(ok)]
    if bad:
        lines.append(f"NOT sent to {len(bad)}: " + ", ".join(bad) + f" (the mail server refused; {svc.last_failure or 'see the run log'})")
    digest.urgent("\n".join(lines))   # Telegram is private, so full addresses are fine there
    return 0 if ok and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
