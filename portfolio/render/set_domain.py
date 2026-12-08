#!/usr/bin/env python3
"""Moves the whole project from iffy13.github.io/scouting to a custom domain, in one step.

   python3 set_domain.py --check portfolio.iffystudio.site     is the DNS record live, and does GitHub answer on it?
   python3 set_domain.py portfolio.iffystudio.site             swap every link, write site/CNAME
   python3 set_domain.py --undo portfolio.iffystudio.site      swap back to github.io/scouting and remove site/CNAME

Run the swap ONLY after --check passes. Once the domain is set in the repo's Pages settings, GitHub redirects the old address to it,
so a domain with no DNS record takes the site offline.
What it changes: canonical and link-preview URLs in site/*.html and the page generators, the outreach and scout default links
(they still honour a PORTFOLIO_URL variable), the README and the workflow comment.
"""
import os
import socket
import ssl
import sys
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OLD = "iffy13.github.io/scouting"
FILES = ["site/README.md", ".github/workflows/portfolio_site.yml", "roblox_outreach.py", "roblox_scout.py", "chat_leads.py",
         "portfolio/render/make_previews.py", "portfolio/render/make_3d_page.py", "portfolio/render/make_ai_video_page.py",
         "portfolio/render/make_steam_page.py"]


def targets():
    out = [os.path.join(ROOT, f) for f in FILES]
    site = os.path.join(ROOT, "site")
    out += [os.path.join(site, f) for f in sorted(os.listdir(site)) if f.endswith(".html")]
    return [p for p in out if os.path.exists(p)]


def swap(a, b):
    n = 0
    for p in targets():
        s = open(p, encoding="utf-8").read()
        if a in s:
            open(p, "w", encoding="utf-8").write(s.replace(a, b))
            n += 1
            print("  updated", os.path.relpath(p, ROOT))
    return n


def check(domain):
    try:
        ip = socket.gethostbyname(domain)
        print(f"DNS ok: {domain} -> {ip}")
    except OSError as e:
        print(f"DNS not live yet for {domain}: {e}")
        return False
    try:
        r = urllib.request.urlopen(f"https://{domain}/", timeout=15, context=ssl.create_default_context())
        print("HTTPS answers:", r.status)
        return True
    except Exception as e:
        print("DNS is set but HTTPS is not ready yet (GitHub can take up to an hour to issue the certificate):", e)
        return False


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "--check":
        return 0 if check(a[1]) else 1
    if len(a) == 2 and a[0] == "--undo":
        n = swap(a[1], OLD)
        c = os.path.join(ROOT, "site", "CNAME")
        if os.path.exists(c):
            os.remove(c)
        print(f"{n} file(s) swapped back")
        return 0
    if len(a) == 1 and not a[0].startswith("-"):
        d = a[0].lower().strip("/")
        n = swap(OLD, d)
        open(os.path.join(ROOT, "site", "CNAME"), "w").write(d + "\n")
        print(f"{n} file(s) now point to {d}; wrote site/CNAME")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
