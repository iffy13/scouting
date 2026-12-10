#!/usr/bin/env python3
"""Puts the contact bar (Discord and email, with copy buttons) right under the header of every portfolio page.

   python3 contactbar.py

The values come from site/config.js (discord, email, gmail), so changing a handle there changes every page.
The text in the HTML below is only the fallback shown if scripts are off. An item with no value is hidden,
so leave gmail empty until there is an address to show. Safe to run again.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
PAGES = ["index", "games", "minecraft", "steam", "3d", "characters", "ai-video", "thumbnails", "animation", "gaming"]

BAR = '''
<aside class="contactbar wrap" aria-label="Contact">
  <span class="cb-label">Message me</span>
  <span class="cb-item" data-kind="discord"><span class="cb-k">Discord</span><code>iffy_studio</code><button class="cb-copy" type="button" aria-label="Copy Discord username">Copy</button></span>
  <span class="cb-item" data-kind="email"><span class="cb-k">Email</span><code>samuel@iffystudio.site</code><button class="cb-copy" type="button" aria-label="Copy email address">Copy</button></span>
  <span class="cb-item" data-kind="gmail" hidden><span class="cb-k">Gmail</span><code></code><button class="cb-copy" type="button" aria-label="Copy Gmail address">Copy</button></span>
</aside>
'''


TOPICS = {"index": "Game art", "games": "Roblox art", "minecraft": "Minecraft art", "steam": "Steam art or trailer", "thumbnails": "YouTube thumbnails",
          "animation": "Roblox animation", "3d": "3D renders or models", "characters": "3D characters", "ai-video": "AI video", "gaming": "Fortnite / Valorant thumbnails"}

BRIEF_TOP = '  <a class="cb-brief btn small" data-brief data-topic="{topic}" href="mailto:samuel@iffystudio.site">Send a brief</a>\n'
BRIEF_ROW = '      <p class="brief-row"><a class="btn" data-brief data-topic="{topic}" href="mailto:samuel@iffystudio.site">Send a brief by email</a><span class="small-note">Opens your email app with the questions already filled in.</span></p>\n'
STICKY = '''
<div class="stickybar" id="stickybar" aria-label="Contact">
  <button class="sb-discord" type="button" aria-label="Copy Discord username"><span class="sb-k">Discord</span> <code>iffy_studio</code> <span class="sb-copy">Copy</span></button>
  <a class="sb-brief btn" data-brief data-topic="{topic}" href="mailto:samuel@iffystudio.site">Send a brief</a>
</div>
'''


HDR = '  <button class="btn small hdr-discord" type="button" aria-label="Copy my Discord username"><span class="hd-k">Discord</span><span class="hd-v">iffy_studio</span></button>\n'


def ensure(path):
    """Add whatever is missing: contact bar, brief buttons, sticky phone bar. Safe to run again."""
    page = os.path.basename(path)[:-5]
    topic = TOPICS.get(page, "Game art")
    s = open(path).read()
    o = s
    if 'class="contactbar' not in s:
        assert s.count("</header>") == 1, f"expected one header in {path}"
        s = s.replace("</header>", "</header>" + BAR, 1)
    if "cb-brief" not in s:
        s = s.replace("</aside>", BRIEF_TOP.format(topic=topic) + "</aside>", 1)
    if "brief-row" not in s and '<p class="small-note" id="copyNote"' in s:
        s = s.replace('      <p class="small-note" id="copyNote"', BRIEF_ROW.format(topic=topic) + '      <p class="small-note" id="copyNote"', 1)
    if "stickybar" not in s:
        assert s.count("</body>") == 1
        s = s.replace("</body>", STICKY.format(topic=topic) + "</body>", 1)
    if "hdr-discord" not in s:   # Discord button in the header, next to the main call to action
        m = re.search(r'^[ \t]*<a class="btn small" href="#contact">', s, flags=re.M)
        assert m, f"no header call to action in {path}"
        s = s[:m.start()] + HDR + s[m.start():]
    nav3 = '    <a href="3d.html">3D</a>\n'
    navc = '    <a href="characters.html">Characters</a>\n'
    navai = '    <a href="ai-video.html">AI Video</a>\n'
    if nav3 in s and 'href="characters.html"' not in s:   # keeps the Characters link right after 3D when a page is rebuilt from its template
        s = s.replace(nav3, nav3 + navc, 1)
    if nav3 in s and 'href="ai-video.html"' not in s:   # keeps the AI Video link after 3D and Characters
        anchor = nav3 + navc if navc in s else nav3
        s = s.replace(anchor, anchor + navai, 1)
    if navai in s and navc in s and s.index(navai) < s.index(navc):   # put Characters before AI Video on pages that already have both the other way round
        s = s.replace(navc, "", 1).replace(nav3, nav3 + navc, 1)
    navopen = '<nav class="nav" aria-label="Portfolio sections">\n'
    if navopen in s and 'href="dev.html">Game dev' not in s:   # keeps the Game dev link (first in the nav) when a page is rebuilt from its template
        s = s.replace(navopen, navopen + '    <a href="dev.html">Game dev</a>\n', 1)
    if s != o:
        open(path, "w").write(s)
    return s != o


def main():
    for p in PAGES:
        path = os.path.join(SITE, p + ".html")
        print(p, "updated" if ensure(path) else "already there")


if __name__ == "__main__":
    main()
