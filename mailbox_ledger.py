#!/usr/bin/env python3
"""Shared daily quota ledger: how many emails each mailbox has sent today, across every track.

admin@ is no longer reserved for the digital-marketer (buyer email) line: every mailbox may send
for every track. That only works if the tracks share one daily budget per mailbox instead of each
spending its own cap from the same Gmail account. This module is that shared count.

Cap design
----------
Each track keeps its own cap (roblox warm-up / MAILBOX_MAX, marketers MK_START..MK_MAX, general
MAILBOX_DAILY_CAP + warm-up). The total sent from one mailbox across ALL tracks in a Lagos day may
not exceed the *shared cap*:

    shared_cap(track_cap) = max(track_cap, MAILBOX_SHARED_DAILY_CAP if set)

So the binding ceiling is the largest cap any track that runs today would allow that mailbox
(e.g. admin@: marketers cap up to 80, roblox cap seeded from the marketers history so it is at
least the marketers cap), or an explicit MAILBOX_SHARED_DAILY_CAP floor/override if the user sets
one higher. Every track computes its room as ``shared_cap(its cap) - all-track sends today`` and
also never sends more than its own cap, so no track can push the mailbox over the shared ceiling
on its own; whichever track runs first consumes room the others then see as gone.

Sources (all optional; a missing state dir/file/database simply counts as 0, so local runs and
workflows that have not restored another track's cache degrade gracefully):
  roblox    roblox_scout_state/email_leads.json   sent_at/followup_at + sender
  marketers marketers_state/leads.json            sent_at/followup_at + sender (may be absent:
                                                  attributed to the MARKETERS_BOX local part)
  manual    manual_sends/sent.json                first/followup sender+at (Send now); sends
                                                  already merged into the roblox leads (same lead
                                                  id + timestamp) are not counted twice
  general   outreach.db scout_leads               sender_inbox, sent_at/followup_sent_at
  author    author DB if found and it records a sender column (the current author_sequences
            table does not, so author sends cannot be attributed and count as 0)

Mailbox matching: a send is attributed to the sender address as recorded. Lookups match a full
address, any alias passed in (e.g. the Gmail login behind a domain address), or the local part
before the @ (marketers leads recorded before `sender` existed only know "admin"). Pass every
identifier you know for a mailbox: ``external_count([address, login], exclude_sources={...})``.

The sending day is the Lagos day (UTC+1, DAY_SHIFT_HOURS), like the rest of the system.
"""
import hashlib
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone

SOURCES = ("roblox", "marketers", "manual", "general", "author")


def _shift():
    try:
        return int(os.getenv("DAY_SHIFT_HOURS", "1") or 1)
    except ValueError:
        return 1


def today_key(now=None):
    """Today's date in Lagos: daily limits reset at midnight Lagos time."""
    return ((now or datetime.now(timezone.utc)) + timedelta(hours=_shift())).date().isoformat()


def day_of(stamp):
    """The Lagos date of a saved timestamp (naive stamps are read as UTC, as the tracks write them)."""
    try:
        t = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return (t + timedelta(hours=_shift())).date().isoformat()
    except Exception:
        return str(stamp or "")[:10]


def shared_cap(track_cap):
    """The all-track ceiling for a mailbox whose track cap is `track_cap` (see module docstring)."""
    try:
        floor = int(os.getenv("MAILBOX_SHARED_DAILY_CAP", "") or 0)
    except ValueError:
        floor = 0
    return max(int(track_cap or 0), floor)


def _lid(email):
    return hashlib.sha1((email or "").strip().lower().encode()).hexdigest()[:10]


def _load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def _paths():
    return {
        "roblox": os.path.join(os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state"), "email_leads.json"),
        "marketers": os.path.join(os.getenv("MK_STATE_DIR", "marketers_state"), "leads.json"),
        "manual": os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "sent.json"),
        "general_db": os.getenv("OUTREACH_DB") or os.getenv("DB_PATH") or "outreach.db",
    }


def _events(day):
    """[(source, sender_key)] for every send on the Lagos `day`, deduped across manual/roblox."""
    paths = _paths()
    out = []

    roblox_leads = _load_json(paths["roblox"], [])
    merged = set()   # (lid, kind, at) already in the roblox leads: a manual copy is the same email
    if isinstance(roblox_leads, list):
        for l in roblox_leads:
            if not isinstance(l, dict):
                continue
            for kind, field in (("first", "sent_at"), ("followup", "followup_at")):
                at = l.get(field)
                if at and day_of(at) == day:
                    out.append(("roblox", str(l.get("sender") or "").strip().lower()))
                    merged.add((_lid(l.get("email", "")), kind, str(at)))

    mk_leads = _load_json(paths["marketers"], [])
    mk_box = os.getenv("MARKETERS_BOX", "admin").strip().lower()
    if isinstance(mk_leads, list):
        for l in mk_leads:
            if not isinstance(l, dict):
                continue
            sender = str(l.get("sender") or "").strip().lower() or mk_box
            for field in ("sent_at", "followup_at"):
                if l.get(field) and day_of(l[field]) == day:
                    out.append(("marketers", sender))

    manual = _load_json(paths["manual"], {})
    if isinstance(manual, dict):
        for lid, rec in manual.items():
            if not isinstance(rec, dict):
                continue
            for kind in ("first", "followup"):
                r = rec.get(kind) or {}
                at = r.get("at")
                if at and day_of(at) == day and (str(lid).lower(), kind, str(at)) not in merged:
                    out.append(("manual", str(r.get("sender") or "").strip().lower()))

    out += _db_events(paths["general_db"], "general", day)
    author_db = _author_db_path()
    if author_db and os.path.abspath(author_db) != os.path.abspath(paths["general_db"]):
        out += _db_events(author_db, "author", day)
    return out


def _db_events(path, source, day):
    """Sends from a sqlite DB with a sender column; [] when absent/unreadable (never creates it)."""
    if not path or not os.path.exists(path):
        return []
    out = []
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table, sender_cols, stamp_cols in (
                ("scout_leads", ("sender_inbox", "sender"), ("sent_at", "followup_sent_at")),
                ("author_sequences", ("sender_inbox", "sender", "mailbox", "from_box"), ("last_sent_at", "sent_at")),
            ):
                if table not in tables:
                    continue
                cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
                sender = next((c for c in sender_cols if c in cols), None)
                stamps = [c for c in stamp_cols if c in cols]
                if not sender or not stamps:
                    continue   # no sender recorded (current author DB): cannot attribute, count 0
                for row in conn.execute(f"SELECT {sender}, {', '.join(stamps)} FROM {table}"):
                    for at in row[1:]:
                        if at and day_of(at) == day:
                            out.append((source, str(row[0] or "").strip().lower()))
        finally:
            conn.close()
    except Exception:
        return []
    return out


def _author_db_path():
    env = os.getenv("AUTHOR_DB_PATH", "").strip()
    if env:
        return env
    for cand in ("author_engine/author.db", "author_engine/authors.db", "author.db", "authors.db"):
        if os.path.exists(cand):
            return cand
    return ""


def counts_today(day=None):
    """{sender_key: {source: n, ..., "total": n}} for the Lagos day (default today).

    sender_key is the address as recorded, or the bare local part when only that is known
    (older marketers leads). Use count_for()/external_count() to look a mailbox up.
    """
    day = day or today_key()
    out = {}
    for source, sender in _events(day):
        if not sender:
            continue
        row = out.setdefault(sender, {s: 0 for s in SOURCES} | {"total": 0})
        row[source] += 1
        row["total"] += 1
    return out


def _identities(box):
    """All keys a mailbox may be recorded under: full addresses/aliases and their local parts."""
    ids = set()
    for b in (box if isinstance(box, (list, tuple, set)) else [box]):
        b = str(b or "").strip().lower()
        if b:
            ids.add(b)
            ids.add(b.split("@")[0])
    return ids


def _matches(sender_key, identities):
    return sender_key in identities or sender_key.split("@")[0] in identities


def breakdown(box, day=None, counts=None):
    """{source: n, "total": n} sent today from this mailbox (address, alias list, or local part)."""
    counts = counts_today(day) if counts is None else counts
    ids = _identities(box)
    out = {s: 0 for s in SOURCES} | {"total": 0}
    for sender, row in counts.items():
        if _matches(sender, ids):
            for s in SOURCES + ("total",):
                out[s] += row.get(s, 0)
    return out


def count_for(box, day=None, counts=None):
    """All-track sends today from this mailbox."""
    return breakdown(box, day, counts)["total"]


def external_count(box, exclude_sources=(), day=None, counts=None):
    """Sends today from this mailbox by tracks other than `exclude_sources`."""
    row = breakdown(box, day, counts)
    return sum(n for s, n in row.items() if s != "total" and s not in set(exclude_sources or ()))


def room(box, cap, exclude_sources=(), day=None, counts=None):
    """How many more emails this mailbox may send today under the shared cap.

    `cap` is the calling track's own cap; the ceiling is shared_cap(cap). Sends by the excluded
    sources (usually the caller's own track, which it counts itself, possibly fresher than the
    state files) are not subtracted: such a caller does
    ``min(own_cap - own_sends, room(box, cap, exclude_sources={own}) - own_sends)``.
    With no exclusions this is simply the all-track room left.
    """
    return max(0, shared_cap(cap) - external_count(box, exclude_sources, day, counts))


def marketers_meta():
    return _load_json(os.path.join(os.getenv("MK_STATE_DIR", "marketers_state"), "meta.json"), {}) or {}


def marketers_cap_today(day=None):
    """The marketers track's cap today (MK_START + MK_STEP/day up to MK_MAX), or None if its
    state is absent (so callers can tell "unknown" from a real cap)."""
    meta = marketers_meta()
    leads = _load_json(_paths()["marketers"], None)
    if not meta and leads is None:
        return None
    start = meta.get("start") or marketers_first_day() or (day or today_key())
    try:
        days = max(0, (datetime.fromisoformat(day or today_key()) - datetime.fromisoformat(str(start)[:10])).days)
    except Exception:
        days = 0
    start_cap = int(os.getenv("MK_START", "15") or 15)
    step = int(os.getenv("MK_STEP", "7") or 7)
    top = int(os.getenv("MK_MAX", "80") or 80)
    return min(top, start_cap + step * days)


def marketers_first_day():
    """Earliest day the marketers mailbox is known to have sent (meta start or first sent_at)."""
    days = []
    start = marketers_meta().get("start")
    if start:
        days.append(str(start)[:10])
    leads = _load_json(_paths()["marketers"], [])
    if isinstance(leads, list):
        days += [day_of(l["sent_at"]) for l in leads if isinstance(l, dict) and l.get("sent_at")]
    return min(days) if days else ""


def marketers_totals(box=None):
    """All-time marketers numbers for the mailbox card: sent/replies/bounced (first emails)."""
    leads = _load_json(_paths()["marketers"], [])
    out = {"sent_total": 0, "replies": 0, "bounced": 0}
    if not isinstance(leads, list):
        return out
    for l in leads:
        if not isinstance(l, dict) or not l.get("sent_at"):
            continue
        out["sent_total"] += 1
        out["replies"] += l.get("status") == "replied"
        out["bounced"] += l.get("status") == "bounced"
    return out


def block_reason(box_label, room_left, cap, used, resting=False, studio_used=0, slow_day=5):
    """Why a mailbox cannot send now, or "" if it can. Keeps "not connected" (checked by the
    caller against the connected accounts) distinct from "no room" and "resting (bounces)"."""
    if resting and studio_used >= slow_day:
        return (f"{box_label} is resting today (bounces slowed it to {slow_day} studio emails, "
                f"already sent); try another mailbox or tomorrow")
    if room_left <= 0:
        return (f"{box_label} has no room left today: {used} of its {cap} shared daily limit "
                f"already used across all tracks; try another mailbox or tomorrow")
    return ""
