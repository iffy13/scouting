#!/usr/bin/env python3
"""Roblox outreach: emails the leads found by roblox_scout.py, from one of your connected mailboxes.

What it does each run:
  1. Checks the threads of everyone already emailed. A reply stops all further email to that person and is sent to
     your Telegram. A bounce marks the address dead.
  2. Sends ONE follow up, in the same thread, to people who did not answer the first email after FOLLOWUP_DAYS.
  3. Sends first emails to new leads, up to the daily cap, with a random 4 to 9 minute gap between emails.
  4. Tells you on Telegram what was sent.

Deliverability rules built in (they are why it is plain and short on purpose):
  plain text only, no links, no images, no tracking, no attachments, no sales words, 50 to 110 words, a real
  question at the end, a different subject and wording for every lead, a low daily volume, human gaps, one follow up
  at most, and a plain opt out sentence. Nobody is emailed twice from the start.

Needs: the mailbox secrets the old autopilot used (MAILBOX_MAP_JSON plus ACCOUNT_*_JSON tokens and/or
SMTP_ACCOUNTS_JSON), SENDER_NAME, TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
Optional: ROBLOX_MAILBOX (which address sends; default the 3D rendering mailbox), ROBLOX_DAILY_CAP (default 100),
ROBLOX_PER_RUN (default 10), POSTAL_ADDRESS (added under the opt out line, needed for US commercial email law).

Run:  python roblox_outreach.py             normal run
      python roblox_outreach.py --dry       show what would be sent, send nothing, save nothing
      python roblox_outreach.py --preview N print N sample emails from the saved leads (no sending)
      python roblox_outreach.py --selftest  check the email writer, no network
"""
import hashlib
import digest
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone

STATE_DIR = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
SENDER_NAME = os.getenv("SENDER_NAME", "").strip() or "Samuel"
FIRST_NAME = SENDER_NAME.split()[0]
# Off by default (your choice): a street address under the email reads like a mailing list and pushes it into Promotions.
# Set ADD_POSTAL_ADDRESS=1 to put it back (US anti-spam law asks commercial email to carry one).
POSTAL_ADDRESS = os.getenv("POSTAL_ADDRESS", "").strip() if os.getenv("ADD_POSTAL_ADDRESS", "0") == "1" else ""
DAILY_CAP = int(os.getenv("ROBLOX_DAILY_CAP", "100") or 100)
PER_RUN = int(os.getenv("ROBLOX_PER_RUN", "10") or 10)
SEND_FROM_HOUR = int(os.getenv("ROBLOX_SEND_FROM_HOUR", "6") or 6)     # UTC: no first emails at night in the countries we write to
SEND_TO_HOUR = int(os.getenv("ROBLOX_SEND_TO_HOUR", "22") or 22)
RAMP_START = os.getenv("ROBLOX_RAMP_START", "2026-12-03")   # the day the cap started rising from 50 towards DAILY_CAP


def todays_cap():
    """Raises the daily limit slowly (50, then +5 a day) so a mailbox that sent 50 a day is not suddenly sending 70."""
    try:
        if datetime.now(timezone.utc).date() >= datetime.fromisoformat(os.getenv("ROBLOX_FULL_CAP_FROM", "2026-12-07")).date():
            return DAILY_CAP   # you asked for the full cap from Dec 7
        days = (datetime.now(timezone.utc).date() - datetime.fromisoformat(RAMP_START).date()).days
    except Exception:
        return DAILY_CAP
    return max(1, min(DAILY_CAP, 50 + 5 * max(0, days)))


MIN_GAP = float(os.getenv("ROBLOX_MIN_GAP", "3") or 3)
MAX_GAP = float(os.getenv("ROBLOX_MAX_GAP", "7") or 7)
FOLLOWUP_DAYS = int(os.getenv("ROBLOX_FOLLOWUP_DAYS", "4") or 4)
YT_SHARE = float(os.getenv("YT_SHARE", "0") or 0)   # at most this share of each day's first emails goes to YouTubers (thumbnail pitch)
MAX_SUBS = int(os.getenv("YT_MAX_SUBS", "10000") or 10000)
# Share of the daily sends per game, adults first. Set NICHE_SHARES like "unreal:35,minecraft:30,roblox:9,fortnite:6,valorant:5,minis:6,product:6,vtuber:3".
NICHE_SHARES = {k.strip(): float(v) / 100 for k, v in (p.split(":") for p in
                (os.getenv("NICHE_SHARES") or "unreal:16,vtuber:16,characters:14,minis:12,product:8,roblox:10,minecraft:8,fivem:6,uefn:5,discord:3,aivideo:6,fortnite:2,valorant:2").split(",") if ":" in p)}
FILTER_VERSION = "2026-11-29-verify"  # bump when the lead checks change; the bounce count then starts fresh
BOUNCE_LIMIT = float(os.getenv("ROBLOX_BOUNCE_LIMIT", "0.08") or 0.08)
PAUSED = os.getenv("ROBLOX_OUTREACH_PAUSED", "").lower() in ("1", "true", "yes")
FORGE_URL = os.getenv("FORGE_URL", "https://claude.ai/artifact/FAULCnxRfbjwF5EuuNBo9g")
TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = os.getenv("TELEGRAM_CHAT_ID", "")
ARGS = sys.argv[1:]
DRY = "--dry" in ARGS or os.getenv("DRY_RUN", "").lower() in ("1", "true", "yes")

# =========================================================================== the writer
GENERIC_NAMES = re.compile(r"^(home|homepage|home page|contact( us| me)?|get in touch|about( us| me)?|welcome|index|untitled|official site|"
                           r"linktree|beacons|carrd|roblox|games?|studio|press kit|presskit|privacy( policy| notice)?|cookie policy|"
                           r"terms( of (service|use)| (and|&) conditions)?|refund policy|return policy|returns|shipping( policy| info)?|"
                           r"faqs?|blog|news|shop( all)?|store|all products|products|collections?|catalog(ue)?|new arrivals|sale|"
                           r"cart|checkout|log ?in|sign ?in|account|my account|our story|services|menu|events?|team|careers|"
                           r"page not found|404|not found|search|gallery|portfolio|book now|order online|legal( notice| information)?|imprint|impressum|"
                           r"disclaimer|accessibility( statement)?|sitemap|contact information|contact details|contact form|"
                           r"customer (service|care)|help( center)?|support|wholesale|press|media|newsletter|subscribe|thank you)$", re.I)


def site_name(lead):
    """For 3D and AI video emails: the business name, or when the page gave none, its web address as written
    ("marksfurnituredirect.com" reads like a person typed it; "Marksfurnituredirect" reads like a mail merge)."""
    name = (lead.get("channel") or "").strip()
    name = re.split(r"\s+[|\-–—:]\s+", name)[0].strip(" .,'\"")
    host = re.sub(r"^(https?://)?(www\.)?", "", (lead.get("channel_id") or lead.get("url") or "").lower()).split("/")[0]
    squashed = " " not in name and len(name) >= 10 and name.lower() == host.split(".")[0].replace("-", "")
    if name and not squashed and not GENERIC_NAMES.match(name) and 2 <= len(name) <= 40 and not LIST_PAGE.search(name):
        return name, False
    return (host, True) if "." in host else ("", True)


def clean_name(lead):
    name = (lead.get("channel") or "").strip()
    name = re.split(r"\s+[|\-–—:]\s+", name)[0].strip(" .,'\"")
    name = re.sub(r"\s*(\(@[\w.]+\)|on (linktree|beacons|carrd)|\| linktree|- youtube)$", "", name, flags=re.I).strip()
    name = re.sub(r"^@", "", name)
    if not name or GENERIC_NAMES.match(name) or len(name) > 40 or len(name) < 2:
        host = (lead.get("channel_id") or "").lower()
        host = re.sub(r"^(www\.|@)", "", host).split("/")[-1]
        root = host.split(".")[0] if "." in host else host
        name = root.replace("-", " ").replace("_", " ").title() if root and len(root) > 2 else ""
    return name


def niche_of(lead):
    return lead.get("niche") or "roblox"


def kind_of(lead):
    src = lead.get("source", "")
    if src == "seed_muse":
        # Muse quality-batch leads route by niche, never the default CREATOR pitch:
        # characters/model/AI-video/3D niches get compose_3d, unreal the gamedev
        # trailer pitch, gaming/minecraft creators the YouTube pitch, roblox the
        # Roblox creator pitch.
        niche = lead.get("niche") or ""
        if niche in ("vtuber", "characters", "aivideo", "product", "minis"):
            return "THREED"
        if niche == "unreal":
            return "GAMEDEV"
        if niche in ("gaming", "minecraft"):
            return "YT"
        return "CREATOR"
    if src.startswith("3d_") or (src.startswith("youtube") and lead.get("niche") in ("vtuber", "aivideo")):
        return "THREED"   # VTubers get the 3D model pitch, faceless and story channels the AI video pitch
    if src in ("steam", "kickstarter", "roblox_game") or (src.startswith("youtube") and lead.get("niche") == "unreal"):
        return "GAMEDEV"
    if src.startswith("youtube"):
        return "YT"
    if src == "forum":
        return "FORUM"
    return {"web_studio": "STUDIO", "web_agency": "AGENCY", "web_ugc": "UGC", "web_edu": "EDU",
            "web_server": "SERVER"}.get(src, "CREATOR")


# Each list is a pool. Every lead gets its own pick from each pool, so the emails differ in subject, opening,
# middle, question and sign off. Wording is plain and honest: only things that are true for every lead.
SUBJECTS = {
    "STUDIO": ["{name}", "question about {name}", "dev help at {name}?", "extra developers for {name}?",
               "quick question", "for the {name} team", "next update at {name}"],
    "AGENCY": ["roblox development help", "quick question", "extra hands on roblox projects?", "{name}",
               "dev team for {name} projects", "question for the {name} team", "roblox and uefn builds"],
    "UGC": ["{name} items", "showcase clips for {name}?", "quick one", "question about {name}", "{name}",
            "item promos"],
    "EDU": ["{name}", "question about {name}", "videos for {name}", "quick question", "roblox class promo"],
    "YT": ["{name}", "your videos", "quick question", "editing for {name}?", "{name} thumbnails",
           "question about your channel", "hey {name}"],
    "CREATOR": ["{name}", "quick question", "your roblox stuff", "question for {name}", "hey {name}"],
}
SUBJECTS["SERVER"] = ["{name}", "{name} trailer", "question about {name}", "trailer for {name}?", "quick question",
                      "for the {name} team", "new players for {name}"]
GREETINGS = {
    "STUDIO": ["Hi {name} team,", "Hey {name} team,", "Hi there,", "Hello {name} team,"],
    "AGENCY": ["Hi {name} team,", "Hi there,", "Hey {name} team,", "Hello,"],
    "UGC": ["Hey {name},", "Hi {name},", "Hi there,", "Hey,"],
    "EDU": ["Hi {name} team,", "Hello,", "Hi there,"],
    "YT": ["Hey {name},", "Hi {name},", "Yo {name},", "Hey,"],
    "CREATOR": ["Hey {name},", "Hi {name},", "Hey,", "Hi there,"],
}
GREETINGS["SERVER"] = ["Hi {name} team,", "Hey {name} team,", "Hi there,", "Hey,"]
CONTEXT = {
    "STUDIO": ["I came across {name} while looking for small studios building on Roblox.",
               "I found {name} while going through Roblox studios that are still growing.",
               "Ran into {name} while looking at teams making Roblox games.",
               "I was looking at independent Roblox studios this week and {name} came up."],
    "AGENCY": ["I saw that {name} works on Roblox projects for brands.",
               "I came across {name} while looking at teams that build Roblox experiences for clients.",
               "Found {name} while looking into who builds branded Roblox games."],
    "UGC": ["I came across {name} while looking at Roblox UGC creators.",
            "Ran into {name} while looking at who is making Roblox items right now.",
            "I found {name} while going through Roblox UGC shops."],
    "EDU": ["I came across {name} while looking at Roblox coding classes.",
            "I found {name} while looking into places that teach kids to build on Roblox.",
            "Ran into {name} while looking at Roblox game design courses."],
    "YT": ["I came across your channel while looking at smaller Roblox creators.",
           "Found your channel while looking through Roblox creators who upload regularly.",
           "Your channel came up while I was looking at Roblox YouTubers who are growing.",
           "I ran into your channel while looking for Roblox creators to work with."],
    "CREATOR": ["I came across your page while looking at Roblox creators.",
                "Found you while looking through Roblox creators online.",
                "Your page came up while I was looking for Roblox creators to work with."],
}
CONTEXT["SERVER"] = ["I came across {name} while looking at Minecraft servers that are still growing.",
                     "Found {name} while going through smaller Minecraft networks.",
                     "Ran into {name} while looking at Minecraft servers this week."]
WHO_I_AM = {
    "STUDIO": ["My team and I build Roblox games: Luau scripting, game systems, maps and UI, plus animation when it's needed.",
               "I run a small Roblox development team. We script game systems, build maps and UI, and take on whole updates.",
               "My team and I do Roblox development, from single systems (combat, data saving, shops) to complete games."],
    "AGENCY": ["My team and I build Roblox games and Fortnite UEFN islands, and we often work as the outside dev team when an agency is busy.",
               "I run a small development team for Roblox and UEFN: scripting, game systems, maps and UI for client projects.",
               "My team and I do Roblox and UEFN development, usually as extra hands for teams with client deadlines."],
    "UGC": ["I make short showcase clips and thumbnails for Roblox items, the kind that work on TikTok and the item page.",
            "I do Roblox animation and short item showcase videos.",
            "I make Roblox item thumbnails and short animated showcases."],
    "EDU": ["I make Roblox animations and short promo videos.",
            "I do Roblox animation and short videos, the kind used to show what students build.",
            "I make short animated Roblox clips and promo videos."],
    "YT": ["I edit Roblox videos and make thumbnails and short animated intros.",
           "I do editing and thumbnails for Roblox channels, plus some Roblox animation.",
           "I edit Roblox videos and make thumbnails, mostly for channels around your size."],
    "CREATOR": ["I edit Roblox videos and make thumbnails and short animations.",
                "I do Roblox animation, editing and thumbnails.",
                "I make Roblox animations and edit videos."],
}
WHO_I_AM["SERVER"] = ["I make Minecraft server trailers and short promo clips, the kind that work on server lists, TikTok and Shorts.",
                      "I do Minecraft cinematics and server trailers, plus thumbnails and banners for listings.",
                      "I edit Minecraft trailers and make short animated promos for servers."]
QUESTION = {
    "STUDIO": ["Is there anything on the dev side slowing down your next update?",
               "Do you ever bring in outside scripters or builders when the team is stretched?",
               "Would it help to have a dev team on call for systems or whole updates?",
               "What's the next big thing you're building, and is anything short on hands?"],
    "AGENCY": ["Do you ever bring in an outside dev team when client projects stack up?",
               "Is development something you keep in house, or do you sometimes hand projects off?",
               "Would it be useful to have Roblox and UEFN developers you can call on for busy weeks?"],
    "UGC": ["How are you promoting new items at the moment?",
            "Do you make your own showcase clips, or is that something you'd hand off?",
            "Would short showcase clips be useful for your next drop?"],
    "EDU": ["Do you have videos showing what students make, or is that something you'd want?",
            "How do you usually show parents what the class looks like?",
            "Would short animated clips be useful for promoting your next session?"],
    "YT": ["Are you editing everything yourself right now?",
           "Do you make your own thumbnails, or is that something you'd hand off?",
           "What takes you the longest when you put a video together?",
           "Would it help to get some time back on editing?"],
    "CREATOR": ["Are you doing all your editing yourself?",
                "What takes you the longest at the moment, editing or thumbnails?",
                "Would it help to have someone handle the editing side?"],
}
QUESTION["SERVER"] = ["Do you have a trailer for the server yet, or is that still on the list?",
                      "How are you getting new players at the moment?",
                      "Who handles your trailers and promo videos right now?",
                      "Would a short trailer help for your next season or update?"]
SAMPLE = ["If it's useful I can send a couple of examples.", "Happy to send a few examples if you want to see my work.",
          "I can send some examples if that helps.", "Can share a few samples if you're curious.", ""]
SIGNOFF = ["Thanks,", "Cheers,", "Best,", "Thanks for reading,", "All the best,", "Talk soon,", ""]
OPT_OUT = ["If this isn't relevant, just let me know and I won't email again.",
           "If it's not for you, just say so and I won't follow up.",
           "Not relevant? Just reply no and I'll leave it there.",
           "If you'd rather not hear from me, a quick reply is enough and I won't write again."]

# ---- Small creators (under 5,000 subscribers): notice them, give one true insight, offer to talk it through, no price in the first message.
SMALL_SUBJECTS = ["{name}", "idea for your next video", "quick idea for {name}", "thumbnail idea for {name}",
                  "a Short from your last video?", "your Roblox videos", "about your last upload"]
SMALL_OPEN_T = ["Came across \"{title}\" today.",
                "Found your channel through \"{title}\".",
                "Ran into \"{title}\" earlier today."]
SMALL_OPEN = ["Came across your channel today.",
              "Found your channel earlier today.",
              "Ran into your channel today."]
INSIGHT_NEW = ["At this stage the thumbnail and the first few seconds decide most of the views, more than how often you upload.",
               "When a channel is new, YouTube shows each video to a small group first, so how many people tap the thumbnail matters a lot.",
               "Most newer Roblox channels I see have fine gameplay but thumbnails that blend in next to the big creators.",
               "Shorts cut from your best moments are usually the quickest way to get the first few thousand views."]
INSIGHT_MID = ["Getting past 1,000 is the hard part. From here it usually comes down to thumbnails and how fast a video gets to the point.",
               "Around your size, the videos that take off are usually the ones with a clear thumbnail and a strong first 10 seconds.",
               "At your size a few Shorts from your best moments can bring a lot of new people to the long videos."]
OFFER_T = ["I make Roblox thumbnails for channels around your size, and I have a few ideas for how I'd change that one.",
           "I make Roblox thumbnails and edits. I think a different thumbnail could do a lot for that video.",
           "I do Roblox thumbnails and edits, and I'd approach that thumbnail differently."]
OFFER = ["I make Roblox thumbnails and edits for channels around your size.",
         "I do Roblox thumbnails and edits, mostly for newer channels."]
THUMB_OPEN = ["Came across \"{title}\" today. In my opinion the thumbnail doesn't show off the video as well as it could.",
              "Found your channel through \"{title}\". The thumbnail could do more for it, I think.",
              "Ran into \"{title}\" earlier today. I think the thumbnail is holding that video back a bit."]
ANIM_CREATOR_OFFER = [   # gaming creators who post often (your idea, 16 Dec): animation helps them build the channel
    "I make animated intros, VS intros and short animated clips for gaming channels, the kind that make a channel recognisable from the first second.",
    "My team and I make animated intros, VS intros and short animated clips for gaming channels that post a lot, so every video opens with something people remember.",
]
THUMB_OFFER = ["I make Roblox thumbnails, and I have a few ideas for that one.",
               "I make Roblox thumbnails and could show you what I'd change."]
FORUM_SUBJECTS = ["your post", "about your post", "saw your post", "quick question about your post"]
FORUM_OPEN = ["Saw your post \"{post}\"{where}.",
              "Read your post \"{post}\"{where}.",
              "Came across your post \"{post}\"{where}."]
FORUM_OFFER = {
    "ANIM": "I make Roblox animations (R6 and R15) and could take this on.",
    "VIDEO": "I make Roblox trailers and cinematics and could take this on.",
    "THUMB": "I make Roblox thumbnails and game icons and could take this on.",
    "LAUNCH": "I make Roblox trailers and thumbnails that help new games get their first players.",
    "YTER": "I edit Roblox videos and make thumbnails and could take this on.",
    "BUILD": "My team and I do Roblox development (Luau scripting, game systems, map building and complete games) and could fill the roles you need.",
    "MODEL": "I make Roblox characters, accessories and 3D models and could take this on.",
    "DEV": "My team and I do full Roblox development, scripting, maps and complete games, and could take this on.",
}
FORUM_ASK = ["If it's still open, I can send you a plan and a quote today.", "Still looking? I can share work close to this and a quote today.",
             "Happy to send a quote and a short plan as soon as I know what you need."]
FORUM_ASK_BUILD = ["Which roles are still open?", "Is the role still open, and what's the timeline?", "What's the scope and timeline?"]
FORUM_FOLLOW = ["Following up on my note about your post. Is it still open?",
                "Just checking back in case my note got buried. Still looking for help with this?"]
ASK = ["Open to a quick chat about it?", "Worth a quick chat?", "Interested?"]
PORTFOLIO = os.getenv("PORTFOLIO_URL", "portfolio.iffystudio.site")
STEAM_PORTFOLIO = os.getenv("STEAM_PORTFOLIO_URL", PORTFOLIO.rstrip("/") + "/steam.html")
PAGE_FOR = {"characters": "characters.html", "fivem": "dev.html", "uefn": "dev.html", "discord": "dev.html", "roblox": "games.html", "minecraft": "minecraft.html", "unreal": "steam.html", "minis": "3d.html", "product": "3d.html", "vtuber": "characters.html", "aivideo": "ai-video.html"}


def gaming_ready():
    """The Fortnite and Valorant page is only linked once it has 3 or more pieces to show."""
    try:
        works = json.load(open("site/works.json")).get("work", [])
    except Exception:
        return False
    return sum(1 for w in works if (w.get("game") or "").lower() in ("fortnite", "valorant", "gaming")) >= 3


# Pitches with no matching sample in the portfolio yet (checked 16 Dec): those leads wait, still saved, until you add the
# sample and the name comes off this list. Override with the HOLD_PITCHES variable (comma separated, "none" to hold nothing).
HOLD_PITCHES = {x.strip() for x in (os.getenv("HOLD_PITCHES") or
                "fivem,uefn,discord,mc_server,edu,real estate,app,software,course,fitness,podcast,hotel,local business,book,event").split(",")
                if x.strip() and x.strip().lower() != "none"}


_holds = {}


def holds():
    """Pitches on hold: the dashboard's list (Controls, Scouting, Pitches on hold) when saved, else HOLD_PITCHES."""
    if "v" not in _holds:
        try:
            import hq_state
            h = hq_state.load().get("holds")
            _holds["v"] = {str(x) for x in h} if isinstance(h, list) else HOLD_PITCHES
        except Exception:
            _holds["v"] = HOLD_PITCHES
    return _holds["v"]


def held_pitch(lead):
    """The reason a lead waits for a sample (its line of work, or its kind of business for AI video), or ""."""
    HOLD_PITCHES = holds()
    n = (lead.get("niche") or "").lower()
    if n in HOLD_PITCHES:
        return n
    if (lead.get("source") == "mc_server_list" or kind_of(lead) == "SERVER") and "mc_server" in HOLD_PITCHES:
        return "mc_server"
    if kind_of(lead) == "EDU" and "edu" in HOLD_PITCHES:
        return "edu"
    if n == "aivideo":
        c = pitch_category(lead)
        if c in HOLD_PITCHES:
            return c
    return ""


def pitch_category(lead):
    """The kind of business the email pitches (AI video): the saved one only when the name and address confirm it,
    exactly as the email decides, so the link shows the same thing the email talks about."""
    cat = lead.get("category", "")
    if lead.get("niche") != "aivideo" or not cat:
        return cat
    try:
        import niche3d
        name = site_name(lead)[0] if str(lead.get("source", "")).startswith("3d_") else (clean_name(lead) or "")
        return niche3d.category_for(name, lead.get("url", ""), cat)
    except Exception:
        return cat


def link_for(lead):
    """The portfolio page, and the spot on it, that matches what this email offers: animation work for an animation request, the game
    development page for a development pitch, the 3D models for a model request (see portfolio_pages.py)."""
    if os.getenv("PORTFOLIO_URL") and not os.getenv("PORTFOLIO_PAGES"):
        return PORTFOLIO if PORTFOLIO.startswith("http") else "https://" + PORTFOLIO
    from portfolio_pages import page_for, url
    post_type = lead.get("post_type")
    if lead.get("source") == "forum" and post_type in ("", None):
        post_type = "DEV"          # a forum lead with no clear request is a development pitch
    page, anchor = page_for(niche=lead.get("niche") or "roblox", post_type=post_type, kind=kind_of(lead), source=lead.get("source"),
                            gaming_ready=gaming_ready(), category=pitch_category(lead))
    ref = lead_ref(lead.get("email", ""))
    return url(PORTFOLIO, page, anchor, ref if ref and TRACK_LINKS else "")


TRACK_LINKS = os.getenv("TRACK_LINKS", "0") == "1"   # off: a tracking code in the link looks like marketing mail to Gmail


def lead_ref(email):
    """A short code in the portfolio link, so the dashboard can show which lead opened your samples (not the email)."""
    e = (email or "").strip().lower()
    return hashlib.sha1(e.encode()).hexdigest()[:7] if e else ""
FOLLOW_SMALL = [
    "Quick idea while I'm here: on thumbnails, one big face or character and three words or fewer usually beats a busy screenshot. Happy to talk it through if you want.",
    "One thing that tends to help newer Roblox channels: show the best moment in the first 5 seconds, then explain how you got there. Happy to talk it through if you want.",
    "Small tip: a Short made from the best 20 seconds of each video brings new viewers back to the long one. Happy to talk it through if you want.",
]
SERVER_OFFER = ["If it helps, I can send a couple of examples of trailers and clips I've made for servers.",
                "Happy to share a few examples of server clips I've made.",
                ""]

FOLLOW_UPS = [
    "Hey, just bringing this back up in case it got buried. {question}",
    "Quick follow up on my note from last week. {question} No worries if the timing isn't right.",
    "Following up once in case this slipped past. {question}",
    "Just checking this reached you. {question} If not, no problem at all.",
]
FU_SIGN = ["Thanks,", "Cheers,", "Best,", ""]


def _rng(lead, salt=""):
    seed = hashlib.sha256((lead.get("email", "") + salt).encode()).hexdigest()
    return random.Random(int(seed[:12], 16))


def _fill(text, name):
    if not name:
        text = (text.replace("Hi {name} team,", "Hi there,").replace("Hey {name} team,", "Hey there,")
                .replace("Hello {name} team,", "Hello,").replace("Hey {name},", "Hey,").replace("Hi {name},", "Hi,")
                .replace("Yo {name},", "Hey,").replace("hey {name}", "quick question")
                .replace("{name} team", "your team").replace("{name}", "your team"))
    return text.replace("{name}", name)


MC_SWAPS = [("(R6 and R15)", "(Blender rigs)"), ("R6 and R15", "Blender"), ("Roblox UGC creators", "Minecraft creators"),
            ("Roblox UGC shops", "Minecraft marketplace creators"), ("Roblox items", "Minecraft maps and packs"),
            ("teams making Roblox games", "teams making Minecraft maps and servers"),
            ("Roblox studios", "Minecraft studios"), ("Roblox", "Minecraft"), ("roblox", "minecraft"),
            ("game pages", "server lists"), ("the game page", "the listing")]


OTHER_GAMES = {"unreal": "Unreal Engine", "fortnite": "Fortnite", "valorant": "Valorant", "gaming": "gaming"}


def for_niche(text, lead):
    n = niche_of(lead)
    if n == "minecraft":
        for a, b in MC_SWAPS:
            text = text.replace(a, b)
        return text
    if n in OTHER_GAMES:
        g = OTHER_GAMES[n]
        for a, b in [("(R6 and R15)", ""), ("R6 and R15", "character"), ("Roblox UGC creators", f"{g} creators"),
                     ("Roblox UGC shops", f"{g} creators"), ("Roblox items", f"{g} content"),
                     ("teams making Roblox games", f"teams making {g} content"), ("Roblox studios", f"{g} teams"),
                     ("Roblox", g), ("roblox", g.lower()), ("game pages", "channel pages"), ("the game page", "your channel")]:
            text = text.replace(a, b)
        return re.sub(r"[ ]{2,}", " ", text).replace(" ,", ",")
    return text


def clean_title(t):
    t = re.sub(r"#\w+", "", t or "")
    t = re.sub(r"[^\w\s'!?.,:&()\-]", "", t).strip(" -|:")
    t = re.sub(r"([!?.])[!?.]+", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t)
    if SPAM_WORDS.search(t):
        return ""  # a title with words like "free" or a link would trip the spam check, so it is left out
    if len(t) < 6 or t.isupper() and len(t) > 25:
        return ""
    return t if len(t) <= 60 else t[:57].rsplit(" ", 1)[0] + "..."


def is_small(lead):
    subs = lead.get("subscribers")
    return kind_of(lead) == "YT" and isinstance(subs, int) and subs < 5000


# ---- Other languages (Portuguese, Spanish, French): the same plain, honest approach, written in their language.
# No free offer and no price in the first message. Have a native speaker read these before you rely on them.
LANG_PACK = {
    "ja": {
        "name": "Japanese",
        "greet": ["{name}様", "{name}様、はじめまして。"], "greet0": ["はじめまして。", "突然のご連絡失礼いたします。"],
        "subjects": ["{name}様へ", "チャンネルについてのご相談", "次の動画のサムネイルについて", "{name}様 サムネイルのご提案"],
        "subjects0": ["チャンネルについてのご相談", "次の動画のサムネイルについて"],
        "open_t": ["「{title}」を拝見しました。", "「{title}」からチャンネルを拝見しました。"],
        "open": ["チャンネルを拝見しました。", "先日チャンネルを拝見しました。"],
        "thumb_open": ["「{title}」を拝見しました。個人的には、サムネイルで動画の魅力がもっと伝わると思いました。",
                       "「{title}」を拝見しました。サムネイルを工夫すると、さらにクリックされると思います。"],
        "thumb_offer": ["{game}のサムネイルを制作しており、改善案がいくつかあります。", "{game}のサムネイル制作をしており、変更案をお見せできます。"],
        "offer": ["{game}のサムネイルと動画編集を制作しています。", "{game}チャンネル向けにサムネイルや編集を制作しています。"],
        "ask": ["よろしければ、少しお話しできますか？", "ご興味はございますか？"],
        "sign": ["よろしくお願いいたします。", "何卒よろしくお願いいたします。"], "work": "制作実績: {p}",
        "optout": "ご不要でしたら「不要」とご返信ください。以後ご連絡はいたしません。",
        "follow": ["先日お送りしたメールが埋もれていないか気になり、再度ご連絡いたしました。ご興味はございますか？",
                   "先日のご連絡の件、もしご興味があればお気軽にご返信ください。"],
    },
    "it": {
        "name": "Italian",
        "greet": ["Ciao {name},", "Ciao {name}!"], "greet0": ["Ciao,", "Buongiorno,"],
        "subjects": ["{name}", "una domanda sul tuo canale", "un'idea per il prossimo video", "miniature per {name}?"],
        "subjects0": ["una domanda sul tuo canale", "un'idea per il prossimo video"],
        "open_t": ["Ho visto il tuo video \"{title}\" oggi.", "Ho trovato il tuo canale grazie a \"{title}\"."],
        "open": ["Ho trovato il tuo canale oggi.", "Mi sono imbattuto nel tuo canale oggi."],
        "thumb_open": ["Ho visto il tuo video \"{title}\" oggi. Secondo me la miniatura non mostra il meglio del video.",
                       "Ho trovato il tuo canale grazie a \"{title}\". Credo che la miniatura potrebbe fare di più."],
        "thumb_offer": ["Realizzo miniature per {game} e ho qualche idea per questa.", "Realizzo miniature per {game} e posso mostrarti cosa cambierei."],
        "offer": ["Realizzo miniature ed editing per canali {game} della tua dimensione.", "Realizzo miniature per {game}, soprattutto per canali in crescita."],
        "ask": ["Ti va di parlarne un attimo?", "Ti interessa?"],
        "sign": ["Un saluto,", "Grazie,"], "work": "I miei lavori: {p}",
        "optout": "Se non ti interessa, rispondi \"no\" e non ti scriverò più.",
        "follow": ["Ti riscrivo nel caso la mia email si fosse persa. Ti interessa?", "Volevo solo sapere se hai visto il mio messaggio. Ne parliamo?"],
    },
    "pt": {
        "name": "Portuguese",
        "greet": ["Oi {name},", "Olá {name},", "E aí {name},"], "greet0": ["Oi,", "Olá,"],
        "subjects": ["{name}", "sobre o seu canal", "ideia para o seu próximo vídeo", "miniaturas para o {name}?", "uma pergunta rápida"],
        "subjects0": ["sobre o seu canal", "ideia para o seu próximo vídeo", "uma pergunta rápida"],
        "open_t": ["Vi o seu vídeo \"{title}\" hoje.", "Encontrei o seu canal pelo vídeo \"{title}\".", "Dei de cara com \"{title}\" hoje."],
        "open": ["Encontrei o seu canal hoje.", "Dei de cara com o seu canal hoje."],
        "thumb_open": ["Vi o seu vídeo \"{title}\" hoje. Na minha opinião, a miniatura não mostra o melhor do vídeo.",
                       "Encontrei o seu canal pelo vídeo \"{title}\". Acho que a miniatura poderia fazer mais por ele."],
        "thumb_offer": ["Eu faço miniaturas de {game} e tenho algumas ideias para essa.", "Eu faço miniaturas de {game} e posso mostrar o que eu mudaria."],
        "offer": ["Eu faço miniaturas e edições de {game} para canais do seu tamanho.", "Eu faço miniaturas de {game}, principalmente para canais menores."],
        "ask": ["Podemos conversar rapidinho?", "Tem interesse?", "Faz sentido para você?"],
        "sign": ["Abraço,", "Valeu,", "Obrigado,"], "work": "Meus trabalhos: {p}",
        "optout": "Se não for do seu interesse, é só responder \"não\" que eu não escrevo mais.",
        "follow": ["Voltando ao meu e-mail anterior, caso tenha se perdido. Tem interesse?",
                   "Só passando para ver se você viu a minha mensagem. Faz sentido conversarmos?"],
    },
    "es": {
        "name": "Spanish",
        "greet": ["Hola {name},", "Qué tal {name},", "Buenas {name},"], "greet0": ["Hola,", "Buenas,"],
        "subjects": ["{name}", "sobre tu canal", "una idea para tu próximo video", "miniaturas para {name}?", "una pregunta rápida"],
        "subjects0": ["sobre tu canal", "una idea para tu próximo video", "una pregunta rápida"],
        "open_t": ["Vi tu video \"{title}\" hoy.", "Llegué a tu canal por el video \"{title}\".", "Me topé con \"{title}\" hoy."],
        "open": ["Encontré tu canal hoy.", "Me topé con tu canal hoy."],
        "thumb_open": ["Vi tu video \"{title}\" hoy. En mi opinión, la miniatura no muestra lo mejor del video.",
                       "Llegué a tu canal por el video \"{title}\". Creo que la miniatura podría hacer más por él."],
        "thumb_offer": ["Hago miniaturas de {game} y tengo algunas ideas para esa.", "Hago miniaturas de {game} y puedo mostrarte qué cambiaría."],
        "offer": ["Hago miniaturas y ediciones de {game} para canales de tu tamaño.", "Hago miniaturas de {game}, sobre todo para canales pequeños."],
        "ask": ["¿Hablamos un momento?", "¿Te interesa?", "¿Tiene sentido para ti?"],
        "sign": ["Saludos,", "Un abrazo,", "Gracias,"], "work": "Mi trabajo: {p}",
        "optout": "Si no te interesa, responde \"no\" y no te escribo más.",
        "follow": ["Retomo mi correo anterior por si se perdió. ¿Te interesa?",
                   "Paso a ver si viste mi mensaje. ¿Te parece que hablemos?"],
    },
    "fr": {
        "name": "French",
        "greet": ["Bonjour {name},", "Salut {name},", "Hello {name},"], "greet0": ["Bonjour,", "Salut,"],
        "subjects": ["{name}", "à propos de votre chaîne", "une idée pour votre prochaine vidéo", "des miniatures pour {name} ?", "une petite question"],
        "subjects0": ["à propos de votre chaîne", "une idée pour votre prochaine vidéo", "une petite question"],
        "open_t": ["J'ai vu votre vidéo « {title} » aujourd'hui.", "Je suis arrivé sur votre chaîne grâce à « {title} ».", "Je suis tombé sur « {title} » aujourd'hui."],
        "open": ["Je suis tombé sur votre chaîne aujourd'hui.", "J'ai découvert votre chaîne aujourd'hui."],
        "thumb_open": ["J'ai vu votre vidéo « {title} » aujourd'hui. À mon avis, la miniature ne montre pas le meilleur de la vidéo.",
                       "Je suis arrivé sur votre chaîne grâce à « {title} ». Je pense que la miniature pourrait faire plus pour elle."],
        "thumb_offer": ["Je fais des miniatures {game} et j'ai quelques idées pour celle-ci.", "Je fais des miniatures {game} et je peux vous montrer ce que je changerais."],
        "offer": ["Je fais des miniatures et du montage {game} pour des chaînes de votre taille.", "Je fais des miniatures {game}, surtout pour les petites chaînes."],
        "ask": ["On peut en discuter rapidement ?", "Ça vous intéresse ?", "Est-ce que ça aurait du sens pour vous ?"],
        "sign": ["Cordialement,", "Bonne journée,", "Merci,"], "work": "Mon travail : {p}",
        "optout": "Si ça ne vous intéresse pas, répondez simplement « non » et je ne vous écrirai plus.",
        "follow": ["Je reviens vers vous au cas où mon message précédent se serait perdu. Ça vous intéresse ?",
                   "Je voulais juste voir si vous aviez vu mon message. Est-ce qu'on pourrait en discuter ?"],
    },
}
GAME_NAME = {"roblox": "Roblox", "minecraft": "Minecraft", "fortnite": "Fortnite", "valorant": "Valorant", "gaming": "gaming"}


def lang_of(lead):
    return lead.get("lang") if lead.get("lang") in LANG_PACK else ""


def compose_lang(lead):
    P, r = LANG_PACK[lead["lang"]], _rng(lead, "lang")
    name, title = clean_name(lead), clean_title(lead.get("latest_title", ""))
    game = GAME_NAME.get(niche_of(lead), "Roblox")
    greet = r.choice(P["greet"]).replace("{name}", name) if name else r.choice(P["greet0"])
    subject = r.choice(P["subjects"]).replace("{name}", name) if name else r.choice(P["subjects0"])
    if title and lead.get("thumb_weak"):
        opener, offer = r.choice(P["thumb_open"]).replace("{title}", title), r.choice(P["thumb_offer"])
    elif title:
        opener, offer = r.choice(P["open_t"]).replace("{title}", title), r.choice(P["offer"])
    else:
        opener, offer = r.choice(P["open"]), r.choice(P["offer"])
    sep = "" if lead["lang"] == "ja" else " "   # Japanese sentences run on without spaces
    lines = [greet, "", opener + sep + offer.replace("{game}", game) + sep + r.choice(P["ask"]), "",
             r.choice(P["sign"]) + "\n" + FIRST_NAME, P["work"].replace("{p}", link_for(lead)), "", P["optout"]]
    if POSTAL_ADDRESS:
        lines.append(POSTAL_ADDRESS)
    return subject, "\n".join(lines)


def compose_followup_lang(lead):
    P, r = LANG_PACK[lead["lang"]], _rng(lead, "followup-lang")
    text = r.choice(P["follow"]) + "\n\n" + r.choice(P["sign"]) + "\n" + FIRST_NAME + "\n\n" + P["optout"]
    if POSTAL_ADDRESS:
        text += "\n" + POSTAL_ADDRESS
    subj = lead.get("sent_subject") or ""
    return ("Re: " + subj) if subj and not subj.lower().startswith("re:") else (subj or "Re:"), text


# ---- Indie and Unreal Engine game developers (Steam pages and YouTube devlogs): capsule and key art, trailers, 3D characters.
# No free offer and no price in the first message. It says what is true of their page and asks one question.
GD_SUBJECTS = ["{game}", "about {game}", "your Steam page", "a question about {game}", "{game} on Steam"]
GD_SUBJECTS_YT = ["your devlog", "about your game", "a question about your game", "{name}"]
GD_OPEN_STEAM = ["Saw {game} on Steam.", "Came across {game} on Steam today.", "Found {game} while browsing upcoming Steam games."]
GD_NOTE_NO_TRAILER = ["I noticed the page doesn't have a trailer yet.", "It looks like there's no trailer on the page yet."]
GD_NOTE_SHOTS = ["I noticed the page only has a few screenshots so far.", "The page looks light on screenshots at the moment."]
GD_OPEN_YT = ["Came across your devlog \"{title}\" today.", "Found your channel through \"{title}\".", "Saw your devlog \"{title}\" earlier today."]
GD_OPEN_YT0 = ["Came across your game devlog today.", "Found your channel while looking at indie devlogs."]
GD_OFFER = ["Your capsule and trailer are what turn Steam visits into wishlists. My team and I make Steam capsule and key art, trailers and 3D characters for indie games.",
            "My team and I do capsule art, trailers and 3D characters for indie games, built to stand out in a crowded Steam feed.",
            "We make Steam capsule art, game trailers and 3D characters for indie developers, made to Valve's sizes and ready for launch."]
GD_ASK = ["Is new capsule art or a trailer on your list before launch? You can see some of our recent work in the link below.",
          "Are you planning a trailer or new store art before launch? Our recent work is in the portfolio link below.",
          "Is the store page something you're still working on before launch? Happy to show more of what we've done."]
GD_SUBJECTS_KS = ["{game}", "about {game}", "your Kickstarter", "a question about {game}"]
GD_OPEN_KS = ["Saw {game} on Kickstarter.", "Came across {game} on Kickstarter today.", "Found the {game} campaign while browsing Kickstarter games."]
GD_NOTE_NO_VIDEO = ["I noticed the campaign page doesn't have a video yet.", "It looks like there's no video on the page yet."]
GD_OFFER_KS = ["A sharp trailer and key art can carry a campaign page. My team and I make game trailers, key art and 3D characters for indie developers.",
               "We make trailers, key art and 3D characters for indie games, the kind that make backers stop and watch."]
GD_SUBJECTS_RBX = ["{game}", "about {game}", "a question about {game}", "{game} on Roblox"]
GD_OPEN_RBX = ["Saw {game} on Roblox.", "Came across {game} on Roblox today.", "Found {game} while looking at busy Roblox games."]
GD_NOTE_ICON = ["In my opinion the icon could do more for it.", "I think the icon is holding it back a bit."]
GD_OFFER_RBX = ["My team and I do Roblox development, scripting, maps and new systems for updates, and make trailers and 3D characters.",
                "We build and script Roblox games, maps and update content, and make trailers, 3D characters and icons."]
GD_FOLLOW = ["Following up on my note about {game}. Is a trailer or capsule art on your list?",
             "Just checking back in case my note got buried. Is any of that useful for {game}?"]


def compose_gamedev(lead):
    r = _rng(lead, "gamedev")
    game = (lead.get("game") or "").strip()
    name = clean_name(lead)
    title = clean_title(lead.get("latest_title", ""))
    if lead.get("source") == "kickstarter" and game:
        subject = r.choice(GD_SUBJECTS_KS).replace("{game}", game)
        opener = r.choice(GD_OPEN_KS).replace("{game}", game)
        if lead.get("video") is False:
            opener += " " + r.choice(GD_NOTE_NO_VIDEO)
        greet = r.choice(["Hey,", "Hi,", "Hey there,"])
        offer = r.choice(GD_OFFER_KS)
    elif lead.get("source") == "roblox_game" and game:
        subject = r.choice(GD_SUBJECTS_RBX).replace("{game}", game)
        opener = r.choice(GD_OPEN_RBX).replace("{game}", game)
        if lead.get("weak_icon"):
            opener += " " + r.choice(GD_NOTE_ICON)
        greet = r.choice(["Hey,", "Hi,", "Hey there,"])
        offer = r.choice(GD_OFFER_RBX)
        ask = r.choice(["Is any of that on your list for the next update?", "Would any of that be useful for the next update?", "Is any of that something you're planning?"])
    elif lead.get("source") == "steam" and game:
        subject = r.choice(GD_SUBJECTS).replace("{game}", game)
        opener = r.choice(GD_OPEN_STEAM).replace("{game}", game)
        if lead.get("movies") == 0:
            opener += " " + r.choice(GD_NOTE_NO_TRAILER)
        elif (lead.get("screenshots") or 9) < 6:
            opener += " " + r.choice(GD_NOTE_SHOTS)
        greet = r.choice(["Hey,", "Hi,", "Hey there,"])
    else:
        subjects = [x for x in GD_SUBJECTS_YT if "{name}" not in x or name]
        subject = r.choice(subjects).replace("{name}", name)
        opener = r.choice(GD_OPEN_YT).replace("{title}", title) if title else r.choice(GD_OPEN_YT0)
        greet = r.choice(["Hey {name},", "Hi {name},"]).replace("{name}", name) if name else r.choice(["Hey,", "Hi,"])
    offer = locals().get("offer") or r.choice(GD_OFFER)
    ask = locals().get("ask") or r.choice(GD_ASK)
    hl = holiday_line(r, "game") if lead.get("source") in ("roblox_game", "steam", "kickstarter") else ""
    lines = [greet, "", opener + " " + offer + hl + " " + ask, "",
             r.choice(["Cheers,", "Thanks,", ""]) + "\n" + FIRST_NAME, f"My work: {link_for(lead)}", "", r.choice(OPT_OUT)]
    lines = [l.lstrip("\n") for l in lines]
    if POSTAL_ADDRESS:
        lines.append(POSTAL_ADDRESS)
    return subject, "\n".join(lines)


def compose_followup_gamedev(lead):
    r = _rng(lead, "followup-gamedev")
    game = (lead.get("game") or "your game").strip()
    text = r.choice(GD_FOLLOW).replace("{game}", game) + "\n\n" + r.choice(["Cheers,", "Thanks,", ""]) + "\n" + FIRST_NAME
    text += "\n\n" + r.choice(OPT_OUT) + (("\n" + POSTAL_ADDRESS) if POSTAL_ADDRESS else "")
    subj = lead.get("sent_subject") or "quick question"
    return ("Re: " + subj) if not subj.lower().startswith("re:") else subj, text.replace("\n\n\n", "\n\n")


# ---- 3D niches: miniature brands, e-commerce brands, VTubers
TD_OFFER_AIV = ["We make AI video ads for brands: UGC-style creator ads, product spots and short animated stories, with no film shoot.",
                "My team and I make AI video ads, creator-style UGC ads and cinematic product spots, ready for TikTok, Reels and Meta."]
TD_OFFER = {
    "aivideo": TD_OFFER_AIV,
    # plain wording: no selling lines ("make backers stop scrolling", "premium"), which test emails showed land in Promotions
    "minis": ["My team and I sculpt tabletop miniatures and print-ready STLs for creators.",
              "My team and I sculpt miniatures for tabletop creators, ready to print."],
    "product": ["My team and I make 3D renders and short animations of products, from photos or CAD files.",
                "My team and I make 3D product renders for small brands, from the photos they already have."],
    "vtuber": ["My team and I make 3D VTuber models, rigged and ready for VSeeFace and VTube Studio.",
               "My team and I build 3D models for VTubers, rigged and ready to stream with."],
    "characters": ["My team and I make 3D characters for indie games, modelled, textured and rigged for Unity, Unreal and Roblox.",
                   "My team and I make game-ready 3D characters for indie studios."]
}
TD_ASK = {
    "aivideo": ["Are video ads part of your plans for the next few months? You can see some of our recent spots in the link below.",
                "Would short video ads be useful for your products? Our recent work is in the portfolio link below."],
    "minis": ["Do you bring in outside sculptors for new releases? You can see some of my recent sculpts in the link below.",
              "Is your next set already in the works? My recent work is in the portfolio link below."],
    "product": ["Are new product visuals on your list this season? You can see some of our recent renders in the link below.",
                "Would 3D renders be useful for your store or ads? Our recent work is in the portfolio link below."],
    "vtuber": ["Are you planning a new model or an upgrade? You can see some of our recent characters in the link below.",
               "Is a 3D model something you've been thinking about for the channel? Our recent work is in the portfolio link below."],
    "characters": ["Do you bring in outside artists for characters? You can see some of our recent models in the link below.",
                   "Does your game still need characters made? Our recent work is in the portfolio link below."],
}

TD_OPEN = {
    "aivideo": ["Came across {name} while looking at independent brands.", "Found {name} earlier today."],
    "minis": ["Came across {name} on {where}.", "Found {name} while looking at miniature creators on {where}."],
    "product": ["Came across {name} while looking at independent brands.", "Found {name} earlier today."],
    "vtuber": ["Came across your stream \"{title}\".", "Found your channel through \"{title}\"."],
    "characters": ["Came across {name} on {where}.", "Found {name} while looking at indie games on {where}."],
}


HOLIDAY_UNTIL = os.getenv("HOLIDAY_UNTIL", "2000-01-01")   # off: seasonal sales lines push email into Promotions
HOLIDAY_LINE = {
    "aivideo": ["For Christmas and New Year we can turn a holiday promo around in 48 hours.",
                "If you want something for Christmas or New Year, we can have it ready in 48 hours."],
    "game": ["We're also doing winter and New Year event trailers this month, ready in a few days.",
             "If you're planning a Christmas or New Year event update, we can have the trailer and art ready in time."],
}


def holiday_line(r, kind="aivideo"):
    try:
        if datetime.now(timezone.utc).date() > datetime.fromisoformat(HOLIDAY_UNTIL).date():
            return ""
    except Exception:
        return ""
    return " " + r.choice(HOLIDAY_LINE[kind])


LIST_PAGE = re.compile(r"\b(authors|writers|brands|restaurants|cafes|bakeries|realtors|agents|coaches|trainers|gyms|clinics|spas|"
                       r"companies|businesses|shops|stores|startups|apps|artists|musicians|events|festivals|venues|hotels|directory|"
                       r"listings?|top \d+|top|best \w+|near me|reviews?|services|industry|suppl(?:y|ies)|accessories|products|"
                       r"manufacturers|suppliers|wholesalers|vendors|ideas|guide|list|ranking)\b|,.*&", re.I)


def unclear_business(lead):
    """An AI video lead found by a search for one kind of business (authors, events...) whose name and address don't
    show that kind, or any other: a pitch would miss, so it isn't sent (a radio station found by an author search)."""
    import niche3d
    name = clean_name(lead) or lead.get("channel", "")
    if LIST_PAGE.search(name):
        return True   # "Children's book Authors", "Best Med Spas in Austin": a list or directory, not one business
    cat = lead.get("category", "")
    return cat in niche3d.CATEGORY_WORDS and not niche3d.category_for(clean_name(lead) or lead.get("channel", ""), lead.get("url", ""), cat)


def compose_3d(lead):
    r = _rng(lead, "3d")
    niche = lead.get("niche") if lead.get("niche") in TD_OFFER else "product"
    name, from_site = site_name(lead)
    name = name or "your shop"
    title = clean_title(lead.get("latest_title", ""))
    if niche == "aivideo":
        import niche3d
        offer, ask = niche3d.aiv_pitch(niche3d.category_for(name, lead.get("url", ""), lead.get("category", "")))
        opener = r.choice(["Came across {name} earlier today.", "Found {name} while looking around online."]).replace("{name}", name)
        if str(lead.get("source", "")).startswith("youtube"):   # a channel: mention their newest video, like the other YouTube emails
            opener = r.choice([f'Came across your video "{title}" today.', f'Watched your latest upload, "{title}".']) if title else "Came across your channel today."
        subject = r.choice([f"{name}", f"about {name}", "quick question"] if name != "your shop" and not from_site else ["quick question", "a quick question"])
        lines = [r.choice(["Hi,", "Hey,", "Hi there,"]), "", f"{opener} {offer} {ask}", "",
                 r.choice(["Cheers,", "Thanks,", ""]) + "\n" + FIRST_NAME, f"My work: {link_for(lead)}", "", r.choice(OPT_OUT)]
        lines = [l.lstrip("\n") for l in lines]
        if POSTAL_ADDRESS:
            lines.append(POSTAL_ADDRESS)
        return subject, "\n".join(lines)
    if niche == "vtuber" and not title:
        opener = "Came across your channel today."
    else:
        where = lead.get("where") or ""
        opener = r.choice(TD_OPEN[niche]).replace("{name}", name).replace("{title}", title)
        if not where or where.lower().endswith((" site", " page")):   # "Studio site", "Debut page": no platform to name
            opener = opener.replace(" on {where}", "")
        opener = opener.replace("{where}", where or "the web")
    subject = r.choice([f"{name}", "quick question", f"about {name}"] if name != "your shop" and not from_site else ["quick question", "a quick idea"])
    lines = [r.choice(["Hi,", "Hey,", "Hi there,"]), "", opener + " " + r.choice(TD_OFFER[niche]) + " " + r.choice(TD_ASK[niche]), "",
             r.choice(["Cheers,", "Thanks,", ""]) + "\n" + FIRST_NAME, f"My work: {link_for(lead)}", "", r.choice(OPT_OUT)]
    lines = [l.lstrip("\n") for l in lines]
    if POSTAL_ADDRESS:
        lines.append(POSTAL_ADDRESS)
    return subject, "\n".join(lines)


def threed_ready(niche):
    """3D emails link to your portfolio, so each 3D niche only sends once the site shows 2 or more pieces for it."""
    if os.getenv("THREED_READY") == "1":
        return True
    page = {"aivideo": ("site/ai-video.html", "site/ai-video"), "minis": ("site/3d.html", "site/3d"),
            "product": ("site/3d.html", "site/3d"), "vtuber": ("site/characters.html", "site/3d"), "characters": ("site/characters.html", "site/3d")}.get(niche)
    if page and os.path.exists(page[0]) and os.path.isdir(page[1]) and len(os.listdir(page[1])) >= 3:
        return True   # the portfolio has a page with samples for this niche
    try:
        works = json.load(open("site/works.json")).get("work", [])
    except Exception:
        return False
    return sum(1 for w in works if (w.get("game") or "").lower() == niche) >= 2


def compose_forum(lead):
    r = _rng(lead, "forum")
    post = clean_title(lead.get("post_title", "")) or "for help"
    host = (lead.get("url") or "").split("/")[2].replace("www.", "") if "//" in (lead.get("url") or "") else ""
    where = {"devforum.roblox.com": " on the DevForum", "reddit.com": " on Reddit"}.get(host, f" on {host}" if host else "")
    opener = r.choice(FORUM_OPEN).replace("{post}", post).replace("{where}", where)
    if post == "for help":
        opener = "Saw your post" + where + "."
    offer = FORUM_OFFER.get(lead.get("post_type"), "My team and I do Roblox game development and could take this on.")
    ask = r.choice(FORUM_ASK_BUILD if lead.get("post_type") == "BUILD" else FORUM_ASK)
    if niche_of(lead) in ("vtuber", "characters"):   # avatar and character requests: the 3D pitch, not Roblox
        offer = TD_OFFER[niche_of(lead)][0].rstrip(".") + ", and could take this on."
    if lead.get("post_type") in ("DEV", "BUILD", None, ""):
        try:
            from roblox_scout import wanted_roles, NICHE_DEV, OWN_OFFER
            roles = wanted_roles(f"{lead.get('post_title', '')} {lead.get('snippet', '')}")
        except Exception:
            roles, NICHE_DEV, OWN_OFFER = [], {}, ()
        n = niche_of(lead)
        game, default = NICHE_DEV.get(n, ("Roblox games", "Roblox development"))
        if n in OWN_OFFER:
            offer = f"My team and I do {default} for {game}, and could take this on."
        elif roles:
            offer = f"My team and I do {' and '.join(r_[1] for r_ in roles)} for {game}, and could take this on."
    lines = [r.choice(["Hey,", "Hi,", "Hey there,"]), "", opener + " " + offer + " " + ask, "",
             r.choice(["Cheers,", "Thanks,", ""]) + "\n" + FIRST_NAME, f"My work: {link_for(lead)}", "", r.choice(OPT_OUT)]
    lines = [l.lstrip("\n") for l in lines]
    if POSTAL_ADDRESS:
        lines.append(POSTAL_ADDRESS)
    subject = r.choice(FORUM_SUBJECTS)
    return for_niche(subject, lead), for_niche("\n".join(lines), lead).replace("{post}", post)


def compose_small(lead):
    name, r = clean_name(lead), _rng(lead, "small")
    title = clean_title(lead.get("latest_title", ""))
    subs = lead.get("subscribers") or 0
    subject = _fill(r.choice(SMALL_SUBJECTS), name)
    if not (name and subject.startswith(name)):
        subject = subject[0].lower() + subject[1:] if r.random() < 0.6 else subject[0].upper() + subject[1:]
    opener = r.choice(SMALL_OPEN_T) if title else r.choice(SMALL_OPEN)
    offer = r.choice(OFFER_T) if title and r.random() < 0.7 else r.choice(OFFER)
    if title and lead.get("thumb_weak"):  # their own latest thumbnails scored plain: say so, and offer to redo one
        opener, offer = r.choice(THUMB_OPEN), r.choice(THUMB_OFFER)
    from portfolio_pages import ANIM_CREATOR_NICHES
    if lead.get("source") == "youtube_daily" and (lead.get("niche") or "") in ANIM_CREATOR_NICHES:
        offer = r.choice(ANIM_CREATOR_OFFER)   # regular posters building a channel: animation makes it recognisable
    lines = [_fill(r.choice(["Hey {name},", "Hi {name},", "Yo {name},", "Hey,"]), name), "", opener + " " + offer + " " + r.choice(ASK)]
    lines += ["", r.choice(["Cheers,", "Thanks,", ""]) + ("\n" if True else "") + FIRST_NAME, f"My work: {link_for(lead)}", "", r.choice(OPT_OUT)]
    lines = [l.lstrip("\n") for l in lines]
    if POSTAL_ADDRESS:
        lines.append(POSTAL_ADDRESS)
    subject, body = for_niche(subject, lead), for_niche("\n".join(lines), lead)
    return subject, body.replace("{title}", title)  # titles go in after the game swap, unchanged


def compose(lead):
    """(subject, body) for the first email, shaped like a personal note (see personal_shape). Your own wording from the
    dashboard (Controls, Email wording) replaces it for that line of work when switched on."""
    subject, body = compose_checked(lead)
    body = personal_shape(body)
    mine = custom_wording(lead, "body", subject, body)
    return mine or (subject, body)


# ---- Your own wording, saved in the dashboard (Controls, Email wording; encrypted HQ_STATE under "wording"):
# {"<line>": {"on": true, "subject": "...", "body": "...", "followup": "..."}}. Placeholders: {name} (their name, or
# "there"), {thing} (their game, channel or business), {link} (the right portfolio page for this pitch), {me} (your name).
_WORDING = {"at": 0.0, "v": {}, "off": False}
WORDING_OPT_OUT = re.compile(r"won'?t (email|write|follow|message)|reply (no|stop)|not (relevant|for you)|let me know and i", re.I)


def wording():
    if _WORDING["off"]:
        return {}
    if time.time() - _WORDING["at"] > 300:
        try:
            import hq_state
            _WORDING["v"] = hq_state.load().get("wording") or {}
        except Exception:
            _WORDING["v"] = {}
        _WORDING["at"] = time.time()
    return _WORDING["v"]


def custom_wording(lead, part, subject, built):
    """(subject, body) in your own words for this lead's line of work, or None to keep the built-in email."""
    if lang_of(lead):
        return None   # emails in other languages stay as written
    w = wording().get(lead_line(lead)) or {}
    text = str(w.get(part) or "").strip()
    if not w.get("on") or not text:
        return None
    m = re.search(r"https?://\S+", built or "")
    name = clean_name(lead)
    vals = {"name": name or "there", "thing": name or (lead.get("game") or "your project"),
            "link": m.group(0).rstrip(".,)") if m else PORTFOLIO, "me": FIRST_NAME}
    fill = lambda t: re.sub(r"\{(name|thing|link|me)\}", lambda x: vals[x.group(1)], t)
    body = fill(text).replace("\r", "")
    if not WORDING_OPT_OUT.search(body):
        body += "\n\n" + OPT_OUT[_rng(lead).randrange(len(OPT_OUT))]   # every email keeps a way to say no
    subj = fill(str(w.get("subject") or "").strip()) if part == "body" and str(w.get("subject") or "").strip() else subject
    return subj, body


def personal_shape(body):
    """Gmail sorts mail by how it reads: a pitch, then a "My work:" link line and an opt-out line under the signature is the
    shape of marketing mail. This puts the link inside the last sentence (or its own short line) and the opt-out before the
    sign-off, so the email ends with the name, like a note from a person."""
    blocks = [b for b in body.split("\n\n")]
    url, optout, out = None, None, []
    for b in blocks:
        keep = []
        for line in b.split("\n"):
            t = line.strip()
            if t.startswith("My work: "):
                url = t[len("My work: "):]
            elif t in OPT_OUT:
                optout = t
            elif POSTAL_ADDRESS and t == POSTAL_ADDRESS:
                pass
            else:
                keep.append(line)
        if any(x.strip() for x in keep):
            out.append("\n".join(keep))
    sig = next((i for i in range(len(out) - 1, -1, -1) if out[i].split("\n")[-1].strip() == FIRST_NAME), None)
    if sig is None or sig == 0:
        return body
    if url:
        main = out[sig - 1]
        new = re.sub(r" (?:in|via) the (?:portfolio )?link below\.?", f" here: {url}", main)
        if new != main:
            out[sig - 1] = new
        else:
            out.insert(sig, f"Some of my recent work: {url}")
            sig += 1
    if optout:
        out.insert(sig, optout)
    return "\n\n".join(out)


def compose_checked(lead):
    """(subject, body) for the first email, with the portfolio link checked against what the email offers: an AI video
    pitch links the AI video page, a VTuber pitch the characters, a development pitch the game dev page, and so on."""
    subject, body = _compose(lead)
    try:
        from portfolio_pages import offer_page, url
        m = re.search(r"(My work: )(\S+)", body)
        want = offer_page(re.sub(r"My work: \S+", "", body))
        if m and want and want[0] not in m.group(2):
            ref = lead_ref(lead.get("email", ""))
            fixed = url(PORTFOLIO, want[0], want[1], ref if ref and TRACK_LINKS else "")
            print(f"link corrected for {mask(lead.get('email', ''))}: {m.group(2).split('/')[-1].split('?')[0]} -> {want[0]}")
            body = body.replace(m.group(0), m.group(1) + fixed, 1)
    except Exception as e:
        print(f"link check skipped ({type(e).__name__})")
    return subject, body


def _compose(lead):
    """(subject, body) for the first email. Same lead always gets the same email, different leads differ."""
    if kind_of(lead) == "FORUM":
        return compose_forum(lead)
    if kind_of(lead) == "GAMEDEV":
        return compose_gamedev(lead)
    if kind_of(lead) == "THREED":
        return compose_3d(lead)
    if lang_of(lead) and kind_of(lead) == "YT":
        return compose_lang(lead)
    if is_small(lead):
        return compose_small(lead)
    kind, name = kind_of(lead), clean_name(lead)
    r = _rng(lead)
    subject = _fill(r.choice(SUBJECTS[kind]), name)
    if not name and subject in ("", "your team"):
        subject = "quick question"
    if not (name and subject.startswith(name)):  # never change the case of a name
        subject = subject[0].lower() + subject[1:] if r.random() < 0.6 else subject[0].upper() + subject[1:]
    question = r.choice(QUESTION[kind])
    lines = [_fill(r.choice(GREETINGS[kind]), name), ""]
    para = [_fill(r.choice(CONTEXT[kind]), name), r.choice(WHO_I_AM[kind])]
    if r.random() < 0.5:
        lines += [" ".join(para), "", question]
    else:
        lines += [para[0], "", para[1] + " " + question]
    sample = r.choice(SERVER_OFFER) if kind == "SERVER" else r.choice(SAMPLE)
    if sample:
        lines[-1] += " " + sample
    sign = r.choice(SIGNOFF)
    lines += ["", (sign + "\n" + FIRST_NAME) if sign else FIRST_NAME, f"My work: {link_for(lead)}"]
    lines += ["", r.choice(OPT_OUT)]
    if POSTAL_ADDRESS:
        lines.append(POSTAL_ADDRESS)
    return for_niche(subject, lead), for_niche("\n".join(lines), lead)


# Follow-ups show something new: a second sample, different from the one in the first email, with one line about it.
#   first link (page#section) -> (second page, section, the line in the follow-up)
SECOND_SAMPLE = {
    "ai-video.html#drinks": ("ai-video.html", "ugc", "Here are a few creator-style food ads we made too (ice cream, nachos, a yogurt bowl), the kind that run on TikTok and Reels:"),
    "ai-video.html#ugc": ("ai-video.html", "spots", "Here's a short product reveal we made for an energy drink, in case a cleaner style suits you better:"),
    "ai-video.html#spots": ("ai-video.html", "ugc", "Here are some creator-style ads too, with a presenter and the product in hand:"),
    "ai-video.html#vertical": ("ai-video.html", "cinematic", "Here are a few cinematic scenes we made as well, for a bigger look:"),
    "ai-video.html#cinematic": ("ai-video.html", "stories", "Here are a couple of short animated stories we made too, scripted and cut end to end:"),
    "ai-video.html#stories": ("ai-video.html", "cinematic", "Here are some longer cinematic scenes we made as well:"),
    "steam.html#trailers": ("steam.html", "neon-overdrive", "Here's a full store-art set we made too: capsules, library hero, logo and a 16-second trailer:"),
    "characters.html#models": ("characters.html", "rigged2d", "Here are a few rigged 2D models we made too, moving and ready to stream with:"),
    "3d.html#product": ("3d.html", "realistic", "Here are some ray-traced renders as well, one bottle in three colourways among them:"),
    "3d.html#minis": ("3d.html", "environment", "Here's an asset kit and a stylised town we built too:"),
    "dev.html#games": ("dev.html", "more", "Here are six more projects we've built, from an open-world prototype to a racing game:"),
    "animation.html#showcase": ("animation.html", "videos", "Here are a few finished clips too, start to finish:"),
    "animation.html#videos": ("animation.html", "showcase", "Here's more of our combat, VFX and cinematic animation:"),
    "games.html#work": ("thumbnails.html", "process", "Here's how one of our thumbnails is built, step by step:"),
    "minecraft.html#work": ("minecraft.html", "builds", "Here are a few build videos we made for Shorts and Reels too:"),
    "thumbnails.html#work": ("thumbnails.html", "process", "Here's how one of our thumbnails is built, step by step:"),
}
VTUBER_SECOND = ("characters.html", "rigged2d", "Here are a few rigged models we made too, moving and ready to stream with:")
GAME_CHAR_SECOND = ("animation.html", "showcase", "Here are some of our characters animated as well: combat, rig tests and VFX:")


def second_sample(lead):
    """(line, link) for the follow-up: a sample the first email didn't show. None when there is nothing new to show."""
    from portfolio_pages import url
    link = link_for(lead)
    first = link.split("/")[-1].split("#")[0].split("?")[0]
    anchor = link.split("#")[1] if "#" in link else ""
    key = first + ("#" + anchor if anchor else "")
    pick = SECOND_SAMPLE.get(key)
    if key == "characters.html#models" and lead.get("niche") not in ("vtuber",):
        pick = GAME_CHAR_SECOND
    if not pick:
        return None
    page, sec, line = pick
    return line, url(PORTFOLIO, page, sec)


def compose_followup(lead):
    """The follow-up email, with a second sample the first email didn't show (see SECOND_SAMPLE), or your own follow-up
    wording from the dashboard for that line of work."""
    subject, text = _compose_followup_built(lead)
    return custom_wording(lead, "followup", subject, text) or (subject, text)


def _compose_followup_built(lead):
    subject, text = _compose_followup(lead)
    if lang_of(lead):
        return subject, text   # follow-ups in other languages stay as written
    try:
        extra = second_sample(lead)
    except Exception:
        extra = None
    if not extra:
        return subject, text
    blocks = text.split("\n\n")
    sig = next((i for i in range(len(blocks) - 1, -1, -1) if blocks[i].split("\n")[-1].strip() == FIRST_NAME), None)
    if sig is None:
        return subject, text
    blocks.insert(sig, f"{extra[0]} {extra[1]}")
    return subject, "\n\n".join(blocks)


def _compose_followup(lead):
    if kind_of(lead) == "THREED":
        r = _rng(lead, "followup-3d")
        what = {"aivideo": "video", "vtuber": "a new model", "characters": "character work", "minis": "new sculpts", "product": "product visuals"}.get(lead.get("niche"), "3D work")
        text = r.choice(["Following up on my note in case it got buried. Happy to send a quote if you have something coming up.",
                         f"Just checking back on my message. If {what} is on your list this month, I'd be glad to help."])
        text += "\n\n" + r.choice(["Cheers,", "Thanks,"]) + "\n" + FIRST_NAME + "\n\n" + r.choice(OPT_OUT) + (("\n" + POSTAL_ADDRESS) if POSTAL_ADDRESS else "")
        subj = lead.get("sent_subject") or "quick question"
        return ("Re: " + subj) if not subj.lower().startswith("re:") else subj, text
    if kind_of(lead) == "GAMEDEV":
        return compose_followup_gamedev(lead)
    if lang_of(lead) and kind_of(lead) == "YT":
        return compose_followup_lang(lead)
    kind = kind_of(lead)
    r = _rng(lead, "followup")
    question = r.choice(QUESTION.get(kind) or QUESTION["CREATOR"])
    body = r.choice(FORUM_FOLLOW) if kind == "FORUM" else r.choice(FOLLOW_SMALL) if is_small(lead) else r.choice(FOLLOW_UPS).format(question=question)
    sign = r.choice(FU_SIGN)
    text = body + "\n\n" + ((sign + "\n" + FIRST_NAME) if sign else FIRST_NAME)
    text += "\n\n" + r.choice(OPT_OUT) + (("\n" + POSTAL_ADDRESS) if POSTAL_ADDRESS else "")
    subj = lead.get("sent_subject") or "quick question"
    return ("Re: " + subj) if not subj.lower().startswith("re:") else subj, for_niche(text, lead)


SPAM_WORDS = re.compile(r"\b(guarantee[d]?|discount|offer|deal|limited time|act now|click|buy|cheap|"
                        r"\$\d|100%|risk[- ]free|winner|urgent|gratis|gr[aá]tis|gratuit|garantizado|garantido|garanti|promo[cç][aã]o|"
                        r"promoci[oó]n|descuento|desconto|remise|urgente|haz clic|clique aqui|cliquez)\b|!!|https?://|www\.", re.I)


def lint(subject, body):
    """Problems that would make an email look like bulk mail. Empty list = fine."""
    probs = []
    words = len(re.findall(r"\w+", body))
    cjk = len(re.findall(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", body))
    if cjk > 40:
        words = 25 + cjk // 4   # Japanese has no spaces: about 3 to 4 characters make one word
    own = PORTFOLIO.split("//")[-1].split("/")[0]   # your own portfolio link is the one link allowed
    if SPAM_WORDS.search(subject + " " + re.sub(r"(https?://)?" + re.escape(own) + r"\S*", "", body)):
        probs.append("spam word or link")
    if not 25 <= words <= 140:
        probs.append(f"{words} words")
    if (subject.isupper() and len(subject.split()) > 2) or len(subject) > 60:
        probs.append("subject")
    return probs


# =========================================================================== state, telegram
def load_leads():
    try:
        with open(os.path.join(STATE_DIR, "email_leads.json")) as f:
            return json.load(f)
    except Exception:
        return []


def save_leads(leads):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = os.path.join(STATE_DIR, "email_leads.json.tmp")
    with open(tmp, "w") as f:
        json.dump(leads, f, indent=1)
    os.replace(tmp, os.path.join(STATE_DIR, "email_leads.json"))


def telegram(text):
    if DRY or not (TG_TOKEN and TG_CHAT):
        print("(telegram) " + text + "\n")
        return
    import urllib.parse
    import urllib.request
    time.sleep(0.6)
    data = urllib.parse.urlencode({"chat_id": TG_CHAT, "text": text[:3900], "disable_web_page_preview": "true"}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", data=data, timeout=30)
    except Exception as e:
        print(f"telegram failed: {e}")


def now():
    return datetime.now(timezone.utc)


DAY_SHIFT = int(os.getenv("DAY_SHIFT_HOURS", "1") or 1)   # the sending day runs on Lagos time (UTC+1): it starts at 12 am in Lagos


def today_key():
    """Today's date in Lagos: daily limits and counts reset at midnight Lagos time, not midnight UTC."""
    return (now() + timedelta(hours=DAY_SHIFT)).date().isoformat()


def day_of(stamp):
    """The Lagos date of a saved UTC time stamp ("2026-12-14T23:30:00+00:00" is 15 Dec in Lagos)."""
    try:
        t = datetime.fromisoformat(str(stamp))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return (t + timedelta(hours=DAY_SHIFT)).date().isoformat()
    except Exception:
        return str(stamp or "")[:10]


def mask(e):
    u, _, d = (e or "").partition("@")
    return (u[:2] + "***@" + d) if d else "***"


# =========================================================================== mailbox
def pick_mailbox(svc):
    accounts = [a["email"] for a in svc.get_all_accounts()]
    wanted = os.getenv("ROBLOX_MAILBOX", "").strip().lower()
    if not wanted:
        try:
            from services import load_mailbox_map
            wanted = (load_mailbox_map().get("render_3d") or "").lower()
        except Exception:
            wanted = ""
    for a in accounts:
        if a.lower() == wanted:
            return a
    return accounts[0] if accounts and not wanted else None


MAILBOX_WARM_START = int(os.getenv("MAILBOX_WARM_START", "10") or 10)   # a new mailbox's first day
MAILBOX_WARM_STEP = int(os.getenv("MAILBOX_WARM_STEP", "3") or 3)      # added each day after that
MAILBOX_MAX = int(os.getenv("MAILBOX_MAX", "100") or 100)              # an extra mailbox never sends more than this a day


def sending_boxes(svc, primary):
    """Your main mailbox plus the extra ones on the same domain (MAILBOX_2_JSON and on). Every connected
    mailbox may send, including admin@ (it also sends the digital-marketer buyer emails; the tracks share
    one daily budget per mailbox, see mailbox_ledger.py). An address that logs in through the same account
    as another one (an alias) shares that account's limit, so it adds nothing and is left out."""
    off = {x.strip().lower() for x in os.getenv("ROBLOX_MAILBOXES_OFF", "").split(",") if x.strip()}
    login = lambda a: str(((svc.accounts.get(a) or {}).get("cfg") or {}).get("user") or a).lower()
    dom = primary.split("@")[-1].lower()
    boxes, logins = [primary], {login(primary)}
    for a, acc in svc.accounts.items():
        if a == primary or acc.get("type") != "smtp" or a.split("@")[-1].lower() != dom or a.lower() in off:
            continue
        if login(a) in logins:
            print(f"{mask(a)} logs in through the same account as another mailbox: not used as an extra sender")
            continue
        logins.add(login(a))
        boxes.append(a)
    return boxes


def box_caps(boxes, primary):
    """Daily limit per mailbox. The main one uses ROBLOX_DAILY_CAP; a new one starts at 10 a day and adds 3 a day
    up to MAILBOX_MAX. The marketers mailbox (admin@) is not new: it has been sending buyer emails, so its
    warm-up is seeded from that line's first day and its cap is at least the marketers cap for today --
    otherwise unreserving it would reset it to 10 a day and the shared budget would strangle both tracks."""
    path = os.path.join(STATE_DIR, "mailboxes.json")
    try:
        seen = json.load(open(path))
    except Exception:
        seen = {}
    today = now().date()
    caps = {}
    for b in boxes:
        if b == primary:
            caps[b] = todays_cap()
            continue
        first = seen.setdefault(b, today.isoformat())
        mk_cap = None
        if marketers_box(b):
            try:
                import mailbox_ledger
                mk_first = mailbox_ledger.marketers_first_day()
                if mk_first and mk_first < first:
                    first = seen[b] = mk_first   # it was already sending as the buyer mailbox
                mk_cap = mailbox_ledger.marketers_cap_today()
            except Exception:
                mk_cap = None
        days = (today - datetime.fromisoformat(first).date()).days
        caps[b] = max(1, min(MAILBOX_MAX, MAILBOX_WARM_START + MAILBOX_WARM_STEP * max(0, days)))
        if mk_cap:
            caps[b] = max(caps[b], mk_cap)
    if not DRY:
        os.makedirs(STATE_DIR, exist_ok=True)
        json.dump(seen, open(path, "w"))
    return caps, seen


def box_used_today(leads, box, primary, login=""):
    """All-track sends today from this mailbox: studio leads in hand plus every other track's
    sends from the shared ledger (marketers, general, author). Manual Send-now sends merged into
    `leads` are already in the studio count, so the ledger side excludes roblox+manual."""
    own = sent_by(leads, box, primary)
    try:
        import mailbox_ledger
        external = mailbox_ledger.external_count([box, login], exclude_sources={"roblox", "manual"})
    except Exception:
        external = 0
    return own + external, external


def sent_by(leads, box, primary):
    today = today_key()
    return sum(1 for l in leads if l.get("sender", primary) == box and l.get("sent_at") and day_of(l["sent_at"]) == today) + \
        sum(1 for l in leads if l.get("sender", primary) == box and l.get("followup_at") and day_of(l["followup_at"]) == today)


def inbox_matches(svc, leads, boxes, days=None):
    """{id(lead): (status, text)} for leads whose reply or bounce came in the last few days, one inbox read per mailbox."""
    days = days or int(os.getenv("REPLY_CHECK_DAYS", "4") or 4)
    out = {}
    for b in boxes:
        acc = svc.accounts.get(b) or {}
        if acc.get("type") != "smtp":
            continue
        mine = [l for l in leads if l.get("sender") == b and l.get("status") in ("sent", "followed_up")]
        if not mine:
            continue
        try:
            from sender import smtp_mailbox
            t0 = time.time()
            msgs = smtp_mailbox.inbound_since(acc["cfg"], b, days)
        except Exception as e:
            print(f"inbox check failed for {mask(b)}: {type(e).__name__}")
            continue
        by_mid = {}
        for l in mine:
            for k in ("message_id", "thread_id"):
                if l.get(k):
                    by_mid[str(l[k]).strip().strip("<>").lower()] = l
        by_mail = {(l.get("email") or "").lower(): l for l in mine}
        for msg in msgs:   # oldest first, so a lead's newest message wins
            frm = (msg.get("from") or "").lower()
            addr = (email_utils_addr(frm) or "").lower()
            ids = re.findall(r"<([^>]+)>", f"{msg.get('in_reply_to', '')} {msg.get('references', '')}".lower())
            lead = next((by_mid[i] for i in ids if i in by_mid), None)
            bounce = "mailer-daemon" in frm or "postmaster" in frm
            if lead is None and bounce:   # bounces quote our Message-ID or the address in their text
                body = (msg.get("text") or "").lower()
                lead = next((l for k, l in by_mid.items() if k and k in body), None) or \
                    next((l for e, l in by_mail.items() if e and e in body), None)
            if lead is None and not bounce:
                lead = by_mail.get(addr)
            if lead is not None:
                out[id(lead)] = ("bounced", "") if bounce else ("replied", msg.get("text") or "")
        print(f"inbox check {mask(b)}: {len(msgs)} recent messages, {sum(1 for l in mine if id(l) in out)} replies or bounces, {time.time() - t0:.0f}s")
    return out


def answered_from_mail(svc, leads, boxes):
    """Replies you answered straight from Gmail: the mailbox's Sent folder has mail to them after their reply.
    Marks answered_at, so the dashboard Inbox stops showing them as waiting."""
    waiting = [l for l in leads if l.get("replied_at") and not l.get("answered_at") and l.get("sender") in boxes]
    if not waiting:
        return
    days = int(os.getenv("ANSWER_CHECK_DAYS", "30") or 30)
    from sender import smtp_mailbox
    for b in {l["sender"] for l in waiting}:
        acc = svc.accounts.get(b) or {}
        if acc.get("type") != "smtp":
            continue
        try:
            sent = smtp_mailbox.sent_since(acc["cfg"], b, days)
        except Exception as e:
            print(f"sent-folder check failed for {mask(b)}: {type(e).__name__}")
            continue
        last = {}
        for m in sent:
            last[m["to"]] = max(last.get(m["to"], ""), m["date"] or "")
        n = 0
        for l in waiting:
            when = last.get((l.get("email") or "").lower(), "")
            if l["sender"] == b and when and when[:16] >= str(l["replied_at"])[:16]:
                l["answered_at"] = when
                n += 1
        print(f"sent-folder check {mask(b)}: {len(sent)} sent, {n} replies already answered from Gmail")


def email_utils_addr(header):
    import email.utils
    return email.utils.parseaddr(header or "")[1]


def thread_status(svc, mailbox, lead):
    """'replied', 'bounced' or '' for a lead already emailed. Replies come back with their text."""
    acc = svc.accounts.get(mailbox)
    if not acc or not lead.get("thread_id"):
        return "", ""
    try:
        if acc.get("type") == "smtp":
            from sender import smtp_mailbox
            got = smtp_mailbox.latest_inbound(acc["cfg"], mailbox, lead.get("message_id") or lead["thread_id"],
                                              [lead["email"]])
            if not got:
                return "", ""
            frm = got["from"].lower()
            if "mailer-daemon" in frm or "postmaster" in frm:
                return "bounced", ""
            return "replied", got["text"]
        th = acc["service"].users().threads().get(userId="me", id=lead["thread_id"], format="full").execute()
        for m in th.get("messages", [])[1:]:
            headers = {h["name"].lower(): h["value"] for h in m.get("payload", {}).get("headers", [])}
            frm = headers.get("from", "").lower()
            if mailbox.lower() in frm:
                continue
            if "mailer-daemon" in frm or "postmaster" in frm:
                return "bounced", ""
            return "replied", m.get("snippet", "")
    except Exception as e:
        print(f"thread check failed for {mask(lead['email'])}: {type(e).__name__}")
    return "", ""


def promised(lead):
    """The sample the first email offered, so you deliver exactly that."""
    body = lead.get("sent_body") or compose(lead)[1]
    for line in body.split("\n"):
        if re.search(r"on me|no charge|no strings|examples|samples|for free|one's free", line):
            return line.strip()
    return ""


DASHBOARD_URL = os.getenv("DASHBOARD_URL", "https://portfolio.iffystudio.site/dashboard.html")


def reply_where(l):
    """'Brazil (guessed from the email address) · Portuguese · found through YouTube' for the reply alert."""
    bits = []
    try:
        import dashboard_stats
        code, cname, guessed = dashboard_stats.place(l)
        if cname:
            bits.append(cname + (" (guessed from the email address)" if guessed else ""))
        bits.append(dashboard_stats.LANG_NAMES.get(l.get("lang") or "en", l.get("lang") or "English"))
        import lead_report
        bits.append("found through " + lead_report.where(l)[0])
    except Exception:
        pass
    return " · ".join(b for b in bits if b)


def reply_buttons(l):
    import hq_state
    return [("Open in Scouting HQ", f"{DASHBOARD_URL}?tab=inbox&lead={hq_state.lid(l['email'])}")]


def reply_alert(l, text, mailbox):
    lines = [f"REPLY from [{niche_of(l).title()}] {l.get('channel') or l['email']} ({l['email']}):"]
    where = reply_where(l)
    if where:
        lines.append(where)
    lines += ["", (text or "").strip()[:1500], ""]
    if lang_of(l):
        lines += [f"Language: {LANG_PACK[l['lang']]['name']}. Paste their reply to Claude to get it translated and a reply drafted in their language.", ""]
    p = promised(l)
    if p:
        lines += ["What you offered them:", p, ""]
    vid = l.get("latest_video_id")
    if vid:
        lines += [f"Their latest video: {l.get('latest_title', '')}", f"https://www.youtube.com/watch?v={vid}",
                  f"Current thumbnail (the BEFORE): https://i.ytimg.com/vi/{vid}/maxresdefault.jpg", ""]
    elif l.get("url"):
        lines += [f"Their page: {l['url']}", ""]
    subs = l.get("subscribers")
    if isinstance(subs, int):
        lines.append(f"{subs:,} subscribers")
    lines += [f"Make the sample in Thumbnail Forge: {FORGE_URL}",
              f"Reply from {mailbox}, ideally within a few hours. No more automatic emails go to them."]
    return "\n".join(lines)


_verifier = None
_dns_ok = None
UNVERIFIED = 0   # free-mail leads held back this run because MillionVerifier gave no verdict
STRICT_FREE_MAIL = os.getenv("STRICT_FREE_MAIL", "0") == "1"   # off: Gmail/Yahoo/Hotmail go out on the free basic check (no paid verifier needed)


def mv_credits():
    """MillionVerifier credits left, or None when there is no key or it can't be read."""
    key = os.getenv("MILLION_VERIFIER_API_KEY", "")
    if not key:
        return None
    import urllib.request
    try:
        with urllib.request.urlopen(f"https://api.millionverifier.com/api/v3/credits?api={key}", timeout=15) as r:
            return int(json.load(r).get("credits"))
    except Exception as e:
        print(f"MillionVerifier credits not read ({type(e).__name__})")   # never print the URL: it holds the key
        return None


def dns_works():
    global _dns_ok
    if _dns_ok is None:
        try:
            import dns.resolver
            _dns_ok = len(dns.resolver.resolve("gmail.com", "MX", lifetime=8)) > 0
        except Exception:
            _dns_ok = False
        print(f"DNS check: {'working' if _dns_ok else 'NOT working, mail server checks skipped'}")
    return _dns_ok


MAIN_PROVIDERS = ("gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "live.com", "msn.com",
                  "aol.com", "proton.me", "protonmail.com", "gmx.com", "yandex.com", "mail.com", "me.com")


def typo_domain(email):
    """True for a mistyped big-provider domain (gmai.com, gmial.com, gmail.co, hotmial.com): these bounce or hit spam traps."""
    dom = (email or "").lower().rsplit("@", 1)[-1]
    if dom in MAIN_PROVIDERS or "." not in dom:
        return False
    def dist(a, b):
        # Damerau-Levenshtein distance of at most 1 is enough here
        if abs(len(a) - len(b)) > 1:
            return 2
        i = 0
        while i < min(len(a), len(b)) and a[i] == b[i]:
            i += 1
        if a[i:] == b[i:]:
            return 0
        if a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]:
            return 1
        if len(a) == len(b) and a[i] == b[i + 1:i + 2] and a[i + 1:i + 2] == b[i] and a[i + 2:] == b[i + 2:]:
            return 1
        return 2
    return any(dist(dom, p) == 1 for p in MAIN_PROVIDERS)


ROLE_LOCAL = re.compile(r"^(no-?reply|do-?not-?reply|donotreply|mailer-daemon|postmaster|hostmaster|webmaster|abuse|privacy|"
                        r"legal|dmca|copyright|unsubscribe|bounces?|returns?|refunds?|billing|invoices?|accounts?payable|"
                        r"orders?|shipping|careers|jobs|recruit(ing|ment)?|hr|root|admin|test|example|email|user|name|"
                        r"yourname|your\.?email|firstname|first\.last)$", re.I)
JUNK_DOMAIN = re.compile(r"(^|\.)(example\.(com|org|net)|domain\.com|email\.com|yourdomain\.\w+|yoursite\.\w+|mysite\.com|"
                         r"sentry\.io|wixpress\.com|sentry\.wixpress\.com|godaddy\.com|squarespace\.com|shopify\.com|"
                         r"myshopify\.com|mailchimp\.com|sendgrid\.net|wordpress\.com|wix\.com|weebly\.com|"
                         r"placeholder\.\w+|test\.com|sample\.com)$", re.I)


BIZ_NOISE = re.compile(r"\b(the|inc|llc|ltd|limited|co|corp|company|gmbh|studios?|games?|official|shop|store|team|group|"
                       r"entertainment|media|interactive|productions?|llp|plc|sa|srl)\b", re.I)
SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu"}


def site_root(host):
    """'shop.brand.co.uk' -> 'brand', 'www.brand.com' -> 'brand' (one company across sub-domains and countries)."""
    parts = [p for p in re.sub(r"^(https?://)?(www\.)?", "", (host or "").lower()).split("/")[0].split(".") if p]
    if len(parts) < 2:
        return ""
    if len(parts) >= 3 and parts[-2] in SECOND_LEVEL and len(parts[-1]) == 2:
        return parts[-3]
    return parts[-2]


def business_keys(lead):
    """Keys that identify the company behind a lead, whatever address or page it was found through."""
    keys = set()
    e = (lead.get("email") or "").lower()
    dom = e.split("@")[-1] if "@" in e else ""
    hosts = [lead.get("channel_id") or "", lead.get("url") or ""] + ([dom] if dom and dom not in FREE_DOMAINS else [])
    for h in hosts:
        if "." in h and not any(p in h for p in ("youtube.", "kickstarter.", "steampowered.", "roblox.", "reddit.", "etsy.",
                                                 "patreon.", "linktr.ee", "carrd.co", "itch.io", "twitch.", "x.com", "twitter.")):
            r = site_root(h)
            if len(r) >= 4:
                keys.add("site:" + r)
    name = re.sub(r"[^a-z0-9 ]", " ", BIZ_NOISE.sub(" ", (lead.get("channel") or lead.get("game") or "").lower()))
    name = re.sub(r"\s+", "", name)
    if len(name) >= 6 and not GENERIC_NAMES.match(lead.get("channel") or ""):
        keys.add("name:" + name)
    return keys


def address_problem(email_addr):
    """Why an address shouldn't be emailed, from the address alone (free, no network), or "".
    Catches what bounced or wasted emails before: scraped junk, platform addresses, addresses that reach no person."""
    e = (email_addr or "").strip().lower()
    if e.count("@") != 1:
        return "not an email address"
    local, dom = e.split("@")
    if re.search(r"\.(png|jpe?g|gif|webp|svg|css|js|ico|pdf)$", dom) or re.search(r"@\d+x\.", e):
        return "scraped from an image or file name, not an address"
    if re.fullmatch(r"[0-9a-f]{20,}", local) or "%" in e or "u003" in e or "\\" in e:
        return "scraped code, not an address"
    if JUNK_DOMAIN.search(dom):
        return "a placeholder or website-builder address, not the business"
    if ROLE_LOCAL.match(local):
        return "an address that reaches no person (no-reply, billing, legal...)"
    if len(local) > 40 or ".." in e or local.startswith(".") or local.endswith("."):
        return "malformed address"
    return ""


def verify_address(lead):
    """(ok, reason). Syntax, disposable domains and a DNS mail check always; MillionVerifier too when its key is
    set, and then only addresses it calls valid are emailed. The verdict is kept on the lead."""
    global _verifier
    prob = address_problem(lead.get("email", ""))
    if prob:
        return False, prob
    if typo_domain(lead.get("email", "")):
        return False, "mistyped provider domain"
    free = (lead.get("email") or "").split("@")[-1].lower() in FREE_DOMAINS
    if lead.get("verdict") == "valid" and (lead.get("verdict_by") == "millionverifier" or not free):
        return True, "valid"
    try:
        import asyncio
        if _verifier is None:
            from verifier.email_verifier import EmailVerifier
            _verifier = EmailVerifier()
        res = asyncio.run(_verifier.verify(lead["email"]))
    except Exception as e:
        print(f"verify failed for {mask(lead['email'])}: {type(e).__name__}")
        return False, "could not verify"
    if res.get("reason") == "no_mx_records" and not dns_works():
        return True, "DNS unavailable here, address not checked"  # never block everyone because DNS is down
    by_mv = str(res.get("reason", "")).startswith("millionverifier")
    if free and not by_mv and STRICT_FREE_MAIL:
        # Gmail, Yahoo, Hotmail...: the domain always accepts mail, so only MillionVerifier can tell a dead address.
        # No verdict (credits used up, or no key): keep the lead for later instead of risking a bounce.
        global UNVERIFIED
        UNVERIFIED += 1
        return None, "free-mail address not confirmed by MillionVerifier (credits?)"
    lead["verdict"] = res.get("verdict")
    lead["verdict_by"] = "millionverifier" if by_mv else "basic"
    strict = bool(os.getenv("MILLION_VERIFIER_API_KEY"))
    if res.get("verdict") == "valid":
        return True, res.get("reason", "valid")
    if res.get("verdict") == "catchall" and not strict:
        return True, "catch-all domain"
    return False, f"{res.get('verdict')}: {res.get('reason', '')}"


def sent_today(leads):
    today = today_key()
    return sum(1 for l in leads if l.get("sent_at") and day_of(l["sent_at"]) == today) + \
        sum(1 for l in leads if l.get("followup_at") and day_of(l["followup_at"]) == today)


# =========================================================================== domain check
def domain_report(mailbox):
    """SPF, DKIM and DMARC for the sending domain. These decide whether Gmail trusts the mail at all."""
    domain = mailbox.split("@", 1)[1].lower()
    if domain in ("gmail.com", "googlemail.com"):
        return domain, True, "Sending from a Gmail address: Google signs it, nothing to set up."
    try:
        import dns.resolver
    except ImportError:
        return domain, True, "dnspython missing, domain not checked"

    def txt(name):
        try:
            return [b"".join(r.strings).decode("utf-8", "ignore") for r in dns.resolver.resolve(name, "TXT", lifetime=10)]
        except Exception:
            return []
    spf = [t for t in txt(domain) if t.lower().startswith("v=spf1")]
    dmarc = [t for t in txt("_dmarc." + domain) if t.lower().startswith("v=dmarc1")]
    dkim_sel = [sel for sel in ("default", "mail", "dkim", "selector1", "selector2", "google", "k1", "s1", "zoho", "x")
                if any("p=" in t for t in txt(f"{sel}._domainkey.{domain}"))]
    ok = bool(spf) and bool(dmarc) and bool(dkim_sel)
    lines = [f"Domain check for {domain}:",
             f"SPF: {'OK  ' + spf[0][:120] if spf else 'MISSING'}",
             f"DKIM: {'OK (selector ' + ', '.join(dkim_sel) + ')' if dkim_sel else 'NOT FOUND on common selectors'}",
             f"DMARC: {'OK  ' + dmarc[0][:120] if dmarc else 'MISSING'}"]
    if not ok:
        lines.append("Gmail sends mail without these to spam far more often. In your hosting panel (cPanel: "
                     "Email Deliverability, click Repair) turn on SPF and DKIM, and add a TXT record named _dmarc "
                     "with the value  v=DMARC1; p=none; rua=mailto:" + mailbox)
    return domain, ok, "\n".join(lines)



FREE_DOMAINS = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "icloud.com", "me.com",
                "proton.me", "protonmail.com", "aol.com", "gmx.com", "gmx.de", "mail.com", "yandex.com", "msn.com", "hotmail.co.uk",
                "yahoo.co.uk", "outlook.fr", "hotmail.fr", "web.de", "qq.com", "163.com", "naver.com", "zoho.com", "mail.ru", "uol.com.br",
                "bol.com.br", "terra.com.br", "orange.fr", "free.fr", "laposte.net", "wanadoo.fr", "libero.it", "seznam.cz"}


def unreal_ready():
    """Game developer emails link to your portfolio, so they only go out once it shows Unreal / Steam / 3D work
    (3 or more pieces in site/works.json with game set to unreal, steam, key-art or 3d), or UNREAL_READY=1."""
    if os.getenv("UNREAL_READY") == "1":
        return True
    try:
        works = json.load(open("site/works.json")).get("work", [])
    except Exception:
        works = []
    if sum(1 for w in works if (w.get("game") or "").lower() in ("unreal", "steam", "key-art", "3d")) >= 3:
        return True
    try:   # the dedicated Steam page: three or more key art pieces or packs
        pieces = [f for f in os.listdir("site/steam/work") if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
        packs = [d for d in os.listdir("site/steam") if os.path.isdir(os.path.join("site/steam", d)) and d != "work"]
    except Exception:
        return False
    return (len(pieces) + len(packs)) >= 3 and os.path.exists("site/steam.html")


# =========================================================================== run
def apply_blocks(leads):
    """People and domains blocked in the dashboard: never emailed, and no follow-up if already emailed.
    Unblocking there gives them back on the next run."""
    import suppression
    sets = suppression.load_sets()
    n = 0
    for l in leads:
        hit = suppression.is_suppressed(l.get("email"), sets) or l.get("status") == "opted_out"
        st = l.get("status", "new")
        if hit and st == "new":
            l["status"], l["skip_reason"] = "blocked", "blocked in the dashboard"
            n += 1
        elif hit and st == "sent" and not l.get("no_followup"):
            l["no_followup"] = "dashboard"
            n += 1
        elif not hit and st == "blocked" and l.get("skip_reason") == "blocked in the dashboard":
            l["status"] = "new"
            l.pop("skip_reason", None)
        elif not hit and l.get("no_followup") == "dashboard":
            l.pop("no_followup", None)
    if n:
        print(f"{n} leads blocked from the dashboard")
    if not DRY:
        save_leads(leads)


# Lines of work. Each mailbox handles the lines ticked for it in the dashboard (Controls, Mailboxes).
LINES = ["gamedev", "3d_chars", "art", "3d_other", "aivideo", "youtube", "other"]


def lead_line(l):
    """Which line of work a lead belongs to (decides which mailbox writes to it)."""
    n, k, src = niche_of(l), kind_of(l), l.get("source", "")
    if n == "aivideo":
        return "aivideo"
    if k == "YT":
        return "youtube"
    if src == "forum":
        pt = l.get("post_type") or "DEV"
        if pt in ("DEV", "BUILD"):
            return "3d_chars" if n in ("vtuber", "characters") else "gamedev"
        if pt == "MODEL":
            return "3d_chars"
        return "art"
    if n in ("fivem", "uefn", "discord") or k in ("STUDIO", "AGENCY"):
        return "gamedev"
    if k == "THREED":
        return "3d_chars" if n in ("vtuber", "characters") else "3d_other"
    if k == "GAMEDEV":
        return "art"
    return "other"


# What a new mailbox sends until you change it in the dashboard (Controls, Mailboxes), by the part before the @.
BOX_DEFAULT_LINES = {
    "info": ["aivideo", "3d_other", "art"],   # AI video, miniatures and product renders, game art and trailers
    # admin@ also sends the digital-marketer buyer emails, but it is fully unreserved: by default it
    # handles every studio line and helps out on overflow, sharing one daily budget across tracks.
    # Narrow it (or switch it off) in Controls, Mailboxes if buyer emails should keep more of its day.
    "admin": list(LINES),
}

# The mailbox the digital-marketer line (buying courses, store audits) sends its buyer emails from, by the
# part before the @. It is NOT reserved: studio sending may use it too, and mailbox_ledger.py keeps the
# tracks inside one shared daily budget for it. MARKETERS_BOX only tells that line which mailbox is its.
MARKETERS_BOX = os.getenv("MARKETERS_BOX", "admin").strip().lower()


def marketers_box(addr):
    """True for the mailbox the digital-marketer line sends from (admin@). It may send studio mail too."""
    return bool(MARKETERS_BOX) and str(addr or "").split("@")[0].lower() == MARKETERS_BOX


def reserved_box(addr):
    """Old name, kept for compatibility: nothing is reserved any more, this only identifies admin@."""
    return marketers_box(addr)


def box_role(box, primary):
    return "main" if box == primary else "all tracks" if marketers_box(box) else "studio"


def box_settings(boxes, primary):
    """Per-mailbox settings saved in the dashboard (encrypted HQ_STATE, key "mailboxes"), with sensible defaults:
    the first extra mailbox takes game development and 3D characters, the main one takes the rest and helps out,
    and admin@ (all tracks) handles every line and helps out. admin@ does not take the first-extra slot, so
    unreserving it does not reshuffle the existing mailboxes' lines."""
    import hq_state
    saved = hq_state.load().get("mailboxes") or {}
    extras = [b for b in boxes if b != primary and not marketers_box(b)]
    out = {}
    for b in boxes:
        named = BOX_DEFAULT_LINES.get(b.split("@")[0].lower())
        d = {"on": True, "cap": None, "hours": None, "overflow": b == primary or marketers_box(b),
             "lines": (list(named) if named and b != primary else ["gamedev", "3d_chars"] if extras and b == extras[0] else
                       [x for x in LINES if not (extras and x in ("gamedev", "3d_chars"))] if b == primary else list(LINES))}
        got = saved.get(b) or saved.get(b.lower()) or {}
        d.update({k: v for k, v in got.items() if k in d and v is not None})
        d["lines"] = [x for x in d["lines"] if x in LINES]
        out[b] = d
    return out


def in_window(f, t, hour):
    """Sending hours in UTC. A window can run past midnight UTC: 23 to 22 is midnight to 11 pm in Lagos."""
    f, t = int(f), int(t)
    return f <= hour < t if f < t else (hour >= f or hour < t)


def box_open(cfg, hour):
    h = cfg.get("hours") or [SEND_FROM_HOUR, SEND_TO_HOUR]
    return in_window(h[0], h[1], hour)


BOX_BOUNCE_WINDOW = int(os.getenv("BOX_BOUNCE_WINDOW", "15"))   # last first-emails looked at, per mailbox
DAILY_SHARE = float(os.getenv("DAILY_SHARE", "25") or 25) / 100   # % of each day's emails for small regular-posting creators
MIN_LEAD_SCORE = int(os.getenv("MIN_LEAD_SCORE", "25") or 25)   # waiting leads under this score are held back (job posts never)
BOX_BOUNCE_MAX = int(os.getenv("BOX_BOUNCE_MAX", "2"))         # bounces in that window that slow a warming mailbox
BOX_SLOW_DAY = int(os.getenv("BOX_SLOW_DAY", "5"))             # emails a slowed mailbox still sends that day (it never stops: your rule)


def guard_boxes(leads, boxes, primary, left):
    """A mailbox that is still warming up is fragile: 2 bounces in its last 15 first emails and it rests for the rest
    of the day (and you get told). The main mailbox keeps the overall 10% rule."""
    path = os.path.join(STATE_DIR, "box_pause.json")
    try:
        paused = json.load(open(path))
    except Exception:
        paused = {}
    today = today_key()
    for b in boxes:
        if b == primary:
            continue
        rested = paused.get(b, "") if paused.get(b) != today else ""   # after a rest day, only newer emails count:
        mine = sorted((l for l in leads if l.get("sender") == b and l.get("sent_at") and day_of(l["sent_at"]) > rested),
                      key=lambda l: l["sent_at"])[-BOX_BOUNCE_WINDOW:]   # a resting mailbox sends nothing, so old bounces would pause it for ever
        bounced = sum(1 for l in mine if l.get("status") == "bounced")
        if bounced >= BOX_BOUNCE_MAX:
            done_today = sum(1 for l in leads if l.get("sender") == b and l.get("sent_at") and day_of(l["sent_at"]) == today)
            left[b] = min(left[b], max(0, BOX_SLOW_DAY - done_today))
            print(f"{mask(b)} slowed today to {BOX_SLOW_DAY} emails: {bounced} of its last {len(mine)} emails bounced")
            if paused.get(b) != today and not DRY:
                digest.urgent(f"{b} slowed for today to {BOX_SLOW_DAY} emails: {bounced} of its last {len(mine)} emails bounced. "
                              "A new mailbox loses its reputation fast, so it sends a few, then starts again with a clean count tomorrow.")
                paused[b] = today
    if not DRY:
        os.makedirs(STATE_DIR, exist_ok=True)
        json.dump(paused, open(path, "w"))


def merge_manual(leads):
    """Emails sent with Send now (dashboard) are recorded in manual_sends/sent.json: copy them into the leads."""
    import hq_state
    try:
        manual = json.load(open(os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "sent.json")))
    except Exception:
        return 0
    by = {hq_state.lid(l.get("email", "")): l for l in leads}
    n = 0
    for lid, rec in manual.items():
        l, f, fu = by.get(lid), rec.get("first"), rec.get("followup")
        if not l:
            continue
        if f and l.get("status", "new") == "new":
            l.update(status="sent", sent_at=f["at"], sender=f["sender"], sent_subject=f.get("subject", ""), sent_body=f.get("body", ""),
                     thread_id=f.get("thread_id"), message_id=f.get("message_id"), sent_via="dashboard")
            n += 1
        if fu and l.get("status") == "sent" and not l.get("followup_at"):
            l.update(status="followed_up", followup_at=fu["at"])
            n += 1
    if n:
        print(f"{n} emails sent from the dashboard (Send now) added to the leads")
        if not DRY:
            save_leads(leads)
    return n


_claims = {"at": 0.0, "lids": set()}


def gh_runs(workflow, per_page=10):
    """Recent runs of one of this repo's workflows (empty when the API can't be reached)."""
    repo, tok = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN", "")
    if not (repo and tok):
        return []
    import urllib.request
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs?per_page={per_page}",
                                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
        return json.load(urllib.request.urlopen(req, timeout=15)).get("workflow_runs", [])
    except Exception:
        return []


WAITING = ("queued", "pending", "waiting", "requested")


def urgent_waiting():
    """Scouting used to share this run's lane, so sending stepped aside for it. Scouting now has its own lane and cache
    (scout_sync.py), so sending never waits for it."""
    return False


def send_now_active():
    """A Send now batch from the dashboard is sending: this run pauses so the mailbox never sends twice as fast."""
    return any(r.get("status") in WAITING + ("in_progress",) for r in gh_runs("send_lead.yml", 10)) or test_batch_active()


def test_batch_active():
    """A test batch from the dashboard (Settings, Send a test email) is going: regular sending stops until it ends,
    so the test inboxes see the mailbox exactly as it is, not mixed with a burst of other mail."""
    return any(r.get("status") in WAITING + ("in_progress",) for r in gh_runs("test_email.yml", 5))


def claimed(exclude_run=None, hours=24 * 14):
    """Lead ids that a Send now run (dashboard) is handling, or sent, in the last 14 days: never emailed here too.
    GitHub's own list of runs is the record, so it holds even when two Send now runs saved their notes at once."""
    key = f"{exclude_run}|{hours}"
    if time.time() - _claims.get("at:" + key, 0) < 60:
        return _claims.get(key, set())
    repo, tok = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN", "")
    lids = set()
    if repo and tok:
        import urllib.request
        cutoff = (now() - timedelta(hours=hours)).isoformat()[:19]
        try:
            for page in range(1, 4):
                req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/send_lead.yml/runs?per_page=100&page={page}",
                                             headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
                runs = json.load(urllib.request.urlopen(req, timeout=15)).get("workflow_runs", [])
                for r in runs:
                    if (r.get("created_at") or "")[:19] < cutoff or str(r.get("id")) == str(exclude_run or ""):
                        continue
                    if r.get("status") == "completed" and r.get("conclusion") != "success":
                        continue   # failed or cancelled: nothing (or not everything) was sent; Telegram said which
                    title = r.get("display_title") or r.get("name") or ""
                    if "Send now:" in title:
                        lids |= {x.strip().lower() for x in title.split("Send now:", 1)[1].split(",") if x.strip()}
                if len(runs) < 100 or (runs and (runs[-1].get("created_at") or "")[:19] < cutoff):
                    break
        except Exception as e:
            print(f"Send now runs not checked ({type(e).__name__})")
    _claims[key], _claims["at:" + key] = lids, time.time()
    return lids


def purge_india(leads):
    """Deletes Indian leads that were never emailed (they are not worth emailing); leads already emailed keep their history."""
    try:
        from roblox_scout import is_india
    except Exception:
        return 0
    keep = [l for l in leads if not (l.get("status", "new") in ("new", "skipped", "duplicate", "invalid", "blocked") and not l.get("sent_at") and is_india(l))]
    gone = len(leads) - len(keep)
    if gone:
        leads[:] = keep
        print(f"{gone} Indian leads deleted (never emailed)")
        if not DRY:
            save_leads(leads)
    return gone


def focus_niches():
    """Niches picked in the dashboard (Leads, Coming up next, "Send these first"): their leads go before the others."""
    import hq_state
    try:
        return [str(x) for x in (hq_state.load().get("focus") or {}).get("niches", [])]
    except Exception:
        return []


def sources_off():
    """Lead sources switched off in the dashboard (Leads, Lead sources): their leads are not emailed."""
    import hq_state
    return {str(x) for x in hq_state.load().get("sources_off", [])}


EXTRA_FU = ["Just checking back in on this, as promised. Is it still something you'd like help with?",
            "Checking in again on this. Happy to pick it up whenever it suits you.",
            "Following up as we discussed. Is now a good time to get this moving?"]


def compose_followup_extra(lead):
    """The check-in you scheduled from the dashboard: short, in the same thread."""
    r = _rng(lead, "extra-" + str(len(lead.get("extra_followups") or [])))
    text = r.choice(["Hi,", "Hey,", "Hi again,"]) + "\n\n" + r.choice(EXTRA_FU) + "\n\n" + r.choice(["Thanks,", "Cheers,"]) + "\n" + FIRST_NAME
    text += "\n\n" + r.choice(OPT_OUT) + (("\n" + POSTAL_ADDRESS) if POSTAL_ADDRESS else "")
    subj = lead.get("sent_subject") or "quick question"
    return ("Re: " + subj) if not subj.lower().startswith("re:") else subj, text


def dashboard_followups(svc, leads, boxes, left):
    """Follow-ups scheduled in the dashboard (Inbox, Follow up later). On the day: a Telegram reminder, or, when you
    ticked "email them for me", a short check-in in the same email thread. Each one happens once."""
    import hq_state
    fus = hq_state.load().get("followups") or {}
    if not fus:
        return 0
    by_lid = {hq_state.lid(l.get("email", "")): l for l in leads}
    today = now().date().isoformat()
    path = os.path.join(STATE_DIR, "reminded.json")
    try:
        reminded = set(json.load(open(path)))
    except Exception:
        reminded = set()
    sent = 0
    for lid, f in fus.items():
        l, due = by_lid.get(lid), str(f.get("due") or "")
        if not l or not due or due > today:
            continue
        key = f"{lid}:{due}"
        if f.get("kind") == "email":
            import suppression
            if key in (l.get("extra_followups") or []) or l.get("status") in ("blocked", "bounced", "opted_out", "replied") or l.get("no_followup") or l.get("replied_at") or suppression.is_suppressed(l.get("email")):
                continue
            box = l.get("sender")
            if box not in boxes or left.get(box, 0) <= 0:
                continue   # tried again on the next run
            subject, body = compose_followup_extra(l)
            res = None if DRY else svc.send_email(l["email"], subject, body, from_account_email=box,
                                                  thread_id=l.get("thread_id"), in_reply_to=l.get("message_id"))
            if res or DRY:
                l.setdefault("extra_followups", []).append(key)
                l["extra_followup_at"] = now().isoformat()
                left[box] -= 1
                sent += 1
                print(f"scheduled check-in sent to {mask(l['email'])}")
                if not DRY:
                    save_leads(leads)
        elif key not in reminded:
            name = l.get("channel") or l.get("game") or l.get("name") or l["email"]
            digest.urgent(f"FOLLOW UP today: {name} ({l['email']})" + (f"\nYour note: {f['note']}" if f.get("note") else "")
                          + f"\nLast subject: {l.get('sent_subject', '')}",
                          buttons=[("Open in Scouting HQ", f"{DASHBOARD_URL}?tab=inbox&lead={lid}")])
            reminded.add(key)
    if not DRY:
        os.makedirs(STATE_DIR, exist_ok=True)
        json.dump(sorted(reminded), open(path, "w"))
    return sent


def refresh_dashboard(why="new replies"):
    """Rebuild the dashboard data now (new replies, a finished Send now batch, or a sending run that sent emails)
    instead of waiting for the 6-hourly refresh."""
    repo, tok = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN", "")
    if not (repo and tok):
        return
    import urllib.request
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/portfolio_site.yml/dispatches",
                                     data=json.dumps({"ref": "main"}).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
        urllib.request.urlopen(req, timeout=20)
        print(f"dashboard refresh started ({why})")
    except Exception as e:
        print(f"dashboard refresh not started ({type(e).__name__})")


def run():
    leads = load_leads()
    if PAUSED:
        print("ROBLOX_OUTREACH_PAUSED is true, nothing sent.")
        return
    if not leads:
        digest.add("Outreach", "No email leads saved yet. The scout runs first, then emails start.")
        return
    import logging
    class _LoginErrors(logging.Handler):
        count = 0
        def emit(self, record):
            if "Could not load account" in record.getMessage():
                _LoginErrors.count += 1
    logging.getLogger().addHandler(_LoginErrors())
    from sender.gmail_client import MultiGmailService
    svc = MultiGmailService(mode="all")
    mailbox = pick_mailbox(svc)
    if not mailbox:
        digest.urgent("Roblox outreach stopped: the sending mailbox is not connected. Check the mailbox secrets "
                 "(MAILBOX_MAP_JSON and the ACCOUNT_*_JSON or SMTP_ACCOUNTS_JSON tokens), or set the ROBLOX_MAILBOX "
                 "variable to a connected address. Nothing was sent.")
        return
    merge_manual(leads)
    apply_blocks(leads)
    purge_india(leads)
    boxes = sending_boxes(svc, mailbox)
    caps, box_since = box_caps(boxes, mailbox)
    cfg = box_settings(boxes, mailbox)
    for b in boxes:   # a daily limit set in the dashboard; a warming mailbox still never goes above its warm-up level
        if cfg[b]["cap"] is not None:
            caps[b] = int(cfg[b]["cap"]) if b == mailbox else min(caps[b], int(cfg[b]["cap"]))
    base_caps = dict(caps)   # the normal daily limit, before today's extras (the dashboard shows how far over it you go)
    try:   # "Send more today" in the dashboard: extra emails on top of the limit, for today only
        import hq_state
        extra = hq_state.load().get("extra") or {}
        if extra.get("date") == today_key():
            for b, n in (extra.get("boxes") or {}).items():
                if b in caps and int(n) > 0:
                    caps[b] += int(n)
                    print(f"{mask(b)}: {int(n)} extra emails today (dashboard)")
    except Exception as e:
        print(f"extra emails not applied ({type(e).__name__})")
    total_cap = sum(caps.values())
    # Shared budget: room is the track cap minus ALL tracks' sends from that mailbox today
    # (admin@ buyer emails and general-track sends eat into studio room, and vice versa).
    import mailbox_ledger
    left = {}
    for b in boxes:
        login = ((svc.accounts.get(b) or {}).get("cfg") or {}).get("user", b)
        used, external = box_used_today(leads, b, mailbox, login)
        left[b] = max(0, min(caps[b] - sent_by(leads, b, mailbox),
                             mailbox_ledger.shared_cap(caps[b]) - used))
        if external:
            print(f"{mask(b)}: {external} emails already sent today by other tracks count towards its {caps[b]} limit")
    print(f"sending from {', '.join(f'{mask(b)} ({caps[b]} a day)' for b in boxes)}")
    for b in boxes:
        if not cfg[b]["on"]:
            left[b] = 0
            print(f"{mask(b)} is switched off in the dashboard")
        elif not box_open(cfg[b], now().hour):
            left[b] = 0
    open_boxes = [b for b in boxes if cfg[b]["on"] and box_open(cfg[b], now().hour)]
    guard_boxes(leads, boxes, mailbox, left)
    credits = mv_credits()
    if credits is not None:
        print(f"MillionVerifier credits: {credits}")
        flag = os.path.join(STATE_DIR, "mv_alert.txt")
        try:
            last = open(flag).read().strip()
        except Exception:
            last = ""
        if STRICT_FREE_MAIL and credits < 200 and last != now().date().isoformat() and not DRY:
            digest.urgent(f"MillionVerifier has {credits} credits left. Without credits, Gmail, Yahoo and Hotmail leads are held back "
                          "(they are the ones that bounce). Top up at millionverifier.com, the cheapest pack is enough for weeks.")
            os.makedirs(STATE_DIR, exist_ok=True)
            open(flag, "w").write(now().date().isoformat())
    domain, dom_ok, dom_text = domain_report(mailbox)
    print(dom_text)
    flag = os.path.join(STATE_DIR, "domain_checked.txt")
    try:
        last = open(flag).read().strip()
    except Exception:
        last = ""
    if last != now().date().isoformat() + str(dom_ok):
        (digest.add("Domain check", dom_text) if dom_ok else digest.urgent(dom_text))
        if not DRY:
            os.makedirs(STATE_DIR, exist_ok=True)
            open(flag, "w").write(now().date().isoformat() + str(dom_ok))
    report = {"replied": [], "bounced": 0, "first": [], "followups": 0, "failed": 0}

    # 1. replies and bounces: own-domain mailboxes read their recent inbox once and match it to the leads;
    # Gmail-login mailboxes look at each lead's thread (fast through the Gmail API)
    found = inbox_matches(svc, leads, boxes)
    for l in leads:
        if l.get("status") in ("sent", "followed_up") and l.get("sender") in boxes:
            acc = svc.accounts.get(l["sender"]) or {}
            if acc.get("type") == "smtp":
                st, text = found.get(id(l), ("", ""))
            else:
                st, text = thread_status(svc, l["sender"], l)
            if st == "bounced":
                l["status"] = "bounced"
                report["bounced"] += 1
            elif st == "replied":
                import suppression
                l["replied_at"] = now().isoformat()
                l["reply_text"] = (text or "")[:1500]
                if suppression.is_optout(text):
                    l["status"] = "opted_out"
                    l["no_followup"] = "opted out by reply"
                    suppression.record(l.get("email"))
                    print(f"opt out: {mask(l['email'])} (suppressed across all tracks)")
                else:
                    l["status"] = "replied"
                    report["replied"].append((l, text))
    answered_from_mail(svc, leads, boxes)
    if not DRY:
        save_leads(leads)
    try:   # replies the 10-minute reply check (reply_watch.py) already sent you
        quick = json.load(open(os.path.join(os.getenv("REPLY_WATCH_DIR", "reply_watch"), "notified.json")))
    except Exception:
        quick = {}
    # A reply is recorded above either way, but it only counts as notified when a phone push or Telegram
    # actually delivered. Undelivered ones stay flagged on the lead and retry on later sending runs
    # (capped), instead of being swallowed because the lead already flipped to "replied".
    fresh_ids = {id(l) for l, _ in report["replied"]}
    queue = [(l, text) for l, text in report["replied"]]
    queue += [(l, l.get("reply_text") or "") for l in leads
              if l.get("reply_notify_pending") and id(l) not in fresh_ids]
    for l, text in queue:
        if hashlib.sha1((l.get("email") or "").lower().encode()).hexdigest()[:12] in quick:
            l.pop("reply_notify_pending", None)   # the quick check delivered it meanwhile
            l.pop("reply_notify_tries", None)
            continue
        telegram_ok = digest.urgent(reply_alert(l, text, l.get("sender") or mailbox), buttons=reply_buttons(l), kind="none")
        push_sent = 0
        try:
            import notify
            who = l.get("channel") or l.get("game") or l["email"].split("@")[0]
            push_sent = notify.push("reply", f"New reply from {who}", re.sub(r"\s+", " ", (text or "").strip())[:300] or "Open the Inbox to read it.",
                        tag="reply-" + hashlib.sha1(l["email"].encode()).hexdigest()[:8]) or 0
        except Exception as e:
            print(f"reply notification skipped ({type(e).__name__})")
        if push_sent >= 1 or telegram_ok:
            l.pop("reply_notify_pending", None)
            l.pop("reply_notify_tries", None)
        else:
            tries = int(l.get("reply_notify_tries") or 0) + 1
            if tries >= 20:
                l.pop("reply_notify_pending", None)
                l.pop("reply_notify_tries", None)
                print("giving up on a reply notification that reached no phone and no Telegram after 20 tries "
                      "(check Phone notifications in the dashboard)")
            else:
                l["reply_notify_pending"] = True
                l["reply_notify_tries"] = tries
                print(f"reply notification not delivered yet (try {tries}); will try again next sending run")
        if id(l) not in fresh_ids:
            continue   # a retry only re-sends the alert, not the brief/sample below
        if l.get("latest_video_id") and os.getenv("GEMINI_API_KEY") and os.getenv("AI_SAMPLES") == "1" and not DRY:   # AI-made samples are OFF by default: buyers said they look AI
            try:  # finished samples, made by the image model, straight to Telegram
                from thumb_maker import make_samples
                make_samples(l["latest_video_id"], niche_of(l), l.get("latest_title", ""), l.get("channel", ""))
            except Exception as e:
                print(f"samples failed: {type(e).__name__}: {e}")
        elif l.get("latest_title"):
            from thumb_brief import brief
            digest.urgent(brief(l["latest_title"], niche_of(l), l["email"]))
    if queue and not DRY:
        save_leads(leads)   # keep reply_notify_pending flags for the next run

    # re-check saved leads with the current rules (older runs kept some article pages and invalid addresses)
    from roblox_scout import usable_email, ARTICLE, ARTICLE_TITLE, BIG_COMPANY, LINK_IN_BIO
    for l in leads:
        if l.get("status", "new") != "new":
            continue
        host = (l.get("channel_id") or "") if l.get("source", "").startswith("web_") else ""
        bio = any(b in host for b in LINK_IN_BIO)
        url = l.get("url", "")
        bad = not usable_email(l["email"], "" if bio else host)
        subs = l.get("subscribers")
        if isinstance(subs, int) and subs > MAX_SUBS:
            bad = True  # established channel, not the small creators we want
        if host and not bio:
            import urllib.parse
            bad = bad or any(b in host for b in BIG_COMPANY) or bool(ARTICLE.search(urllib.parse.urlsplit(url).path)) \
                or bool(ARTICLE_TITLE.search(l.get("channel", "")))
        if bad:
            l["status"] = "skipped"
    if not DRY:
        save_leads(leads)

    budget = max(0, min(PER_RUN * len(boxes), total_cap - sent_today(leads), sum(left.values())))
    if not open_boxes:
        budget = 0
        print("outside sending hours")
        starts = sorted({int((cfg[b].get("hours") or [SEND_FROM_HOUR])[0]) for b in boxes if cfg[b]["on"]}) or [SEND_FROM_HOUR]
        h = now().hour
        nxt = next((x for x in starts if x > h), starts[0])
        print(f"next sending window opens at {nxt} UTC")
    # Safety stop: a high bounce rate is what gets a domain blacklisted. Count only emails sent since the current
    # lead checks went live, so a fix gives a fresh start instead of staying paused forever.
    meta = {}
    try:
        meta = json.load(open(os.path.join(STATE_DIR, "outreach_meta.json")))
    except Exception:
        pass
    if meta.get("filter_version") != FILTER_VERSION:
        meta = {"filter_version": FILTER_VERSION, "since": now().isoformat(), "paused_alerted": False}
    since = meta["since"]
    recent = sorted((l for l in leads if l.get("sent_at") and l["sent_at"] >= since), key=lambda l: l["sent_at"])[-40:]
    bounced_leads = [l for l in recent if l.get("status") == "bounced"]
    if len(recent) >= 20 and len(bounced_leads) / len(recent) > BOUNCE_LIMIT:
        if not meta.get("paused_alerted"):
            detail = "\n".join(f"- {l['email']} ({l.get('source', '?')})" for l in bounced_leads[:10])
            digest.urgent(f"Roblox outreach PAUSED: {len(bounced_leads)} of the last {len(recent)} emails bounced "
                          f"({len(bounced_leads) * 100 // len(recent)}%). Sending more would damage your domain.\n"
                          f"Bounced:\n{detail}\nTell Claude so the lead checks can be tightened.")
            meta["paused_alerted"] = True
        budget = 0
    if not DRY:
        os.makedirs(STATE_DIR, exist_ok=True)
        json.dump(meta, open(os.path.join(STATE_DIR, "outreach_meta.json"), "w"))
        try:   # deliverability health for the dashboard
            json.dump({"at": now().isoformat(), "mailbox": mask(mailbox), "domain": domain,
                       "mailbox_type": (svc.accounts.get(mailbox) or {}).get("type", "gmail"),
                       "smtp_host": ((svc.accounts.get(mailbox) or {}).get("cfg") or {}).get("host", ""),
                       "login_is_mailbox": ((svc.accounts.get(mailbox) or {}).get("cfg") or {}).get("user", mailbox).lower() == mailbox.lower(),
                       "spf": "SPF: OK" in dom_text, "dkim": "DKIM: OK" in dom_text, "dmarc": "DMARC: OK" in dom_text,
                       "gmail_login_errors": _LoginErrors.count, "recent_sent": len(recent), "recent_bounced": len(bounced_leads),
                       "bounce_limit": BOUNCE_LIMIT, "paused_by_bounces": bool(len(recent) >= 20 and len(bounced_leads) / len(recent) > BOUNCE_LIMIT),
                       "mv_credits": credits, "held_unverified": UNVERIFIED,
                       "cap_today": total_cap, "base_cap": sum(base_caps.values()),
                       "sent_today": sum(box_used_today(leads, b, mailbox, ((svc.accounts.get(b) or {}).get("cfg") or {}).get("user", b))[0] for b in boxes),
                       "send_hours": [SEND_FROM_HOUR, SEND_TO_HOUR],
                       "lines": LINES,
                       "mailboxes": [{"address": b, "main": b == mailbox, "role": box_role(b, mailbox), "cap": caps[b],
                                      "sent_today": box_used_today(leads, b, mailbox, ((svc.accounts.get(b) or {}).get("cfg") or {}).get("user", b))[0],
                                      "sent_studio_today": sent_by(leads, b, mailbox),
                                      "base_cap": base_caps[b], "settings": cfg[b], "login": ((svc.accounts.get(b) or {}).get("cfg") or {}).get("user", b), "warm_cap": box_caps([b], mailbox)[0][b] if b != mailbox else None,
                                      "since": box_since.get(b, ""), "host": ((svc.accounts.get(b) or {}).get("cfg") or {}).get("host", ""),
                                      "sent_total": sum(1 for l in leads if l.get("sender") == b and l.get("sent_at")),
                                      "replies": sum(1 for l in leads if l.get("sender") == b and l.get("status") == "replied"),
                                      "bounced": sum(1 for l in leads if l.get("sender") == b and l.get("status") == "bounced")} for b in boxes]},
                      open(os.path.join(STATE_DIR, "health.json"), "w"))
        except Exception as e:
            print(f"health file not written ({type(e).__name__})")
    try:   # daily inbox placement test (needs the SPAM_TEST_INBOX_JSON secret)
        if (svc.accounts.get(mailbox) or {}).get("type") == "smtp":
            import spam_test
            spam_test.step(svc, mailbox, leads, now(), in_window(SEND_FROM_HOUR, SEND_TO_HOUR, now().hour), digest.urgent, DRY)
    except Exception as e:
        print(f"spam test skipped ({type(e).__name__}: {e})")
    if budget == 0:
        print("daily cap reached")

    state = {"yield": False}
    mailbox_cooldowns = {}

    def mailbox_ready(box):
        """Each mailbox has its own cooldown, derived from its own last successful send."""
        if DRY:
            return True
        stamps = [l.get("sent_at") for l in leads if l.get("sender") == box and l.get("sent_at")]
        stamps += [l.get("followup_at") for l in leads if l.get("sender") == box and l.get("followup_at")]
        last_stamp = max(stamps) if stamps else ""
        if not last_stamp:
            return True
        cached = mailbox_cooldowns.get(box)
        if cached and cached[0] == last_stamp:
            return now() >= cached[1]
        try:
            last_sent = datetime.fromisoformat(last_stamp)
            if last_sent.tzinfo is None:
                last_sent = last_sent.replace(tzinfo=timezone.utc)
        except Exception:
            return True
        current = now()
        window_end = current.replace(hour=SEND_TO_HOUR, minute=0, second=0, microsecond=0)
        if window_end <= current:
            window_end += timedelta(days=1)
        seconds_left = max(60.0, (window_end - current).total_seconds())
        remaining = max(1, left.get(box, 0))
        # Pace this mailbox against its own remaining limit and today's remaining sending window.
        target_gap = (seconds_left / remaining) * 0.8
        target_gap = min(MAX_GAP * 60, max(60.0, target_gap))
        deadline = last_sent + timedelta(seconds=random.uniform(target_gap * 0.9, target_gap * 1.1))
        mailbox_cooldowns[box] = (last_stamp, deadline)
        return current >= deadline

    def send(l, subject, body, follow, box):
        import suppression
        if suppression.is_suppressed(l.get("email")) or l.get("status") == "opted_out" or (follow and (l.get("replied_at") or l.get("status") == "replied")):
            print(f"not sent (opted out / already replied): {mask(l['email'])}")
            return "rejected"
        res = None if DRY else svc.send_email(l["email"], subject, body, from_account_email=box,
                                             thread_id=l.get("thread_id") if follow else None,
                                             in_reply_to=l.get("message_id") if follow else None)
        if DRY:
            print(f"--- would send from {mask(box)} to {mask(l['email'])} [{kind_of(l)}/{niche_of(l)}]\nSubject: {subject}\n\n{body}\n")
            return True
        if not res:
            print(f"NOT sent ({svc.last_failure}): {mask(l['email'])} from {mask(box)}")
            return svc.last_failure  # 'no_capacity' stops the run, 'rejected' skips this lead
        print(f"sent {'follow-up' if follow else 'first email'} from {mask(box)} to {mask(l['email'])} [{lead_line(l)}]", flush=True)
        stamp = now().isoformat()
        if follow:
            l.update(status="followed_up", followup_at=stamp)
        else:
            l.update(status="sent", sent_at=stamp, sender=box, sent_subject=subject, sent_body=body,
                     thread_id=res.get("thread_id"), message_id=res.get("message_id"))
        save_leads(leads)
        return True

    if budget and not DRY and urgent_waiting():
        print("yielding to an urgent run (scout or job-post scan); sending resumes after it")
        state["yield"] = True
        budget = 0
    if budget and not DRY and test_batch_active():
        print("a test batch is going: sending waits until it ends")
        state["yield"] = True
        budget = 0

    # 2. follow ups first (they get the best reply rate)
    due = [l for l in leads if l.get("status") == "sent" and l.get("sender") in boxes and not l.get("no_followup") and
           l.get("sent_at") and now() - datetime.fromisoformat(l["sent_at"]) >= timedelta(days=FOLLOWUP_DAYS)]
    for l in due[:max(0, budget // 3)]:
        box = l["sender"]   # a follow-up always comes from the mailbox that wrote first
        if left[box] <= 0:
            continue
        import hq_state
        if hq_state.lid(l["email"]) in claimed(hours=6):
            continue   # being sent from the dashboard right now
        subject, body = compose_followup(l)
        if not mailbox_ready(box):
            continue
        if state["yield"]:
            break
        out = send(l, subject, body, True, box)
        if out is True:
            report["followups"] += 1
            budget -= 1
            left[box] -= 1
        elif out == "no_capacity":
            left[box] = 0
            if not any(left.values()):
                budget = 0
                break

    # 2b. follow-ups you scheduled in the dashboard
    try:
        extra = dashboard_followups(svc, leads, boxes, left)
        report["followups"] += extra
        budget = max(0, budget - extra)
    except Exception as e:
        print(f"scheduled follow-ups skipped ({type(e).__name__}: {e})")

    # 3. first emails to new leads
    for l in leads:   # forum leads queued before the stricter filter: nobody has read those posts, so they are not emailed
        if l.get("source") == "forum" and l.get("status", "new") == "new" and not l.get("forum_checked"):
            l["status"] = "skipped"
            l["skip_reason"] = "forum post was not checked by the stricter filter"
    # Never the same person twice: not the same address (in any letter case), not another address at the same company
    # (a business domain like @studio.com), and not the same channel, game, server or shop under a different address.
    contacted_mail, contacted_dom, contacted_id = set(), set(), set()
    contacted_biz = set()   # the same company under another address: brand.com, shop.brand.com, brand.co.uk, "Brand Studios"
    for l in leads:
        if l.get("status") not in (None, "new", "blocked"):
            e = (l.get("email") or "").strip().lower()
            contacted_mail.add(e)
            if e.split("@")[-1] not in FREE_DOMAINS:
                contacted_dom.add(e.split("@")[-1])
            for k in (l.get("channel_id"), l.get("key")):
                if k:
                    contacted_id.add(str(k).lower())
            contacted_biz |= business_keys(l)
    fresh, dupes = [], 0
    for l in leads:
        if l.get("status", "new") != "new":
            continue
        e = (l.get("email") or "").strip().lower()
        dom = e.split("@")[-1]
        ids = {str(k).lower() for k in (l.get("channel_id"), l.get("key")) if k}
        biz = business_keys(l)
        if e in contacted_mail or (dom not in FREE_DOMAINS and dom in contacted_dom) or ids & contacted_id or biz & contacted_biz:
            l["status"], l["skip_reason"] = "duplicate", "already contacted this person or company"
            dupes += 1
            continue
        contacted_mail.add(e)          # also blocks a second copy of the same lead inside this run
        if dom not in FREE_DOMAINS:
            contacted_dom.add(dom)
        contacted_id |= ids
        contacted_biz |= biz
        fresh.append(l)
    if dupes:
        print(f"{dupes} duplicate leads skipped (already contacted)")
    def tier(l):
        """Job posts first, then game developers (Steam, Kickstarter, Roblox games), then web leads (adult businesses),
        and YouTubers (thumbnail and editing pitch) last: game development is the main line of work now."""
        subs = l.get("subscribers")
        if l.get("source") == "forum":
            return -2  # someone who posted that they need this: first in the queue
        if kind_of(l) in ("GAMEDEV", "THREED"):
            return -1
        if l.get("source") == "youtube_daily":
            return 0   # small creators who post very regularly: right after studios and game developers
        if kind_of(l) == "YT":
            return 3 if isinstance(subs, int) and subs >= 1000 else 4
        if not isinstance(subs, int):
            return 0   # studios, servers and agencies: businesses run by adults, with budgets
        return 2 if subs < 1000 else 1   # the tiniest channels are the most likely to be run by young people
    # Markets: leads already saved from skipped countries are not emailed; leads from strong-paying markets go first.
    try:
        from roblox_scout import skip_market
    except Exception:
        skip_market = lambda c, t="", e="": False
    kept, held_no_sample = [], {}
    for l in fresh:
        e = (l.get("email") or "").lower()
        if l.get("lang") in ("de", "ko") or (l.get("country") or "").upper() in ("DE", "AT", "KR") or e.endswith((".de", ".at", ".kr")):
            l["status"], l["skip_reason"] = "skipped", "email law (Germany, Austria, Korea need prior consent)"
            continue
        why = held_pitch(l)
        if why and l.get("source") != "forum":   # people who posted a job asked for it themselves: never held
            held_no_sample[why] = held_no_sample.get(why, 0) + 1
            continue
        if str(l.get("source", "")).startswith("3d_") and (LIST_PAGE.search(clean_name(l) or l.get("channel", "")) or
                                                           (l.get("source") == "3d_aivideo" and unclear_business(l))):
            l["status"], l["skip_reason"] = "skipped", "kind of business unclear (search found a different kind of page)"
            continue
        if skip_market(l.get("country", ""), f"{l.get('channel', '')} {l.get('latest_title', '')} {l.get('angle', '')}", l.get("email", "")):
            l["status"], l["skip_reason"] = "skipped", "market"
        else:
            kept.append(l)
    if held_no_sample:   # they stay waiting and go out once the portfolio has a matching sample (remove them from HOLD_PITCHES)
        print("held until the portfolio has a matching sample: " + ", ".join(f"{k} {v}" for k, v in sorted(held_no_sample.items(), key=lambda x: -x[1])))
    if len(kept) < len(fresh):
        print(f"{len(fresh) - len(kept)} leads skipped by market or held")
    fresh = kept
    off = sources_off()
    if off:
        import lead_report
        before = len(fresh)
        fresh = [l for l in fresh if lead_report.where(l)[0] not in off]
        if before - len(fresh):
            print(f"{before - len(fresh)} leads held: their source is switched off in the dashboard")
    PAY_FIRST = {c.strip().upper() for c in os.getenv("PAY_FIRST_COUNTRIES", "US,CA,GB,AU,NZ,IE,DE,NL,SE,NO,DK,FI,CH,AT,BE,FR,SG,AE,JP,KR").split(",") if c.strip()}
    # lead scores (lead_score.py): fit, own address, paying market, activity, freshness and how leads like it replied so far
    import lead_score
    learned = lead_score.learn(leads)
    for l in fresh:
        l["score"] = lead_score.score(l, learned)
    held = [l for l in fresh if l["score"] < MIN_LEAD_SCORE and l.get("source") != "forum"]
    if held:
        print(f"{len(held)} weak leads held back (score under {MIN_LEAD_SCORE})")
        fresh = [l for l in fresh if l not in held]
    fresh.sort(key=lambda l: (tier(l), -l["score"], 0 if (l.get("country") or "").upper() in PAY_FIRST else 1, l.get("found", "")))
    if not DRY:
        try:
            json.dump(learned, open(os.path.join(STATE_DIR, "learned.json"), "w"))
            flag = os.path.join(STATE_DIR, "learned_week.txt")
            week = now().strftime("%G-W%V")
            if now().weekday() == 0 and (open(flag).read() if os.path.exists(flag) else "") != week and learned["emailed"] >= 50:
                digest.urgent(lead_score.weekly_summary(learned))
                open(flag, "w").write(week)
        except Exception as e:
            print(f"learning note skipped ({type(e).__name__})")
    # Split the day between the games (NICHE_SHARES). When one game has no leads waiting,
    # the other one uses the free places so the daily total is still reached.
    today = today_key()
    share = NICHE_SHARES
    done = {n: sum(1 for l in leads if l.get("sent_at") and day_of(l["sent_at"]) == today and niche_of(l) == n) for n in share}
    if not unreal_ready():
        held = sum(1 for l in fresh if kind_of(l) == "GAMEDEV")
        fresh = [l for l in fresh if kind_of(l) != "GAMEDEV"]
        share = {k: v for k, v in share.items() if k != "unreal"}
        print(f"game developer emails held until the portfolio shows Unreal / Steam work ({held} waiting)")
    held3d = [l for l in fresh if kind_of(l) == "THREED" and not threed_ready(niche_of(l))]
    if held3d:
        fresh = [l for l in fresh if l not in held3d]
        print(f"3D emails held until the portfolio has 2 pieces per niche ({len(held3d)} waiting)")
    jobs = [l for l in fresh if l.get("source") == "forum"]   # people who posted a paid job: first, whatever the niche
    focus_set = set(focus_niches())
    focus = sorted((l for l in fresh if niche_of(l) in focus_set and l.get("source") != "forum"), key=lambda l: (l.get("score", 50), l.get("found", "")), reverse=True)
    if focus:
        print(f"{len(focus)} leads in the niches picked to go first ({', '.join(sorted(focus_set))})")
    for n in {niche_of(l) for l in fresh} - set(share):   # a niche with no slot in the day's split (e.g. "gaming") still gets a small one
        share = {**share, n: 0.05}
        done[n] = sum(1 for l in leads if l.get("sent_at") and day_of(l["sent_at"]) == today and niche_of(l) == n)
    queue = {n: [l for l in fresh if niche_of(l) == n and l.get("source") != "forum" and niche_of(l) not in focus_set] for n in share}

    def next_lead():
        if jobs:
            return jobs.pop(0)
        if focus:
            return focus.pop(0)
        open_ = [n for n in share if queue[n]]
        if not open_:
            return None
        under = [n for n in open_ if done[n] < round(total_cap * share[n])]
        pick = min(under or open_, key=lambda n: done[n] / max(share[n], 0.01))
        done[pick] += 1
        return queue[pick].pop(0)

    yt_cap = round(total_cap * YT_SHARE)
    daily_cap = round(total_cap * DAILY_SHARE)   # small creators who post very regularly: their own share, not the paused YouTuber one
    daily_done = sum(1 for x in leads if x.get("sent_at") and day_of(x["sent_at"]) == today and x.get("source") == "youtube_daily")
    yt_done = sum(1 for x in leads if x.get("sent_at") and day_of(x["sent_at"]) == today and kind_of(x) == "YT")
    while budget > 0 and any(v > 0 for v in left.values()):
        l = next_lead()
        if l is None:
            break
        if l.get("source") == "youtube_daily":
            if daily_done >= daily_cap:
                continue   # enough small-creator emails today (DAILY_SHARE)
            daily_done += 1
        elif kind_of(l) == "YT" and yt_done >= yt_cap:
            continue   # enough YouTuber (thumbnail and editing) emails today; game development leads get the rest
        elif kind_of(l) == "YT":
            yt_done += 1
        ok, why = verify_address(l)
        if ok is None:
            continue   # not confirmed yet: stays in the queue, tried again when credits are back
        if not ok:
            l["status"] = "invalid"; l["invalid_reason"] = why
            print(f"skipped {mask(l['email'])}: {why}")
            if not DRY:
                save_leads(leads)
            continue
        subject, body = compose(l)
        probs = lint(subject, body)
        if probs:
            print(f"skipped {mask(l['email'])}: {probs}")
            l["status"] = "skipped"
            continue
        import hq_state
        if hq_state.lid(l["email"]) in claimed():
            continue   # sent or being sent from the dashboard (first email): never a second first email
        line = lead_line(l)
        mine = [b for b in boxes if left[b] > 0 and line in cfg[b]["lines"]]
        if not mine and not any(line in cfg[b]["lines"] and cfg[b]["on"] for b in boxes):
            mine = [b for b in boxes if left[b] > 0 and b == mailbox]          # a line nobody handles: the main mailbox takes it
        if not mine:
            mine = [b for b in boxes if left[b] > 0 and cfg[b]["overflow"]]   # its mailbox is full or closed: a helper with room
        if not mine:
            continue   # stays in the queue for its own mailbox
        # A mailbox in its own cooldown is skipped; another eligible mailbox can take this lead if its existing
        # line/overflow rules allow it. Among ready mailboxes, preserve the existing daily-share selection.
        ready_mine = [b for b in mine if mailbox_ready(b)]
        if not ready_mine:
            # If the assigned sender is cooling down, let another active mailbox with capacity take the lead.
            ready_mine = [b for b in boxes if b not in mine and left[b] > 0 and cfg[b]["on"] and
                          box_open(cfg[b], now().hour) and mailbox_ready(b)]
        if not ready_mine:
            continue
        box = max(ready_mine, key=lambda b: (left[b] / max(1, caps.get(b) or left[b] or 1), b != mailbox))
        if state["yield"]:
            break
        out = send(l, subject, body, False, box)
        if out is True:
            report["first"].append(l)
            budget -= 1
            left[box] -= 1
        elif out == "no_capacity":
            digest.add("Outreach", f"{box} hit a sending limit. It will try again next run.")
            left[box] = 0
            if not any(v > 0 for v in left.values()):
                break
        else:
            l["status"] = "failed"
            report["failed"] += 1
            if not DRY:
                save_leads(leads)

    def peek(k=25):
        """Who the next runs email first, in order (same rules as next_lead, without changing anything)."""
        d, q, out = dict(done), {n: list(v) for n, v in queue.items()}, (list(jobs) + list(focus))[:k]
        while len(out) < k:
            open_ = [n for n in share if q[n]]
            if not open_:
                break
            under = [n for n in open_ if d[n] < round(total_cap * share[n])]
            pick = min(under or open_, key=lambda n: d[n] / max(share[n], 0.01))
            d[pick] += 1
            out.append(q[pick].pop(0))
        return out
    if not DRY:
        try:
            soon = now() + timedelta(days=2)
            fus = sorted(((l, datetime.fromisoformat(l["sent_at"]) + timedelta(days=FOLLOWUP_DAYS)) for l in leads
                          if l.get("status") == "sent" and l.get("sent_at") and l.get("sender") in boxes and not l.get("no_followup")),
                         key=lambda x: x[1])
            nxt = [l for l in peek(50) if not (kind_of(l) == "YT" and yt_cap == 0)][:30]
            def who(l):
                line = lead_line(l)
                own = [b for b in boxes if cfg[b]["on"] and line in cfg[b]["lines"]]
                return (own or [mailbox])[0]
            json.dump({"at": now().isoformat(), "first": [l["email"] for l in nxt], "boxes": {l["email"]: who(l) for l in nxt},
                       "followups": [[l["email"], due.isoformat()] for l, due in fus if due <= soon][:25],
                       "send_hours": [SEND_FROM_HOUR, SEND_TO_HOUR]},
                      open(os.path.join(STATE_DIR, "upcoming.json"), "w"))
        except Exception as e:
            print(f"upcoming list not written ({type(e).__name__})")
    if report["replied"] and not DRY:
        refresh_dashboard()

    if UNVERIFIED:
        print(f"{UNVERIFIED} free-mail leads held back: MillionVerifier gave no verdict")
        if not DRY:
            try:   # the dashboard shows how many waited
                hp = os.path.join(STATE_DIR, "health.json")
                h = json.load(open(hp)); h["held_unverified"] = UNVERIFIED; json.dump(h, open(hp, "w"))
            except Exception:
                pass
    waiting = sum(1 for l in leads if l.get("status", "new") == "new")
    lines = [f"Outreach{' (dry run)' if DRY else ''} from {', '.join(boxes)}:",
             f"First emails sent: {len(report['first'])}", f"Follow ups sent: {report['followups']}",
             f"New replies: {len(report['replied'])}", f"Bounced: {report['bounced']}",
             f"Leads waiting: {waiting} (" + ", ".join(
                 f"{sum(1 for l in leads if l.get('status', 'new') == 'new' and niche_of(l) == n)} {n.title()}"
                 for n in ("roblox", "minecraft")) + ")"]
    if report["failed"]:
        lines.append(f"Failed: {report['failed']}")
    for l in report["first"][:15]:
        lines.append(f"- [{niche_of(l).title()}] {l.get('channel') or ''} <{l['email']}>")
    if DRY:
        print("\n".join(lines))
    else:
        digest.add("Outreach run", "\n".join(lines))
        digest.bump(emails_sent=len(report["first"]), followups=report["followups"],
                    replies=len(report["replied"]), bounces=report["bounced"])
        sending_notes(leads, boxes, caps, report)
        if report["first"] or report["followups"]:   # keep the dashboard's Today and Activity current, at most every 30 minutes
            flag = os.path.join(STATE_DIR, "last_refresh.txt")
            try:
                last = float(open(flag).read())
            except Exception:
                last = 0
            if time.time() - last > 1800:
                refresh_dashboard("emails sent")
                open(flag, "w").write(str(time.time()))


def sending_notes(leads, boxes, caps, report):
    """Phone notifications about sending, at most once each a day (Lagos): the day's sending has started, and
    every mailbox has reached its limit for today."""
    try:
        import notify
        path = os.path.join(STATE_DIR, "notify_day.json")
        try:
            seen = json.load(open(path))
        except Exception:
            seen = {}
        day, changed = today_key(), False
        per = {b: sent_by(leads, b, boxes[0]) for b in boxes}
        total = sum(per.values())
        if (report["first"] or report["followups"]) and seen.get("started") != day:
            notify.push("sending", "Sending has started for today",
                        f"{total} email{'s' if total != 1 else ''} out so far. They go one every few minutes until the limit or 11 pm.")
            seen["started"], changed = day, True
        if all(per[b] >= caps.get(b, 0) for b in boxes) and total and seen.get("done") != day:
            notify.push("sending", f"Done for today: {total} emails sent",
                        " · ".join(f"{b.split('@')[0]}@ {per[b]}" for b in boxes) + ". Sending starts again tomorrow.")
            seen["done"], changed = day, True
        if changed:
            json.dump(seen, open(path, "w"))
    except Exception as e:
        print(f"sending notification skipped ({type(e).__name__})")


def preview(n):
    leads = load_leads() or [
        {"email": "hello@bloxforge.example", "channel": "Blox Forge Studio", "channel_id": "bloxforge.example", "source": "web_studio"},
        {"email": "biz.tom@gmail.com", "channel": "TomPlaysRoblox", "channel_id": "UCx", "source": "youtube_api"},
        {"email": "team@ugcland.example", "channel": "Home", "channel_id": "ugcland.example", "source": "web_ugc"},
        {"email": "hi@kidscode.example", "channel": "Code Camp Roblox Classes", "channel_id": "kidscode.example", "source": "web_edu"},
        {"email": "agency@brandverse.example", "channel": "Brandverse", "channel_id": "brandverse.example", "source": "web_agency"},
        {"email": "owner@craftia.example", "channel": "Craftia Network", "channel_id": "craftia.example", "source": "web_server", "niche": "minecraft"},
        {"email": "blocky.bob@gmail.com", "channel": "Blocky Bob", "channel_id": "UCy", "source": "youtube_comments", "niche": "minecraft"},
        {"email": "tiny.creator@gmail.com", "channel": "PixelPete", "channel_id": "UCz", "source": "youtube_api", "niche": "roblox",
         "subscribers": 240, "latest_title": "Brookhaven but I'm a Secret Agent #roblox", "latest_views": 37},
        {"email": "mid.creator@gmail.com", "channel": "CraftyCara", "channel_id": "UCw", "source": "youtube_comments", "niche": "minecraft",
         "subscribers": 2300, "latest_title": "I Built a Castle in Hardcore Minecraft"},
        {"email": "lia.makes@gmail.com", "channel": "Lia (@liamakes) | Linktree", "channel_id": "linktr.ee/liamakes", "source": "web_creator"},
    ]
    for l in leads[:n]:
        s, b = compose(l)
        print(f"To: {l['email']}\nSubject: {s}\n\n{b}\n{'-' * 60}")
    l = dict(leads[0], sent_subject=compose(leads[0])[0])
    s, b = compose_followup(l)
    print(f"FOLLOW UP\nSubject: {s}\n\n{b}")


def selftest_links():
    """Every kind of lead: the page in "My work:" must be the page for what the email offers."""
    from portfolio_pages import offer_page
    cases = [{"source": "3d_aivideo", "niche": "aivideo", "category": c} for c in ("software", "drinks", "book", "music", "restaurant")]
    cases += [{"source": f"3d_{n}", "niche": n, "where": "Kickstarter"} for n in ("characters", "vtuber", "minis", "product")]
    cases += [{"source": "forum", "niche": n, "post_type": t, "post_title": "post", "url": "https://devforum.roblox.com/t/1"}
              for n, t in (("roblox", "DEV"), ("roblox", "BUILD"), ("fivem", "DEV"), ("uefn", "DEV"), ("vtuber", "MODEL"), ("roblox", "ANIM"))]
    cases += [{"source": s_, "niche": "roblox", "channel_id": "x.com"} for s_ in ("web_studio", "web_agency")]
    cases += [{"source": s_, "niche": n, "game": "Game"} for s_, n in (("steam", "unreal"), ("kickstarter", "unreal"), ("roblox_game", "roblox"))]
    bad = []
    for i, c in enumerate(cases):
        l = {"email": f"t{i}@example.com", "channel": f"Name{i}", **c}
        _, b = compose_checked(l)
        m, want = re.search(r"My work: (\S+)", b), offer_page(re.sub(r"My work: \S+", "", b))
        if m and want and want[0] not in m.group(1):
            bad.append(f"{c.get('source')}/{c.get('niche')}: links {m.group(1)} but offers {want[0]}")
    return bad


def selftest():
    bad_links = selftest_links()
    if bad_links:
        print("selftest FAILED: link does not match the offer:\n  " + "\n  ".join(bad_links))
        sys.exit(1)
    kinds = ["web_studio", "web_agency", "web_ugc", "web_edu", "web_creator", "youtube_api"]
    bodies, subjects = set(), set()
    for i in range(300):
        l = {"email": f"person{i}@example{i % 7}.com", "channel": f"Name{i}", "channel_id": f"name{i}.com",
             "source": kinds[i % len(kinds)]}
        s, b = compose(l)
        assert not lint(s, b), (s, b, lint(s, b))
        assert "{" not in s + b, (s, b)
        bodies.add(b.split("\n", 2)[2][:80])
        subjects.add(re.sub(r"name\d+", "", s.lower()))
        fs, fb = compose_followup(dict(l, sent_subject=s))
        assert fs.startswith("Re: ") and not lint(fs, fb), (fs, fb)
    assert len(bodies) > 150, len(bodies)
    for i in range(200):
        l = {"email": f"kid{i}@gmail.com", "channel": f"Maker{i}", "source": "youtube_api", "subscribers": 50 + i * 20,
             "latest_title": ["I Survived 100 Days in Hardcore Minecraft!! #shorts", "", "Brookhaven but I'm a Spy"][i % 3],
             "niche": ["roblox", "minecraft"][i % 2]}
        s_, b_ = compose(l)
        assert not lint(s_, b_) and "{" not in s_ + b_ and "youtube shows" not in b_.lower(), (s_, b_, lint(s_, b_))
        if l["niche"] == "minecraft":
            assert "Roblox" not in b_, b_
        fs, fb = compose_followup(dict(l, sent_subject=s_))
        assert not lint(fs, fb) and "Roblox" not in fb if l["niche"] == "minecraft" else True, fb
    for src in ("web_server", "youtube_api", "web_studio", "web_edu", "web_creator"):
        s_, b_ = compose({"email": f"x@{src}.com", "channel": "Craftia", "channel_id": "craftia.net", "source": src,
                          "niche": "minecraft"})
        assert "Roblox" not in s_ + b_ and "R6" not in b_ and not lint(s_, b_), (s_, b_)
        assert "Minecraft" in b_, b_
    assert compose({"email": "a@b.com", "channel": "Home", "channel_id": "", "source": "web_studio"})[1].startswith("H")
    assert clean_name({"channel": "Lia (@liamakes) | Linktree"}) == "Lia"
    assert clean_name({"channel": "Contact Us", "channel_id": "www.bloxforge.com"}) == "Bloxforge"
    a = reply_alert({"email": "p@gmail.com", "channel": "PixelPete", "source": "youtube_api", "subscribers": 240,
                     "latest_title": "Brookhaven but I'm a Spy", "latest_video_id": "abc123", "niche": "roblox"},
                    "yes please!", "me@x.com")
    assert "i.ytimg.com/vi/abc123/maxresdefault.jpg" in a and FORGE_URL in a, a
    from thumb_brief import brief
    b = brief("I Survived 100 Days in Hardcore Minecraft!", "minecraft")
    assert "Survival hero" in b and "No text" in b and "VS split" not in b, b
    print(f"selftest passed: {len(bodies)} different openings and {len(subjects)} subject shapes in 300 emails")


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)  # progress shows in the Actions log while it runs
    if "--selftest" in ARGS:
        selftest()
    elif "--preview" in ARGS:
        i = ARGS.index("--preview")
        preview(int(ARGS[i + 1]) if len(ARGS) > i + 1 and ARGS[i + 1].isdigit() else 6)
    else:
        run()
