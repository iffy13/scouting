#!/usr/bin/env python3
"""Records what happened to an uploaded file, so the dashboard list shows it: Working, Added to portfolio (page, title, link) or Skipped.

   python3 mark_upload.py --match culturepop --status added --page ai-video --title "Culture Pop soda ad"
   python3 mark_upload.py --match RDT_20261209_232318 --status working
   python3 mark_upload.py --list

--match is part of the original file name (case-insensitive). The dashboard's list reads inbox-log/uploads.json, the same file you edit from
your phone (tap a status pill), so what Claude marks and what you mark show up together. Claude runs this after it puts a clip on a page.
Pages: ai-video, 3d, interior, roblox-animation, roblox-dev, thumbnails, roblox, minecraft, steam, other.
"""
import argparse
import datetime
import json
import os
import sys

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "inbox-log", "uploads.json")


def load():
    if not os.path.exists(LOG):
        return {"items": []}
    return json.load(open(LOG, encoding="utf-8"))


def mark(match, status, page="", title="", create=False):
    """Set the status of every upload whose original name contains `match`; with create=True, add a row if none exists."""
    d = load()
    hits = [x for x in d["items"] if match.lower() in x["n"].lower()]
    if not hits and create:
        n = match if "." in match else match + ".mp4"
        row = {"n": n, "s": 0, "d": None, "c": "", "st": "inbox/" + datetime.date.today().isoformat() + "-" + n.lower(), "note": ""}
        d["items"].append(row); hits = [row]
    if not hits:
        sys.exit(f"no upload matches {match!r}; try --list")
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for x in hits:
        x["s2"], x["pg"], x["ti"], x["w"] = status, page, title, now
        print(f"marked {x['n']} as {status}" + (f" on {page}" if page else ""))
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    json.dump(d, open(LOG, "w", encoding="utf-8"), indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--match"); ap.add_argument("--status", choices=["waiting", "working", "added", "skipped"])
    ap.add_argument("--page", default=""); ap.add_argument("--title", default=""); ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    d = load()
    if a.list or not a.match:
        for x in d["items"]:
            print(f"{(x.get('s2') or 'unmarked'):9} {x['n'][:44]:44} {x.get('pg', '')} {x.get('ti', '')}")
        return 0
    if not a.status:
        sys.exit("--status is required with --match")
    mark(a.match, a.status, a.page, a.title)
    return 0


if __name__ == "__main__":
    sys.exit(main())
