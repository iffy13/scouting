#!/usr/bin/env python3
"""Turns an uploaded clip into a web-ready file for a page AND marks it "Added to portfolio" in the dashboard list, in one step.

   python3 add_clip.py --src /path/to/upload.mp4 --dest ../../site/ai-video/my-clip.mp4 --width 854 --crf 31 --poster-at 38 \
                       --match rdt_20261208_042933 --page ai-video --title "Dark fantasy short"

--match is part of the original upload name (as shown in the dashboard list); if the list has no row for it yet, one is created.
After this, add the clip to the page's list in its make_*_page.py (or site/work for the animation wall) and rebuild that page.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mark_upload  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--dest", required=True)
    ap.add_argument("--width", type=int, default=960); ap.add_argument("--crf", type=int, default=30)
    ap.add_argument("--poster-at", type=float, default=2.0); ap.add_argument("--crop", default="", help="ffmpeg crop filter, e.g. crop=1280:610:0:56")
    ap.add_argument("--start", type=float, default=0.0); ap.add_argument("--dur", type=float, default=0.0); ap.add_argument("--speed", type=float, default=1.0, help="time-lapse factor; drops the sound")
    ap.add_argument("--match"); ap.add_argument("--page", default=""); ap.add_argument("--title", default="")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.dest)), exist_ok=True)
    vf = ",".join(x for x in [a.crop, f"setpts=PTS/{a.speed}" if a.speed != 1 else "", f"scale='min({a.width},iw)':-2"] if x)
    cut = (["-ss", str(a.start)] if a.start else []) + (["-t", str(a.dur)] if a.dur else [])
    audio = ["-an"] if a.speed != 1 else ["-c:a", "aac", "-b:a", "72k", "-ac", "2"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *cut, "-i", a.src, "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf), "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", *audio, a.dest], check=True)
    poster = os.path.splitext(a.dest)[0] + ".jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.poster_at), "-i", a.dest, "-frames:v", "1", "-q:v", "4", poster], check=True)
    print(f"wrote {a.dest} ({os.path.getsize(a.dest) / 1e6:.1f} MB) and {os.path.basename(poster)}")
    if a.match:
        mark_upload.mark(a.match, "added", a.page, a.title, create=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
