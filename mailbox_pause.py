"""Paused sending mailboxes. Default: samuel@ is rested (no access to its linked Gmail).
Set DISABLED_MAILBOXES="" to re-enable, or a comma list of prefixes/addresses to pause others.
Reading replies is unaffected; only sending is refused, everywhere."""
import os
PREFERRED = ["hello", "info", "admin"]
def disabled():
    raw = os.getenv("DISABLED_MAILBOXES", "samuel")
    return {x.strip().lower() for x in raw.split(",") if x.strip()}
def is_disabled(addr):
    a=str(addr or "").strip().lower(); return bool(a) and (a in disabled() or a.split("@")[0] in disabled())
def reason(addr):
    return f"{str(addr).split('@')[0]}@ is paused for sending (no access to its linked Gmail); rerouted to another mailbox"
def replacement(addr, accounts=()):
    """hello/info/admin on same domain, preferring a connected account when accounts given."""
    dom=str(addr or "").partition("@")[2].lower()
    if not dom: return None
    cands=[f"{p}@{dom}" for p in PREFERRED if not is_disabled(f"{p}@{dom}")]
    acc={str(a).lower():a for a in accounts}
    for c in cands:
        if c in acc: return acc[c]
    return cands[0] if cands and not accounts else None
