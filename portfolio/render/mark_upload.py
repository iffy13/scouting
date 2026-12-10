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
    hits = [x for x in d["items"] if a.match.lower() in x["n"].lower()]
    if not hits:
        sys.exit(f"no upload matches {a.match!r}; try --list")
    for x in hits:
        x["s2"], x["pg"], x["ti"], x["w"] = a.status, a.page, a.title, datetime.datetime.now(datetime.timezone.utc).isoformat()
        print(f"marked {x['n']} as {a.status}" + (f" on {a.page}" if a.page else ""))
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    json.dump(d, open(LOG, "w", encoding="utf-8"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
