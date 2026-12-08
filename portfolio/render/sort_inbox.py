#!/usr/bin/env python3
"""Lists everything in inbox/ and makes a contact sheet for each file, so each can be seen and sorted.

   python3 sort_inbox.py            sheets go to inbox_sheets/ (ignored by git)

For each video it prints size, duration, frame size and whether it has sound; the sheet is five frames across.
Images get a thumbnail. The sorting itself (which page, which title) is a human decision, written into make_*_page.py.
"""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
INBOX = os.path.join(HERE, "..", "..", "inbox")
OUT = os.path.join(HERE, "inbox_sheets")
VID = (".mp4", ".mov", ".webm", ".mkv", ".m4v")
IMG = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True).stdout.split()
    dur = next((float(x) for x in r if x.replace(".", "").isdigit()), 0.0)
    wh = next((x.split(",")[1:3] for x in r if x.startswith("video")), ["?", "?"])
    return dur, wh, any(x.startswith("audio") for x in r)


def sheet(path, name):
    dur, wh, audio = probe(path)
    frames = []
    for k in range(1, 6):
        f = os.path.join(OUT, f"_f{k}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(dur * k / 6), "-i", path, "-frames:v", "1", "-vf", "scale=-2:240", f])
        if os.path.exists(f):
            frames.append(Image.open(f).convert("RGB"))
    if frames:
        s = Image.new("RGB", (sum(i.width for i in frames), 240))
        x = 0
        for i in frames:
            s.paste(i, (x, 0)); x += i.width
        s.save(os.path.join(OUT, name + ".jpg"))
    return f"{dur:.0f}s {wh[0]}x{wh[1]} {'sound' if audio else 'silent'}"


def main():
    os.makedirs(OUT, exist_ok=True)
    found = 0
    for root, _, files in os.walk(INBOX):
        for fn in sorted(files):
            if fn.startswith(".") or fn.lower() == "readme.md":
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, INBOX)
            mb = os.path.getsize(p) / 1e6
            ext = os.path.splitext(fn)[1].lower()
            tag = rel.replace(os.sep, "_")
            if ext in VID:
                info = sheet(p, tag)
            elif ext in IMG:
                im = Image.open(p).convert("RGB"); im.thumbnail((900, 600)); im.save(os.path.join(OUT, tag + ".jpg"))
                info = "image"
            else:
                info = "other (model, text or archive): open it by hand"
            print(f"{rel}  {mb:.1f} MB  {info}")
            found += 1
    print(f"{found} file(s) in inbox/" if found else "inbox/ is empty")


if __name__ == "__main__":
    sys.exit(main())
