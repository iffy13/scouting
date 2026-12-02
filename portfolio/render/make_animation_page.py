#!/usr/bin/env python3
"""Rebuilds the ranked animation showcase on site/animation.html from site/animation/animations.json.

   python3 make_animation_page.py

The block sits between <!-- showcase:start --> and <!-- showcase:end -->, above the older loops and VFX demos.
Order in animations.json is the order on the page, best first. The first showcase clip is shown full width.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "..", "site")
PAGE = os.path.join(SITE, "animation.html")
START, END = "<!-- showcase:start -->", "<!-- showcase:end -->"

OLD_NOTE = ("The loops above are three to six seconds. The longer clips below are VFX and combat rig tests on a plain stage, not finished cutscenes with real camera work. "
            "A full 35 to 50 second Short with direction and editing is longer and harder than anything in this portfolio. "
            "If that's what you need, I'll animate the first 5 to 10 seconds free from your script or reference, before you commit to the rest.")
NEW_NOTE = ("The loops above are three to six seconds, and the VFX and combat clips below them are tests on a plain stage, not finished cutscenes. "
            "The showcase at the top of the page is the longer work. If you need a full piece, I'll animate the first 5 to 10 seconds free from your script or reference, before you commit to the rest.")


def fmt(s):
    return f"{s // 60}:{s % 60:02d}"


def card(c, featured=False):
    v = c.get("vertical")
    style = ' style="grid-column:1/-1"' if featured else (' style="justify-self:center;width:min(100%,340px)"' if v else "")
    vstyle = ' style="aspect-ratio:9/16;width:100%;max-height:70vh;object-fit:contain"' if v else ""
    sound = "sound" if c.get("audio") else "no sound"
    return (f'<figure class="vidcard"{style}><video src="{c["mp4"]}" poster="{c["poster"]}" controls playsinline preload="none"{vstyle} aria-label="Animation: {c["title"]}"></video>'
            f'<div class="meta"><b>{c["title"]}</b><span>{fmt(c["seconds"])} &middot; {sound}</span></div><p class="cap">{c["caption"]}</p></figure>')


def block():
    items = json.load(open(os.path.join(SITE, "animation", "animations.json")))
    show = [c for c in items if c["group"] == "showcase"]
    proc = [c for c in items if c["group"] == "process"]
    out = [START, '  <section id="showcase" aria-labelledby="showcase-h">', '    <p class="eyebrow">Showcase</p>',
           '    <h2 id="showcase-h">Combat, cinematics and rigs</h2>',
           '    <p class="lede" style="margin-top:12px">Longer pieces made in Roblox. Press play, most have sound.</p>',
           '    <div class="videos" style="margin-top:26px">']
    out += ["      " + card(c, i == 0) for i, c in enumerate(show)]
    out.append("    </div>")
    if proc:
        out += ['    <h2 id="process-h" style="margin-top:44px">Process and rig tests</h2>',
                '    <p class="lede" style="margin-top:12px">How the characters are rigged and keyed, for buyers who want to see the work behind the clips.</p>',
                '    <div class="videos" style="margin-top:26px;align-items:start">']
        out += ["      " + card(c) for c in proc]
        out.append("    </div>")
    out += ["  </section>", END]
    return "\n".join(out)


def main():
    s = open(PAGE).read()
    b = block()
    if START in s:
        a, e = s.index(START), s.index(END) + len(END)
        s = s[:a] + b + s[e:]
    else:
        anchor = '  <section id="videos" aria-labelledby="vid-h">'
        assert s.count(anchor) == 1, "anchor not found"
        s = s.replace(anchor, b + "\n\n" + anchor)
    if OLD_NOTE in s:
        s = s.replace(OLD_NOTE, NEW_NOTE)
    s = s.replace("<span>demos to 38s</span>", "<span>pieces to 1:49</span>")
    s = s.replace('<a class="btn" href="#videos">Watch the loops</a>', '<a class="btn" href="#showcase">Watch the showcase</a>')
    open(PAGE, "w").write(s)
    print("showcase block written")


if __name__ == "__main__":
    main()
