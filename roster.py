"""The list of connected sending mailboxes, kept in manual_sends/mailboxes.json (the Send now cache).

The dashboard's mailbox list comes from the sending run's health file, which is only saved when a sending run ends. Send
now and the mailbox login check also write this list, so a newly connected mailbox shows in the dashboard straight away.
Only addresses, login names and hosts are kept: never a password.
"""
import json
import os
from datetime import datetime, timezone

PATH = os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "mailboxes.json")


def save(boxes):
    """boxes: {address: {"login": ..., "host": ..., "ok": bool}}."""
    try:
        old = json.load(open(PATH))
    except Exception:
        old = {}
    now = datetime.now(timezone.utc).isoformat()
    out = {}
    for addr, r in boxes.items():
        addr = str(addr).strip().lower()
        prev = (old.get("boxes") or {}).get(addr) or {}
        out[addr] = {"login": r.get("login") or addr, "host": r.get("host", ""), "ok": r.get("ok", True),
                     "since": prev.get("since") or now[:10]}
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    json.dump({"at": now, "boxes": out}, open(PATH, "w"))
