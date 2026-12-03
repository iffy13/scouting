#!/usr/bin/env python3
"""Puts the contact bar (Discord and email, with copy buttons) right under the header of every portfolio page.

   python3 contactbar.py

The values come from site/config.js (discord, email, gmail), so changing a handle there changes every page.
The text in the HTML below is only the fallback shown if scripts are off. An item with no value is hidden,
so leave gmail empty until there is an address to show. Safe to run again.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
PAGES = ["index", "games", "minecraft", "steam", "thumbnails", "animation", "gaming"]

BAR = '''
<aside class="contactbar wrap" aria-label="Contact">
  <span class="cb-label">Message me</span>
  <span class="cb-item" data-kind="discord"><span class="cb-k">Discord</span><code>iffy_studio</code><button class="cb-copy" type="button" aria-label="Copy Discord username">Copy</button></span>
  <span class="cb-item" data-kind="email"><span class="cb-k">Email</span><code>samuel@iffystudio.site</code><button class="cb-copy" type="button" aria-label="Copy email address">Copy</button></span>
  <span class="cb-item" data-kind="gmail" hidden><span class="cb-k">Gmail</span><code></code><button class="cb-copy" type="button" aria-label="Copy Gmail address">Copy</button></span>
</aside>
'''


def ensure(path):
    s = open(path).read()
    if 'class="contactbar' in s:
        return False
    assert s.count("</header>") == 1, f"expected one header in {path}"
    open(path, "w").write(s.replace("</header>", "</header>" + BAR, 1))
    return True


def main():
    for p in PAGES:
        path = os.path.join(SITE, p + ".html")
        print(p, "added" if ensure(path) else "already there")


if __name__ == "__main__":
    main()
