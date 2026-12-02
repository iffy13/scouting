#!/usr/bin/env python3
"""Compresses full Steam trailers for the web and registers them in site/steam/trailers/trailers.json.

   python3 add_trailers.py <video> <slug> "<title>" "<caption>" [<video> <slug> "<title>" "<caption>" ...]

For each video: 720p H.264 (crf 27) with AAC 128k audio and the moov atom up front, a poster frame, and an entry in
trailers.json. Re-running with the same slug replaces that entry. Then run make_steam_page.py to rebuild steam.html.
Edit titles and captions in trailers.json at any time; make_steam_page.py reads them.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "..", "..", "site", "steam", "trailers")
META = os.path.join(DIR, "trailers.json")


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def main(args):
    if len(args) < 4 or len(args) % 4:
        sys.exit(__doc__)
    os.makedirs(DIR, exist_ok=True)
    try:
        items = json.load(open(META))
    except Exception:
        items = []
    for i in range(0, len(args), 4):
        src, slug, title, caption = args[i:i + 4]
        mp4, jpg = os.path.join(DIR, slug + ".mp4"), os.path.join(DIR, slug + ".jpg")
        secs = probe(src)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", "scale=-2:720", "-c:v", "libx264", "-crf", "27", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", mp4], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(min(3.0, secs / 4)), "-i", mp4, "-frames:v", "1", "-q:v", "3", jpg], check=True)
        entry = {"slug": slug, "title": title, "caption": caption, "seconds": round(secs), "mp4": f"steam/trailers/{slug}.mp4", "poster": f"steam/trailers/{slug}.jpg"}
        items = [e for e in items if e["slug"] != slug] + [entry]
        print(f"{slug}: {os.path.getsize(src) // 1024} KB -> {os.path.getsize(mp4) // 1024} KB, {round(secs)} s")
    json.dump(items, open(META, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
