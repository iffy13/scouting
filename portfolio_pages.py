#!/usr/bin/env python3
"""Which portfolio page, and which spot on it, matches what an outreach message offers.

A buyer who was told "I make Roblox animations" should land on the animation work, a buyer told "my team does Roblox development" on the
game development page, a 3D-model request on the 3D models. Every place that writes "My work: <link>" asks this module, so the message and
the page it points to always agree.

    from portfolio_pages import page_for, url
    page, anchor = page_for(niche="roblox", post_type="ANIM")        # ("animation.html", "showcase")
    link = url("portfolio.iffystudio.site", page, anchor, ref="abc")  # portfolio.iffystudio.site/animation.html?r=abc#showcase

python3 portfolio_pages.py --selftest   checks the rules and that every anchor exists on its page.
"""
import os
import re
import sys

GAMING = ("fortnite", "valorant", "gaming")
# AI video: the section of ai-video.html closest to what each kind of business sells
AIV_SECTION = {"drinks": "drinks", "food": "drinks", "restaurant": "drinks", "holiday shop": "drinks",
               "tech": "spots", "product launch": "spots", "app": "spots", "software": "spots",
               "music": "vertical", "book": "stories", "channel": "cinematic", "event": "cinematic", "hotel": "cinematic"}
# Small creators who post very regularly and make game videos get the animation pitch (intros, VS intros, short clips)
ANIM_CREATOR_NICHES = ("gaming", "roblox", "minecraft", "fortnite", "valorant")


def page_for(niche="roblox", post_type=None, kind=None, source=None, gaming_ready=False, category=""):
    """Returns (page, anchor). niche = the game or topic, post_type = what a forum poster asked for, kind = the lead type, source = where it was found,
    category = the kind of business (AI video leads)."""
    niche = (niche or "roblox").lower()
    # the line of work decides first: AI video, VTubers and characters, 3D products and minis, then development
    if niche == "aivideo":
        return "ai-video.html", AIV_SECTION.get(category or "", "ugc")
    if source == "youtube_daily" and niche in ANIM_CREATOR_NICHES:
        return "animation.html", "videos"
    if niche in ("vtuber", "characters"):
        return "characters.html", "models"
    if niche in ("minis", "product"):
        return "3d.html", niche
    # what was asked for beats the game it is about
    if post_type in ("DEV", "BUILD") or kind in ("STUDIO", "AGENCY") or niche in ("fivem", "uefn", "discord") or source == "mc_server_list":
        return "dev.html", "games"
    if post_type == "MODEL" or kind == "THREED":
        return "characters.html", "models"
    if source == "steam" or niche == "unreal":
        return "steam.html", "trailers"
    if post_type in ("ANIM", "VIDEO"):
        return "animation.html", "showcase"
    if kind in ("UGC", "EDU"):
        return "animation.html", "videos"
    if niche in GAMING:
        return ("gaming.html", "") if gaming_ready else ("thumbnails.html", "work")
    if niche == "minecraft":
        return "minecraft.html", "work"
    if niche == "roblox":
        return "games.html", "work"
    return "thumbnails.html", "work"


# What an email offers, read from its own words, and the page that proves it. Checked on every email before it goes out.
OFFER_PAGES = [
    (r"\bAI (video|videos|promo|promos|explainer|music videos?|book trailers?|property videos?|video ads?)\b|UGC-style|creator-style|creator ads", ("ai-video.html", "")),
    (r"\bV-?Tuber|VRChat|\bavatars?\b|VSeeFace|VTube Studio", ("characters.html", "models")),
    (r"\b3D characters?\b|game-ready 3D|characters?, (modelled|modeled)", ("characters.html", "models")),
    (r"\b(3D )?product renders?\b|product animations?", ("3d.html", "product")),
    (r"\bminiatures?\b|\bSTLs?\b", ("3d.html", "minis")),
    (r"\bLuau\b|\bscripting\b|game systems|game development|Roblox development|FiveM|UEFN|Discord bots?|\bplugins?\b|outside dev team|dev team", ("dev.html", "games")),
    (r"\bcapsule art\b|\bkey art\b|Steam capsule|game trailers?\b", ("steam.html", "trailers")),
    (r"animated intros?, VS intros?|animated clips for gaming", ("animation.html", "videos")),
]


def offer_page(text):
    """(page, anchor) that the email's own words call for, or None when they don't clearly name a line of work."""
    hits = [(m.start(), page) for pat, page in OFFER_PAGES for m in [re.search(pat, text or "", re.I)] if m]
    return min(hits)[1] if hits else None   # what the email offers first is what it is about


def url(base, page, anchor="", ref=""):
    base = base.rstrip("/")
    base = base if base.startswith("http") else "https://" + base   # with https:// every email app makes the link clickable
    return base + "/" + page + (f"?r={ref}" if ref else "") + (f"#{anchor}" if anchor else "")


def _selftest():
    cases = [
        (dict(niche="roblox", post_type="ANIM"), ("animation.html", "showcase")),
        (dict(niche="roblox", post_type="VIDEO"), ("animation.html", "showcase")),
        (dict(niche="roblox", post_type="THUMB"), ("games.html", "work")),
        (dict(niche="minecraft", post_type="THUMB"), ("minecraft.html", "work")),
        (dict(niche="roblox", post_type="LAUNCH"), ("games.html", "work")),
        (dict(niche="roblox", post_type="BUILD"), ("dev.html", "games")),
        (dict(niche="roblox", post_type="DEV"), ("dev.html", "games")),
        (dict(niche="roblox", post_type="MODEL"), ("characters.html", "models")),
        (dict(niche="aivideo", kind="THREED", source="3d_aivideo"), ("ai-video.html", "ugc")),
        (dict(niche="aivideo", category="drinks"), ("ai-video.html", "drinks")),
        (dict(niche="aivideo", category="music"), ("ai-video.html", "vertical")),
        (dict(niche="aivideo", category="book"), ("ai-video.html", "stories")),
        (dict(niche="aivideo", category="channel", source="youtube_daily"), ("ai-video.html", "cinematic")),
        (dict(niche="aivideo", category="tech"), ("ai-video.html", "spots")),
        (dict(niche="gaming", source="youtube_daily"), ("animation.html", "videos")),
        (dict(niche="roblox", source="youtube_daily"), ("animation.html", "videos")),
        (dict(niche="characters", kind="THREED"), ("characters.html", "models")),
        (dict(niche="vtuber", post_type="DEV"), ("characters.html", "models")),
        (dict(niche="roblox", kind="STUDIO"), ("dev.html", "games")),
        (dict(niche="roblox", kind="AGENCY"), ("dev.html", "games")),
        (dict(niche="fivem"), ("dev.html", "games")),
        (dict(niche="minecraft", source="mc_server_list"), ("dev.html", "games")),
        (dict(niche="vtuber", kind="THREED"), ("characters.html", "models")),
        (dict(niche="minis"), ("3d.html", "minis")),
        (dict(niche="product"), ("3d.html", "product")),
        (dict(niche="unreal"), ("steam.html", "trailers")),
        (dict(niche="roblox", source="steam"), ("steam.html", "trailers")),
        (dict(niche="aivideo"), ("ai-video.html", "ugc")),
        (dict(niche="roblox", kind="UGC"), ("animation.html", "videos")),
        (dict(niche="roblox", kind="EDU"), ("animation.html", "videos")),
        (dict(niche="fortnite", gaming_ready=True), ("gaming.html", "")),
        (dict(niche="fortnite"), ("thumbnails.html", "work")),
        (dict(niche="roblox"), ("games.html", "work")),
        (dict(niche="somethingnew"), ("thumbnails.html", "work")),
    ]
    for kw, want in cases:
        got = page_for(**kw)
        assert got == want, f"{kw}: wanted {want}, got {got}"
    assert url("x.site", "dev.html", "games", "abc") == "https://x.site/dev.html?r=abc#games"
    # every anchor must exist on its page, or the link would land at the top of the page for nothing
    site = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
    seen = {}
    for _, (page, anchor) in cases:
        if not anchor or not os.path.exists(os.path.join(site, page)):
            continue
        html = seen.setdefault(page, open(os.path.join(site, page), encoding="utf-8").read())
        assert re.search(r'id="%s"' % re.escape(anchor), html), f"{page} has no #{anchor}"
    print(f"portfolio_pages selftest ok ({len(cases)} rules, anchors checked on {len(seen)} pages)")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        print(__doc__)
