#!/usr/bin/env python3
"""Lets scouting and sending run at the same time without overwriting each other's saved work.

They used to share one lane (GitHub concurrency group), so sending stood still whenever a scout ran, and the other way
round. Now each has its own lane and its own cache:

  roblox-scout-v2-*   the sending run's copy: the leads with what was sent, replies, mailbox health (sending owns it)
  scout-side-v1-*     what scouting adds: new leads waiting to be picked up, and scouting's own files

  python scout_sync.py pre     # scout job, before scouting: lay scouting's newer files over the sending copy, add the
                               # leads found earlier that sending hasn't picked up yet
  python scout_sync.py post    # scout job, after: keep the new leads (and changes to waiting leads) in scout_side/
  python scout_sync.py merge   # sending job, at its start: pick up the leads scouting found

A lead is only ever added once (by email). Changes scouting makes to a lead (signals, "possibly a child") are applied
only while that lead is still waiting; once sending has touched it, sending's copy wins.
"""
import hashlib
import json
import os
import shutil
import sys

STATE = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
SIDE = os.getenv("SCOUT_SIDE_DIR", "scout_side")
FILES = os.path.join(SIDE, "files")
LEADS = "email_leads.json"
KEEP_FROM_SENDING = ("verdict", "verdict_by", "invalid_reason")


def _load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def _dump(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def _files(root):
    out = {}
    for d, _, names in os.walk(root):
        for n in names:
            if n.endswith(".tmp"):
                continue
            p = os.path.join(d, n)
            out[os.path.relpath(p, root)] = p
    return out


def _sha(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _key(l):
    return (l.get("email") or "").strip().lower()


def apply_queue(leads, queue, updates):
    """Adds queued leads that aren't there yet and applies updates to leads still waiting. Returns (added, updated)."""
    by = {_key(l): l for l in leads}
    added = updated = 0
    for l in queue:
        k = _key(l)
        if k and k not in by:
            leads.append(l)
            by[k] = l
            added += 1
    for k, new in (updates or {}).items():
        cur = by.get(k)
        if cur is not None and cur.get("status", "new") == "new":
            keep = {f: cur[f] for f in KEEP_FROM_SENDING if f in cur}
            cur.clear()
            cur.update(new, **keep)
            updated += 1
    return added, updated


def pre():
    os.makedirs(STATE, exist_ok=True)
    laid = 0
    for rel, src in _files(FILES).items():   # scouting's own files, when newer than the sending copy's
        if rel == LEADS:
            continue
        dst = os.path.join(STATE, rel)
        if not os.path.exists(dst) or os.path.getmtime(src) > os.path.getmtime(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            laid += 1
    leads = _load(os.path.join(STATE, LEADS), [])
    base = sorted({_key(l) for l in leads})
    side = _load(os.path.join(SIDE, "queue.json"), {})
    added, updated = apply_queue(leads, side.get("leads") or [], side.get("updates") or {})
    if added or updated:
        _dump(os.path.join(STATE, LEADS), leads)
    _dump(os.path.join(SIDE, ".base.json"), base)
    _dump(os.path.join(SIDE, ".pre.json"), {rel: _sha(p) for rel, p in _files(STATE).items()})
    _dump(os.path.join(SIDE, ".pre_leads.json"), {_key(l): l for l in leads if l.get("status", "new") == "new"})
    print(f"scout sync: {laid} scouting files laid over, {added} leads found earlier still waiting for sending to pick up"
          f"{f', {updated} updates' if updated else ''}")


def post():
    leads = _load(os.path.join(STATE, LEADS), [])
    base = set(_load(os.path.join(SIDE, ".base.json"), []))
    before = _load(os.path.join(SIDE, ".pre_leads.json"), {})
    queue = [l for l in leads if _key(l) and _key(l) not in base]
    updates = {}
    for l in leads:
        k = _key(l)
        if k in base and k in before and l != before[k]:
            updates[k] = l
    old = _load(os.path.join(SIDE, "queue.json"), {}).get("updates") or {}
    cur = {_key(l): l for l in leads}
    updates = {k: v for k, v in {**old, **updates}.items() if cur.get(k, {}).get("status", "new") == "new"}
    _dump(os.path.join(SIDE, "queue.json"), {"leads": queue, "updates": updates})
    pre_sha = _load(os.path.join(SIDE, ".pre.json"), {})
    kept = 0
    for rel, p in _files(STATE).items():   # only files scouting changed this run travel in its cache
        if rel == LEADS or rel.endswith(".tmp"):
            continue
        if pre_sha.get(rel) != _sha(p):
            dst = os.path.join(FILES, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst)
            kept += 1
    for f in (".base.json", ".pre.json", ".pre_leads.json"):
        try:
            os.remove(os.path.join(SIDE, f))
        except OSError:
            pass
    print(f"scout sync: {len(queue)} new leads waiting for sending, {len(updates)} waiting-lead updates, {kept} files kept")


def merge():
    side = _load(os.path.join(SIDE, "queue.json"), {})
    if not side:
        print("scout sync: nothing new from scouting")
        return
    path = os.path.join(STATE, LEADS)
    leads = _load(path, [])
    added, updated = apply_queue(leads, side.get("leads") or [], side.get("updates") or {})
    if added or updated:
        _dump(path, leads)
    print(f"scout sync: picked up {added} new leads from scouting" + (f" and {updated} updates" if updated else ""))


if __name__ == "__main__":
    {"pre": pre, "post": post, "merge": merge}[sys.argv[1] if len(sys.argv) > 1 else "merge"]()
