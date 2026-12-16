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
PAGES = ["index", "games", "minecraft", "steam", "3d", "characters", "prices", "ai-video", "thumbnails", "animation", "gaming"]

BAR = '''
<aside class="contactbar wrap" aria-label="Contact">
  <span class="cb-label">Message me</span>
  <span class="cb-item" data-kind="discord"><span class="cb-k">Discord</span><code>iffy_studio</code><button class="cb-copy" type="button" aria-label="Copy Discord username">Copy</button></span>
  <span class="cb-item" data-kind="email"><span class="cb-k">Email</span><code>samuel@iffystudio.site</code><button class="cb-copy" type="button" aria-label="Copy email address">Copy</button></span>
  <span class="cb-item" data-kind="gmail" hidden><span class="cb-k">Gmail</span><code></code><button class="cb-copy" type="button" aria-label="Copy Gmail address">Copy</button></span>
</aside>
'''


TOPICS = {"index": "Game art", "games": "Roblox art", "minecraft": "Minecraft art", "steam": "Steam art or trailer", "thumbnails": "YouTube thumbnails",
          "animation": "Roblox animation", "3d": "3D renders or models", "characters": "3D characters", "prices": "A quote", "ai-video": "AI video", "gaming": "Fortnite / Valorant thumbnails"}

BRIEF_TOP = '  <a class="cb-brief btn small" data-brief data-topic="{topic}" href="mailto:samuel@iffystudio.site">Send a brief</a>\n'
BRIEF_ROW = '      <p class="brief-row"><a class="btn" data-brief data-topic="{topic}" href="mailto:samuel@iffystudio.site">Send a brief by email</a><span class="small-note">Opens your email app with the questions already filled in.</span></p>\n'
STICKY = '''
<div class="stickybar" id="stickybar" aria-label="Contact">
  <button class="sb-discord" type="button" aria-label="Copy Discord username"><span class="sb-k">Discord</span> <code>iffy_studio</code> <span class="sb-copy">Copy</span></button>
  <a class="sb-brief btn" data-brief data-topic="{topic}" href="mailto:samuel@iffystudio.site">Send a brief</a>
</div>
'''


HDR = '  <button class="btn small hdr-discord" type="button" aria-label="Copy my Discord username"><span class="hd-k">Discord</span><span class="hd-v">iffy_studio</span></button>\n'


NAV = """<nav class="nav" id="sitenav" aria-label="Portfolio sections">
    <a href="dev.html">Game dev</a>
    <details class="dd"><summary>Games</summary><div class="dd-panel">
      <a href="games.html">Roblox<small>Thumbnails, icons, key art</small></a>
      <a href="minecraft.html">Minecraft<small>Server art, thumbnails, builds</small></a>
      <a href="steam.html">Steam &amp; Unreal<small>Capsules, trailers, key art</small></a>
      <a href="gaming.html" data-needs="gaming" hidden>Fortnite &amp; Valorant<small>Thumbnails</small></a>
    </div></details>
    <details class="dd"><summary>3D</summary><div class="dd-panel">
      <a href="3d.html">Renders<small>Products, miniatures, environments</small></a>
      <a href="characters.html">Characters<small>Models, sculpts, character art</small></a>
    </div></details>
    <details class="dd"><summary>Video</summary><div class="dd-panel">
      <a href="thumbnails.html">YouTube<small>Thumbnails that get the click</small></a>
      <a href="animation.html">Animation<small>Roblox cinematics, combat, VFX</small></a>
      <a href="ai-video.html">AI Video<small>Ads, product spots, story shorts</small></a>
    </div></details>
    <a class="btn nav-cta" href="#contact">Get a quote</a>
  </nav>"""


MENU_BTN = '  <button class="menu-btn" type="button" aria-expanded="false" aria-controls="sitenav" aria-label="Open menu"><span></span><span></span><span></span></button>\n'


LINK_IN_MENU = False   # True puts a "Prices" link in the menu of every page (run contactbar.py afterwards)


def set_nav(s):
    """The site menu is defined once, here: four items (Game dev and three groups), so rebuilding any page keeps it short and the same everywhere."""
    nav = NAV.replace('    <a class="btn nav-cta"', '    <a href="prices.html">Prices</a>\n    <a class="btn nav-cta"') if LINK_IN_MENU else NAV
    new, n = re.subn(r'<nav class="nav"[^>]*>.*?</nav>', lambda m: nav, s, count=1, flags=re.S)
    if not n:
        return s
    if 'class="menu-btn"' not in new:   # the Menu button that opens the full-screen list on phones
        new = new.replace("</header>", MENU_BTN + "</header>", 1)
    return new


def ensure_nav(path):
    s = open(path, encoding="utf-8").read(); n = set_nav(s)
    if n != s:
        open(path, "w", encoding="utf-8").write(n)
    return n != s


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
    s = set_nav(s)
    if s != o:
        open(path, "w").write(s)
    return s != o


def main():
    for p in PAGES:
        path = os.path.join(SITE, p + ".html")
        print(p, "updated" if ensure(path) else "already there")
    print("dev", "menu updated" if ensure_nav(os.path.join(SITE, "dev.html")) else "menu already there")


if __name__ == "__main__":
    main()
