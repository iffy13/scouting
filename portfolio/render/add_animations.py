#!/usr/bin/env python3
"""Adds animation clips to the Animation page, best first.

   python3 add_animations.py <video> <slug> "<title>" "<caption>" <group> [<video> ...]      (5 values per clip)

group is  showcase  (finished in-engine pieces)  or  process  (rig and editor captures).
The order you pass is the order on the page, best first; clips already listed keep their place unless the slug repeats.
Each clip is compressed to web size (H.264 crf 27, AAC 128k, faststart), gets a poster frame (default: 40% in,
or  slug@seconds  to pick the frame), and is registered in site/animation/animations.json.
Then run  python3 make_animation_page.py  to rebuild the showcase block on site/animation.html.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "..", "..", "site", "animation")
META = os.path.join(DIR, "animations.json")


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", path], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    return float(j["format"]["duration"]), j["streams"][0]["width"], j["streams"][0]["height"]


def has_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return "audio" in out


def main(args):
    if len(args) < 5 or len(args) % 5:
        sys.exit(__doc__)
    os.makedirs(DIR, exist_ok=True)
    try:
        items = json.load(open(META))
    except Exception:
        items = []
    new = []
    for i in range(0, len(args), 5):
        src, slug_at, title, caption, group = args[i:i + 5]
        slug, _, at = slug_at.partition("@")
        mp4, jpg = os.path.join(DIR, slug + ".mp4"), os.path.join(DIR, slug + ".jpg")
        secs, w, h = probe(src)
        vertical = h > w
        scale = "scale=-2:'min(960,ih)'" if vertical else "scale=-2:'min(720,ih)'"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", scale, "-c:v", "libx264", "-crf", "27", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", mp4], check=True)
        pt = float(at) if at else secs * 0.4
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(pt), "-i", mp4, "-frames:v", "1", "-q:v", "3", jpg], check=True)
        new.append({"slug": slug, "title": title, "caption": caption, "group": group, "seconds": round(secs), "vertical": vertical, "audio": has_audio(src),
                    "mp4": f"animation/{slug}.mp4", "poster": f"animation/{slug}.jpg"})
        print(f"{slug}: {os.path.getsize(src) // 1024} KB -> {os.path.getsize(mp4) // 1024} KB, {round(secs)} s, {w}x{h}, audio={new[-1]['audio']}")
    slugs = {n["slug"] for n in new}
    json.dump(new + [e for e in items if e["slug"] not in slugs], open(META, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
