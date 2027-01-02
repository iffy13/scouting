"""Paused sending mailboxes. Default: none paused. samuel@ was rested from
2026-12-25 (v1.6.5, no access to its linked Gmail) and re-enabled 2027-01-02
(v1.9.1) once its login moved to the new Gmail behind it.
Set DISABLED_MAILBOXES to a comma list of prefixes/addresses to pause mailboxes.
Reading replies is unaffected; only sending is refused, everywhere."""
import os
PREFERRED = ["hello", "info", "admin"]
def disabled():
    raw = os.getenv("DISABLED_MAILBOXES", "")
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
