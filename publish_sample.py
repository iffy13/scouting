#!/usr/bin/env python3
"""Publishes an uploaded sample to the portfolio, started from the dashboard (Upload, Review and publish).

The SPEC environment variable (JSON) says what to publish and where:
  {"src": "inbox/ai-video/2026-12-16-soda-ad.mp4",   the upload in the inbox branch (parts .part001... are joined)
   "page": "ai-video.html", "section": "drinks",      where it goes; a section that doesn't exist yet is created,
   "section_title": "Book trailers", "eyebrow": "",   with this heading
   "title": "Culture Pop soda", "meta": "25 s · Concept ad", "caption": "A probiotic soda range...",
   "first": true,                                     show it first in its section
   "gallery": "roblox"}                               thumbnails: into the Roblox or Minecraft gallery (works.json) instead

Videos are made web-friendly (H.264, at most 1280 px wide, quick start) with a poster frame; images are resized to at
most 1920 px. The file goes to site/samples/ (or site/work/ for gallery thumbnails) and the entry into site/samples.json
(or site/works.json). The workflow commits it and republishes the site.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

SITE = "site"
VIDEO = (".mp4", ".mov", ".webm", ".m4v", ".mkv")
IMAGE = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def sh(*cmd, out=None):
    return subprocess.run(cmd, check=True, stdout=out or subprocess.PIPE, stderr=subprocess.PIPE).stdout


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "sample").lower()).strip("-")[:48] or "sample"


def fetch(src, dest):
    """The uploaded file from the inbox branch, joined from its parts when it was sent in pieces."""
    names = sh("git", "ls-tree", "-r", "--name-only", "origin/inbox").decode().splitlines()
    parts = sorted(n for n in names if n == src or re.fullmatch(re.escape(src) + r"\.part\d{3}", n))
    if not parts:
        sys.exit(f"not found in the inbox: {src}")
    with open(dest, "wb") as f:
        for p in parts:
            f.write(sh("git", "show", f"origin/inbox:{p}"))
    print(f"read {src} ({len(parts)} part{'s' if len(parts) > 1 else ''}, {os.path.getsize(dest) // 1024} KB)")


def duration(path):
    try:
        return float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path).decode().strip())
    except Exception:
        return 0.0


def video(src, base):
    out, poster = f"{base}.mp4", f"{base}.jpg"
    sh("ffmpeg", "-y", "-v", "error", "-i", src, "-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out)
    d = duration(out)
    sh("ffmpeg", "-y", "-v", "error", "-ss", str(min(1.0, d / 3 if d else 0)), "-i", out, "-frames:v", "1", "-q:v", "4", poster)
    return out, poster, d


def image(src, base):
    from PIL import Image
    im = Image.open(src)
    im.thumbnail((1920, 1920))
    out = f"{base}.jpg"
    im.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
    return out


def main():
    spec = json.loads(os.environ.get("SPEC") or "{}")
    src, title = spec.get("src", ""), (spec.get("title") or "").strip()
    if not src.startswith("inbox/") or not title:
        sys.exit("SPEC needs src (an inbox path) and a title")
    ext = os.path.splitext(re.sub(r"\.part\d{3}$", "", src))[1].lower()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    tmp = tempfile.mkdtemp()
    raw = os.path.join(tmp, "in" + ext)
    fetch(src, raw)
    gallery = spec.get("gallery")
    folder = os.path.join(SITE, "work" if gallery else "samples")
    os.makedirs(folder, exist_ok=True)
    base = os.path.join(folder, f"{slug(title)}-{stamp}")
    entry = {"id": f"{slug(title)}-{stamp}", "title": title[:80], "at": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    if ext in VIDEO:
        out, poster, d = video(raw, base)
        entry.update(type="video", src=os.path.relpath(out, SITE), poster=os.path.relpath(poster, SITE))
        auto_meta = f"{int(d)} s" if d < 60 else f"{int(d // 60)}:{int(d % 60):02d}"
    elif ext in IMAGE:
        out = image(raw, base)
        entry.update(type="image", src=os.path.relpath(out, SITE))
        auto_meta = ""
    else:
        sys.exit(f"{ext} files can't go on the portfolio page directly (videos and images only)")
    if gallery:   # thumbnails and short clips for the Roblox and Minecraft galleries (games.html, minecraft.html)
        works = json.load(open(os.path.join(SITE, "works.json")))
        works["work"].insert(0, {"src": entry["src"], "game": gallery, "title": title[:60], "format": spec.get("meta") or "Thumbnail",
                                 "video": entry["type"] == "video"})
        json.dump(works, open(os.path.join(SITE, "works.json"), "w"), indent=1, ensure_ascii=False)
        print(f"added to the {gallery} gallery: {title}")
    else:
        entry.update(page=spec.get("page") or "index.html", section=slug(spec.get("section") or "more-work"),
                     meta=spec.get("meta") or auto_meta, caption=(spec.get("caption") or "").strip()[:300])
        for k in ("section_title", "eyebrow"):
            if spec.get(k):
                entry[k] = str(spec[k])[:60]
        if spec.get("first"):
            entry["first"] = True
        path = os.path.join(SITE, "samples.json")
        try:
            items = json.load(open(path))
        except Exception:
            items = []
        items.append(entry)
        json.dump(items, open(path, "w"), indent=1, ensure_ascii=False)
        print(f"published on {entry['page']}#{entry['section']}: {title}")
    open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a").write(f"title={title[:80]}\nwhere={spec.get('gallery') or spec.get('page', '')}\n")
    try:
        import notify
        where = f"the {gallery.title()} gallery" if gallery else f"{entry['page'].replace('.html', '')} ({entry['section'].replace('-', ' ')})"
        notify.push("other", f"Published: {title[:60]}", f"It's on your portfolio now, in {where}.", url=f"https://portfolio.iffystudio.site/{entry.get('page', 'games.html')}")
    except Exception as e:
        print(f"notification skipped ({type(e).__name__})")


if __name__ == "__main__":
    main()
