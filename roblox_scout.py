#!/usr/bin/env python3
"""Roblox scout.

Finds small and new Roblox creators who need animation, trailers, thumbnails or video editing, and sends them to
your Telegram. It NEVER contacts anyone by itself.

Two lead sources:

  1. POSTS   People asking for help right now: "[HIRING] animator", "need a trailer for my game", "my game has
             0 players", "looking for a video editor for my Roblox channel". Searched on the Roblox DevForum,
             Reddit (r/robloxgamedev, r/ROBLOXStudio, r/RobloxDevelopers, r/NewTubers), X, itch.io, RoHire,
             Roblox Talent Hub and Upwork. Each lead comes with a draft reply you post yourself.

  2. EMAILS  Small Roblox YouTube channels (default 1 to 10,000 subscribers, the smallest emailed first) that uploaded recently and put a
             business email in their channel description. With YOUTUBE_API_KEY it uses the YouTube Data API
             (exact subscriber counts and last upload). Without it, it searches YouTube pages through Serper.
             These are the leads for the email automation.

Safety: business emails only (the ones creators publish for business), and anything that looks like a child's
channel (states an age under 16, mentions parents running it) is skipped.

Needs: SERPER_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID (the same secrets the other scouts use).
Optional: YOUTUBE_API_KEY (better email leads), ANTHROPIC_API_KEY (smarter scoring and drafts),
          DB_PASSPHRASE (the email leads file is saved encrypted for download).
Standard library only.

Run:  python roblox_scout.py                 both sources
      python roblox_scout.py --posts         posts only
      python roblox_scout.py --emails        email leads only
      python roblox_scout.py --dry           print, send nothing to Telegram, save nothing
      python roblox_scout.py --selftest      check scoring and parsing, no network
"""
import csv
import digest
import html
import signals
import game_sources
import niche3d
import chat_leads
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

SERPER_KEY = os.getenv("SERPER_API_KEY", "")
YOUTUBE_KEY = os.getenv("YOUTUBE_API_KEY", "")
TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TG_CHAT = os.getenv("TELEGRAM_CHAT_ID", "")
ANTHROPIC_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MODEL = os.getenv("ROBLOX_SCOUT_MODEL", "claude-haiku-5-5")
WINDOW = os.getenv("ROBLOX_SCOUT_WINDOW", "w")              # Serper time filter: d = day, w = week, m = month
MAX_POST_QUERIES = int(os.getenv("ROBLOX_SCOUT_MAX_QUERIES", "12"))
MAX_POST_ALERTS = int(os.getenv("ROBLOX_SCOUT_MAX_ALERTS", "10"))
MIN_SCORE = int(os.getenv("ROBLOX_SCOUT_MIN_SCORE", "5"))
YT_MIN_SUBS = int(os.getenv("YT_MIN_SUBS", "1"))
YT_MAX_SUBS = int(os.getenv("YT_MAX_SUBS", "10000"))
MIN_VIDEOS = int(os.getenv("YT_MIN_VIDEOS", "3"))
YT_COMMENT_VIDEOS = int(os.getenv("YT_COMMENT_VIDEOS", "12"))  # big videos per game whose comments are read (1 unit each)
YT_COMMENTS = os.getenv("YT_COMMENTS", "1").lower() not in ("0", "false", "no")
NICHES = [n.strip() for n in os.getenv("SCOUT_NICHES", "vtuber,unreal").split(",") if n.strip()]   # YouTube channels; thumbnail niches (roblox, minecraft, fortnite, valorant) are paused
YT_MAX_QUERIES = int(os.getenv("YT_MAX_QUERIES", "0") or 0) or max(2, 10 // max(1, len(NICHES)))  # per game; each YouTube search costs 100 of 10,000 daily units
YT_SERPER_QUERIES = int(os.getenv("YT_SERPER_QUERIES", "0"))   # YouTube pages found by Google: 0 replies, off  # fallback searches when there is no YouTube key
YT_RECENT_DAYS = int(os.getenv("YT_RECENT_DAYS", "21"))
STATE_DIR = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
ARGS = set(sys.argv[1:])
DRY = os.getenv("DRY_RUN", "").lower() in ("1", "true", "yes") or "--dry" in ARGS

# =========================================================================== source 1: posts
# (search, lead type it usually finds). Add your own with ROBLOX_SCOUT_EXTRA, one per line as: TYPE|search
POST_QUERIES = [
    # Game development jobs: the main line of work (scripting, systems, full games, plugins, Unreal)
    ('site:devforum.roblox.com intitle:"[hiring]" OR intitle:hiring scripter OR programmer OR "game developer" OR "full stack"', "DEV"),
    ('site:devforum.roblox.com "looking for" scripter OR programmer "will pay" OR robux OR usd OR budget', "DEV"),
    ('site:talent.roblox.com OR site:create.roblox.com/talent scripter OR programmer OR "game developer"', "DEV"),
    ('site:reddit.com/r/gameDevClassifieds "[paid]" OR "[hiring]" programmer OR "game developer" OR scripter OR "unreal"', "DEV"),
    ('site:reddit.com/r/forhire "[hiring]" "game developer" OR "game programmer" OR "roblox developer" OR "unreal engine"', "DEV"),
    ('site:upwork.com/freelance-jobs "roblox developer" OR "roblox scripter" OR luau OR "roblox game"', "DEV"),
    ('site:upwork.com/freelance-jobs "unreal engine developer" OR "unreal engine programmer" OR "blueprints" game', "DEV"),
    ('site:reddit.com/r/unrealengine OR site:reddit.com/r/unrealjobs "[hiring]" OR "[paid]" programmer OR developer', "DEV"),
    ('site:x.com ("#robloxdev" OR roblox) hiring OR "looking for" scripter OR programmer paid', "DEV"),
    ('site:builtbybit.com/threads OR site:spigotmc.org/threads hiring OR "looking for" "plugin developer" OR "java developer" paid', "DEV"),
    ('site:fiverr.com/requests OR site:freelancer.com/projects "roblox game" OR "roblox script" OR "unreal engine game"', "DEV"),
    # 3D characters, VTuber models and VRChat avatars (paid, made to order)
    ('site:reddit.com/r/gameDevClassifieds "[paid]" OR "[hiring]" "3d character" OR "3d artist" OR "character artist" OR modeler', "MODEL"),
    ('site:reddit.com/r/VirtualYoutubers OR site:reddit.com/r/vtubers "looking for" OR commission OR hiring "3d model" OR "3d vtuber" paid OR budget', "MODEL"),
    ('site:reddit.com/r/VRchat OR site:reddit.com/r/VRChatAvatars "looking for" OR hiring "avatar" paid OR budget OR commission', "MODEL"),
    ('site:x.com "looking for" OR hiring "3d vtuber" OR "vtuber model" OR "vrm model" artist paid', "MODEL"),
    ('site:upwork.com/freelance-jobs "3d character" OR "character modeling" OR "vtuber model" OR "vrchat avatar"', "MODEL"),
    ('site:artstation.com/jobs contract OR freelance "3D character" OR "character artist" OR "3D generalist"', "MODEL"),
    # FiveM (GTA V roleplay servers): custom Lua scripts
    ('site:forum.cfx.re "looking for" OR hiring OR "[paid]" developer OR scripter OR "custom script"', "DEV"),
    ('site:reddit.com/r/FiveM OR site:reddit.com/r/FiveMRP "[hiring]" OR "looking for" OR paying developer OR scripter', "DEV"),
    ('site:x.com fivem hiring OR "looking for" developer OR scripter qbcore OR esx', "DEV"),
    ('site:upwork.com/freelance-jobs OR site:fiverr.com/requests fivem OR qbcore OR esx script', "DEV"),
    # Fortnite UEFN islands (Verse)
    ('site:reddit.com/r/FortniteCreative OR site:reddit.com/r/UEFN "[hiring]" OR "looking for" OR paid developer OR verse', "DEV"),
    ('site:x.com UEFN hiring OR "looking for" developer OR "verse programmer" OR "map maker" paid', "DEV"),
    ('site:upwork.com/freelance-jobs UEFN OR "fortnite creative" OR "verse" island OR map', "DEV"),
    # Discord bots for gaming communities
    ('site:reddit.com/r/forhire OR site:reddit.com/r/Discord_Bots "[hiring]" "discord bot" gaming OR server OR community', "DEV"),
    ('site:upwork.com/freelance-jobs "discord bot" gaming OR game OR roblox OR minecraft', "DEV"),
    # Minecraft networks: plugins and setup
    ('site:reddit.com/r/admincraft OR site:reddit.com/r/Minecraft_Servers hiring OR "looking for" "plugin developer" OR developer network paid', "DEV"),
    ('site:builtbybit.com/threads "[hiring]" OR "looking for" developer OR "server setup" network', "DEV"),
    # People asking for AI video, video ads, UGC ads, music videos or book trailers
    ('site:reddit.com/r/forhire OR site:reddit.com/r/HungryArtists "[hiring]" "AI video" OR "video ad" OR "UGC" OR "music video"', "VIDEO"),
    ('site:upwork.com/freelance-jobs "AI video" OR "UGC video" OR "AI commercial" OR "video ads"', "VIDEO"),
    ('"looking for" OR "need" OR hiring "AI video creator" OR "UGC creator" OR "AI commercial" OR "music video editor" site:x.com', "VIDEO"),
    ('site:kickstarter.com/projects "video game" OR "indie game" "Unreal Engine" OR "Steam" -"board game" -"card game"', "BUILD"),
    # Paid contract art and game work on job and request boards (listings are buyers by definition)
    ('site:artstation.com/jobs contract OR freelance "3D character artist" OR "trailer" OR "key art" OR "capsule" OR "environment artist"', "ART"),
    ('site:gamedev.net OR site:gamesindustry.biz contract OR freelance artist OR animator OR "trailer" "Unreal Engine"', "MODEL"),
    ('site:freelancer.com/projects "Unreal Engine" trailer OR "3D character" OR "key art" OR "capsule art" OR "game art"', "VIDEO"),
    ('site:peopleperhour.com/freelance-jobs "game trailer" OR "3D character" OR "Steam" art OR "Unreal"', "ART"),
    ('site:upwork.com/freelance-jobs "Steam capsule" OR "key art" OR "game trailer" OR "Unreal Engine" artist OR animator', "ART"),
    ('"looking for" OR "need" OR hiring "Steam capsule art" OR "key art" OR "game trailer" OR "3D character artist" indie game site:x.com', "ART"),
    # Game development: scripting, server setup, plugins, fixes (people who are paying)
    ('site:devforum.roblox.com intitle:hiring scripter OR programmer OR "game developer" paid', "DEV"),
    ('site:reddit.com/r/robloxgamedev OR site:reddit.com/r/forhire "[hiring]" roblox scripter OR programmer OR developer paid', "DEV"),
    ('site:reddit.com/r/admincraft OR site:reddit.com/r/forhire "[hiring]" minecraft plugin OR "server setup" OR developer OR "discord bot" paid', "DEV"),
    ('site:spigotmc.org OR site:builtbybit.com OR site:mc-market.org "looking for" OR hiring "plugin developer" OR "server setup" OR "bug fix" paid', "DEV"),
    # Characters, accessories, clothing, UGC items, rigs and 3D models
    ('site:devforum.roblox.com intitle:hiring OR "looking for" modeler OR "3d artist" OR "character artist" OR "accessory" OR "ugc"', "MODEL"),
    ('site:devforum.roblox.com intitle:"looking for" OR hiring "clothing designer" OR "shirt" OR "hair" OR "avatar" OR "character model"', "MODEL"),
    ('site:reddit.com/r/forhire OR site:reddit.com/r/gameDevClassifieds "[hiring]" roblox modeler OR "3d artist" OR character OR accessories', "MODEL"),
    ('site:reddit.com/r/forhire OR site:reddit.com/r/HungryArtists "[hiring]" minecraft skin OR "custom model" OR "3d model" OR mob', "MODEL"),
    # People building games and servers (recruiting builders, scripters, devs): they will need a trailer and an icon
    ('site:devforum.roblox.com intitle:"looking for" builder OR scripter OR modeler OR developer "my game" OR "our game"', "BUILD"),
    ('site:devforum.roblox.com intitle:hiring scripter OR builder OR developer OR modeler "new game" OR "upcoming game"', "BUILD"),
    ('site:reddit.com/r/robloxgamedev "[hiring]" OR "looking for" scripter OR builder OR modeler "my game"', "BUILD"),
    ('site:reddit.com/r/gameDevClassifieds "[hiring]" OR "[paid]" roblox scripter OR builder OR modeler', "BUILD"),
    ('site:reddit.com/r/admincraft "looking for" builder OR developer OR staff "my server" OR "our server"', "BUILD"),
    ('site:reddit.com/r/Minecraft_Servers OR site:reddit.com/r/minecraftbuddies "looking for" builders OR developers "my server" OR "our server"', "BUILD"),
    ('site:spigotmc.org OR site:builtbybit.com intitle:"looking for" OR hiring builder OR developer "server" minecraft', "BUILD"),
    ('site:devforum.roblox.com "starting a new game" OR "making a new game" "looking for" team', "BUILD"),
    # Subreddits where BUYERS must tag their post [Hiring] or [Paid]: almost no sellers in these results
    ('site:reddit.com/r/forhire "[hiring]" roblox', "ANIM"),
    ('site:reddit.com/r/gameDevClassifieds "[paid]" OR "[hiring]" roblox', "ANIM"),
    ('site:devforum.roblox.com intitle:hiring animator OR animations', "ANIM"),
    ('site:devforum.roblox.com intitle:hiring trailer OR cinematic OR thumbnail OR icon', "VIDEO"),
    # Roblox DevForum, Find and Hire Talent: small teams paying for work right now
    ('site:devforum.roblox.com hiring animator', "ANIM"),
    ('site:devforum.roblox.com "looking for" animator OR animations paid OR commission OR robux', "ANIM"),
    ('site:devforum.roblox.com hiring trailer OR "game trailer" OR cinematic OR "showcase video"', "VIDEO"),
    ('site:devforum.roblox.com hiring thumbnail OR "game icon" OR "thumbnails"', "THUMB"),
    ('site:devforum.roblox.com "my game" "no players" OR "0 players" OR "nobody plays" OR "get players"', "LAUNCH"),
    # Reddit: solo devs and small creators
    ('site:reddit.com/r/robloxgamedev "looking for" OR hiring OR need animator OR animations', "ANIM"),
    ('site:reddit.com/r/robloxgamedev trailer OR thumbnail OR "promo video" "my game"', "VIDEO"),
    ('site:reddit.com/r/robloxgamedev "no players" OR "0 players" OR "how do i get players" OR "nobody plays"', "LAUNCH"),
    ('site:reddit.com/r/ROBLOXStudio "looking for" OR hiring OR need animator OR animation', "ANIM"),
    ('site:reddit.com/r/RobloxDevelopers hiring OR "looking for" animator OR trailer OR thumbnail', "ANIM"),
    ('site:reddit.com/r/roblox "looking for" animator OR "video editor" OR "thumbnail artist"', "ANIM"),
    # X / Twitter
    ('site:x.com roblox "looking for" animator OR "need an animator" OR "hiring an animator"', "ANIM"),
    ('site:x.com "#RobloxDev" "looking for" OR hiring animator OR trailer OR thumbnail', "ANIM"),
    ('site:x.com roblox "need a trailer" OR "game trailer" OR "looking for someone to make"', "VIDEO"),
    # Job boards
    ('site:rohire.dev animator OR animation OR trailer', "ANIM"),
    ('site:create.roblox.com/talent animator OR animation OR trailer OR thumbnail', "ANIM"),
    ('site:talent.roblox.com animator OR animation OR trailer', "ANIM"),
    ('site:itch.io roblox animator OR animation OR trailer "looking for" OR "help wanted"', "ANIM"),
    ('site:upwork.com/freelance-jobs roblox animation OR animator OR trailer OR "video editor"', "ANIM"),
    ('site:fiverr.com/requests OR site:freelancer.com/projects roblox animation OR animator OR trailer', "ANIM"),
    # Minecraft: server owners, small teams and creators hiring
    ('site:reddit.com/r/forhire "[hiring]" minecraft', "VIDEO"),
    ('site:reddit.com/r/gameDevClassifieds "[paid]" OR "[hiring]" minecraft', "ANIM"),
    ('site:builtbybit.com/threads "looking for" OR hiring trailer OR animator OR "video editor" OR thumbnail', "VIDEO"),
    ('site:builtbybit.com minecraft request trailer OR animation OR cinematic', "VIDEO"),
    ('site:spigotmc.org/threads hiring OR "looking for" trailer OR animator OR "video editor"', "VIDEO"),
    ('site:planetminecraft.com/forums hiring OR "looking for" trailer OR animator OR editor', "VIDEO"),
    ('site:reddit.com/r/admincraft "no players" OR "get players" OR "grow my server" OR "advertise my server"', "LAUNCH"),
    ('site:reddit.com/r/admincraft trailer OR "promo video" OR "looking for" editor', "VIDEO"),
    ('site:x.com minecraft "looking for" animator OR "video editor" OR "thumbnail artist" OR trailer', "ANIM"),
    ('site:x.com minecraft server "looking for" trailer OR "promo video" OR cinematic', "VIDEO"),
    ('site:upwork.com/freelance-jobs OR site:fiverr.com/requests minecraft animation OR trailer OR "video editor"', "ANIM"),
]

ROBLOX_HOSTS = ("devforum.roblox.com", "rohire.dev", "create.roblox.com", "talent.roblox.com")
ROBLOX_SUBS = ("/r/robloxgamedev", "/r/roblox", "/r/robloxdevelopers")
MC_HOSTS = ("spigotmc.org", "builtbybit.com", "mc-market.org", "planetminecraft.com", "minecraftforum.net",
            "curseforge.com/minecraft", "modrinth.com")
MC_SUBS = ("/r/admincraft", "/r/minecraft", "/r/minecraftbuddies", "/r/feedthebeast", "/r/minecraftserver")
NEED = [(r"\bai (video|videos|commercial|ad|ads|trailer|music video)\b", 3), (r"\bugc (video|videos|ad|ads|content)\b", 3),
        (r"\b(video|tiktok|facebook|meta|instagram) ads?\b", 3), (r"\b(commercial|product|promo(tional)?|explainer|music) video\b", 3),
        (r"\bbook trailer\b", 3), (r"\bcapsule art\b", 3), (r"\bkey art\b", 3), (r"\bsteam (page|store|capsule|assets?)\b", 2), (r"\bgame art(ist)?\b", 2),
        (r"\bconcept (art|artist)s?\b", 2), (r"\b(environment|technical|vfx|ui|ux|prop|hard[- ]surface|character|3d) artists?\b", 3),
        (r"\b3d (model|modell?er|animator|generalist|artist)s?\b", 2),
        (r"\banimat(or|ors|ion|ions|e)\b", 3), (r"\btrailer\b", 3), (r"\bcinematic", 2), (r"\bcutscene", 2),
        (r"\bthumbnails?\b", 2), (r"\bgame icon", 2), (r"\bvideo editor\b", 3), (r"\bediting\b", 1),
        (r"\beditor\b", 1), (r"\bshowcase video", 2), (r"\bpromo(tional)? video", 2), (r"\bemotes?\b", 2),
        (r"\bvfx\b", 1), (r"\bmoon animator\b", 2), (r"\bblender\b", 1),
        (r"\b(character|avatar|npc|mob|boss) (model|models|design|designs|creation|artist)\b", 3),
        (r"\b(accessor(y|ies)|ugc( items?)?|clothing|clothes|shirts?|pants|hair|hats?|skins?|cosmetics?)\b", 2),
        (r"\b(scripter|scripters|scripting|programmer|programmers|lua|game dev(eloper)?s?|game development|plugin dev(eloper)?s?|"
         r"plugins?|mod(s)? (dev|fix|developer)|server setup|set ?up (a |my |our )?(minecraft |roblox )?server|discord bot|bug ?fix(es|ing)?|"
         r"anti ?cheat|datastore|lag fix|system|ui (designer|design)|map ?maker|builder)\b", 2),
        (r"\b(3d )?(model|models|modell?er|modell?ing|rig|rigging|rigger)\b", 2), (r"\bcustom (character|avatar|skin|model)s?\b", 3),
        (r"no players|0 players|zero players|nobody plays|no one plays|get (more )?players|player count", 3),
        (r"\b(fivem|qb-?core|esx|uefn|verse (code|script|programmer|dev\w*)|redm|discord bots?)\b", 2)]
# Contract and freelance postings on job and request boards are buyers by definition: someone posted a paid need.
JOB_HOSTS = ("artstation.com/jobs", "gamedev.net", "freelancer.com", "peopleperhour.com", "upwork.com", "gamesindustry.biz",
             "workwithindies.com", "remotegamejobs.com", "itch.io/jobs", "guru.com", "indiegamejobs", "gamejobs.co")
CONTRACT = r"\b(contract|freelance|freelancer|part[- ]time|short[- ]term|gig|one[- ]off|project[- ]based|commission|budget|per (hour|day|project|piece|asset)|\$\s?\d|usd|paid)\b"
JOB_PROFILE = re.compile(r"/(u|profile|profiles|freelancers?|users?|portfolio|artists?)/", re.I)
# A post is only a lead when its author is BUYING. One of these must be present.
BUYER = [r"\[\s*(hiring|paid|recruiting|task)\s*\]", r"^\s*hiring\b", r"\bhiring (an?|some|for|\d|experienced|skilled)",
         r"\bis hiring\b", r"\bwe(?:'re| are) hiring\b", r"\bnow hiring\b",
         r"\blooking for (an?|some|someone|somebody|\d+|experienced|skilled|talented|good|reliable)\b(?! (work|job|clients?|commissions?|customers|buyers|projects?|gigs?))",
         r"\bneed(s|ed|ing)? (an?|someone|somebody|some(one)? to|help (with|making))\b",
         r"\bneed(s|ed)? help (setting|fixing|building|creating|developing|scripting|setting up)\b", r"\bwho can (make|animate|edit|do|create)\b",
         r"\b(will|willing to|can|i'?ll) pay\b", r"\bpaying (in )?(\$|usd|robux|\d)", r"\bbudget\b", r"\bseeking (an?|experienced)\b",
         r"\brecruiting\b", r"\bpay(ment)? (is|of|will be|per)\b", r"\bper animation\b"]
# People building a game or server who are recruiting developers, builders, scripters or modelers. They did not ask for our
# service, but a game that is coming together needs a trailer, an icon and thumbnails, so they are worth a short pitch.
BUILD_ROLE = r"\b(builders?|scripters?|programmers?|coders?|modell?ers?|developers?|devs?|3d artists?|ui (designers?|artists?)|vfx artists?|map makers?|world builders?|plugin devs?|java devs?|server staff|team members?)\b"
BUILD_PROJECT = r"\b(my|our|the|a|new) (upcoming |new |small |indie |passion |dream )?(roblox |minecraft )?(game|project|experience|server|smp|network|survival|rpg|simulator|tycoon|obby|map|modpack|studio|team)\b"
# Any sign that the author is SELLING removes the post. These are other freelancers, not buyers.
SELLER = [r"\bfor hire\b", r"\[\s*(fh|for hire|offering|selling|available)\s*\]", r"\bhire me\b",
          r"\bcommissions? (are )?(open|available)\b", r"\b(open|available) for (commissions?|work|hire|projects?|orders)\b",
          r"\b(accepting|taking) (commissions?|orders|clients|requests|work)\b",
          r"\blooking for (work|a job|jobs|clients?|commissions?|customers|buyers|projects?|gigs?|opportunities)\b",
          r"\bi(?:'?m| am) an? [\w\s\-]{0,30}(animator|editor|designer|artist|modell?er|builder|scripter|developer|freelancer)\b",
          r"\b(i|we) (make|create|do|offer|provide|sell|design|edit|animate) [\w\s]{0,20}(for (you|your)|animations|trailers|thumbnails|icons|edits|gfx)\b",
          r"\b(my|our) (portfolio|services|prices|pricing|rates|work|showcase|commissions)\b",
          r"\bstarting (at|from)\b", r"\bprices? (start|from|list)\b", r"\bslots?\b( open| left| available)?", r"\bcheap\b",
          r"\bdm (me )?(for|to order|if you)\b", r"\bcontact me\b", r"\bcheck out my\b", r"\bfiverr\.com/(?!requests)",
          r"\bgfx (artist|designer|commissions)\b", r"^\s*\[?\s*(portfolio|showcase|services|commissions)\b",
          r"\b(animation|animator|editing|thumbnail|gfx|trailer|cinematic|ugc|modeling|building) (portfolio|services|commissions)\b",
          r"\[\s*(closed|filled)\s*\]", r"\b(closed|filled)\b\s*[\]\)|:\-]", r"^\s*(closed|filled)\b",
          r"\btutorial\b", r"\bhow to (animate|make an? (animation|trailer|thumbnail))\b", r"\btop \d+\b", r"\bfree download\b"]
UNPAID = [r"\bunpaid\b", r"\bvolunteer", r"\bpercentage only\b", r"% of (the )?(revenue|profit|earnings)",
          r"\brevenue share\b", r"\bprofit share\b", r"\bfor free\b", r"\bno pay\b", r"\bexposure\b"]
DOMAIN_BONUS = {"devforum.roblox.com": 2, "rohire.dev": 2, "create.roblox.com": 2, "talent.roblox.com": 2,
                "reddit.com": 1, "x.com": 0, "twitter.com": 0, "itch.io": 0, "upwork.com": 1}


def _hits(patterns, text):
    return sum(1 for p in patterns if re.search(p, text, re.I))


def norm_url(url):
    u = urllib.parse.urlsplit(url.strip())
    host = u.netloc.lower().replace("www.", "").replace("old.reddit.com", "reddit.com").replace("twitter.com", "x.com")
    return f"{host}{u.path.rstrip('/')}"


def host_of(url):
    return urllib.parse.urlsplit(url).netloc.lower().replace("www.", "").replace("old.", "")


def age_hours(date_text):
    """Hours since the post, from Serper's date text ("2 hours ago", "Nov 8, 2026"), or None when unknown."""
    t = (date_text or "").strip().lower()
    if not t:
        return None
    m = re.search(r"(\d+)\s*(minute|hour|day|week|month)s?\s+ago", t)
    if m:
        return int(m.group(1)) * {"minute": 1 / 60, "hour": 1, "day": 24, "week": 168, "month": 720}[m.group(2)]
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%Y-%m-%d"):
        try:
            d = datetime.strptime(date_text.strip(), fmt).replace(tzinfo=timezone.utc)
            return max(0.0, (datetime.now(timezone.utc) - d).total_seconds() / 3600)
        except ValueError:
            continue
    return None


def recency_bonus(date_text):
    h = age_hours(date_text)
    if h is None:
        return 0
    return 3 if h <= 24 else (2 if h <= 72 else (1 if h <= 168 else -2))


def age_text(date_text):
    h = age_hours(date_text)
    if h is None:
        return ""
    if h < 1:
        return "posted under an hour ago"
    if h < 48:
        return f"posted about {int(h)} hour{'s' if int(h) != 1 else ''} ago"
    return f"posted about {int(h // 24)} days ago"


DEV_ROLE = r"\b(scripters?|programmers?|builders?|coders?|game devs?|game developers?|roblox developers?|luau?|full[- ]stack|plugin dev\w*|java devs?|unreal (engine )?(dev\w*|programmer)|blueprints?|gameplay programmer|systems? (dev\w*|programmer))\b"

# What the poster wants done, in words a developer would use: drives the reply draft.
ROLES = [
    (r"\b(scripters?|programmers?|coders?|luau?|scripting|full[- ]stack|systems?)\b", "a scripter", "Luau scripting and game systems (combat, data saving, shops, UI logic)"),
    (r"\b(builders?|map(s| maker)?|environment|level design)\b", "a builder", "map and level building"),
    (r"\b(modell?ers?|3d artists?|models?|blender)\b", "a 3D modeller", "3D models and characters in Blender"),
    (r"\b(ui|gui|interface)\b", "a UI designer", "UI design and scripting"),
    (r"\b(animators?|animations?)\b", "an animator", "animations (R6 and R15)"),
    (r"\b(vfx|effects|particles)\b", "a VFX artist", "VFX"),
    (r"\b(plugins?|spigot|paper|java devs?)\b", "a plugin developer", "Minecraft plugins (Java, Paper and Spigot)"),
    (r"\b(unreal|blueprints?|ue5|ue4)\b", "an Unreal developer", "Unreal Engine gameplay and Blueprints"),
]


NICHE_DEV = {   # niche: (what they build, what the team does there)
    "roblox": ("Roblox games", "Luau scripting, game systems, maps, UI and complete games"),
    "minecraft": ("Minecraft servers", "plugins (Java, Paper and Spigot), server setup and builds"),
    "unreal": ("Unreal Engine games", "Unreal Engine gameplay, Blueprints and game systems"),
    "fivem": ("FiveM servers", "FiveM Lua scripts on QBCore and ESX: jobs, vehicles, phones, heists and custom systems"),
    "uefn": ("Fortnite creators and brands", "UEFN islands in Verse and Unreal: game modes, devices and custom systems"),
    "discord": ("gaming communities", "Discord bots: tickets, moderation, economy, game stats and server tools"),
}
OWN_OFFER = ("fivem", "uefn", "discord")   # niches where the scripting words mean their own language, not Luau


def wanted_roles(text):
    """[(who they want, what we do)] in the order they appear in the post, at most 2."""
    t = (text or "").lower()
    hits = sorted(((m.start(), who, what) for pat, who, what in ROLES for m in [re.search(pat, t)] if m), key=lambda x: x[0])
    out = []
    for _, who, what in hits:
        if who not in [o[0] for o in out]:
            out.append((who, what))
    return out[:2]


def dev_reply(text, niche):
    """A developer's reply to a job post, about the exact role it asks for."""
    roles = wanted_roles(text)
    game, default = NICHE_DEV.get(niche, NICHE_DEV["roblox"])
    if niche in OWN_OFFER:
        extra = [r for r in roles if r[0] in ("a builder", "a 3D modeller", "a UI designer", "an animator", "a VFX artist")]
        return (f"Hey, saw your post. My team and I do {default}" + (f", plus {' and '.join(r[1] for r in extra)}" if extra else "")
                + f" for {game}, and can take this on. What's the scope, and what timeline and budget are you working with?")
    if roles:
        who = " and ".join(r[0] for r in roles)
        what = " and ".join(r[1] for r in roles)
        return (f"Hey, saw you're looking for {who}. My team and I do {what} for {game}, and can take this on. "
                "What's the scope, and what timeline and budget are you working with?")
    return (f"Hey, my team and I build {game}: {default}. "
            "What do you need built, and what's your timeline and budget?")


def classify(text, hint):
    t = text.lower()
    if re.search(NO_PLAYERS, t):
        return "LAUNCH"
    if re.search(DEV_ROLE, t):
        return "DEV"      # hiring a scripter, programmer or developer: answer as a developer, never with thumbnails
    if re.search(r"youtube|channel|video editor|subscribers|\byt\b", t):
        return "YTER"
    if re.search(r"trailer|cinematic|cutscene|showcase video|promo(tional)? video", t):
        return "VIDEO"
    if re.search(r"capsule art|key art|steam (page|store|capsule)|concept art|game art|\blogo\b|ui artist|illustrat", t):
        return "ART"
    if re.search(r"thumbnail|game icon", t):
        return "THUMB"
    if re.search(r"animat|\bemotes?\b", t):
        return "ANIM"
    if re.search(r"character|avatar|accessor|ugc|clothing|clothes|shirt|pants|hair|\bhat|skin|cosmetic|\bmodel|modell?er|\brig|npc|\bmob\b", t):
        return "MODEL"
    if re.search(r"script|program|\blua\b|develop|plugin|\bmods?\b|server setup|set ?up|discord bot|bug|anti ?cheat|datastore|lag|\bsystem|\bui\b|map ?maker|builder", t):
        return "DEV"
    return hint


def niche_of(item):
    """'roblox', 'minecraft' or '' for a search result."""
    link = item.get("link", "").lower()
    text = f"{item.get('title', '')} {item.get('snippet', '')}".lower()
    if re.search(r"\bfivem\b|\bcfx\b|qb-?core|\besx\b|gta ?(v|5)? ?rp\b|\bredm\b", text) or "forum.cfx.re" in link or "/r/fivem" in link:
        return "fivem"
    if re.search(r"\buefn\b|fortnite creative|\bverse (code|script|programmer|dev)|creative 2\.0", text) or "/r/uefn" in link or "/r/fortnitecreative" in link:
        return "uefn"
    if re.search(r"\bdiscord bots?\b", text):
        return "discord"
    if re.search(r"\bv-?tubers?\b|\bvrm\b|vrchat|vroid|\bavatar (commission|model|creator)", text) or "/r/virtualyoutubers" in link or "/r/vtubers" in link or "/r/vrchat" in link:
        return "vtuber"
    if "minecraft" in text or any(h in link for h in MC_HOSTS) or any(s in link for s in MC_SUBS):
        return "minecraft"
    if "roblox" in text or any(h in link for h in ROBLOX_HOSTS) or any(s in link for s in ROBLOX_SUBS):
        return "roblox"
    if "fortnite" in text:
        return "fortnite"
    if "valorant" in text:
        return "valorant"
    if re.search(r"\bgaming (channel|youtube|content)|\bgaming youtuber|\blet'?s plays?\b|\bgamer\b", text) and \
            re.search(r"r/(newtubers|thumbnails|youtubers)|forhire|hungryartists|hireanartist", link):
        return "gaming"
    if re.search(r"\bai (video|videos|commercial|ad|ads|trailer|music video)\b|\bugc (video|videos|ad|ads|content|creator)\b|"
                 r"\b(video|tiktok|facebook|meta|instagram) ads?\b|\bcommercial video\b|\bproduct (video|ad)\b|\bmusic video\b|"
                 r"\bbook trailer\b|\bpromo(tional)? video\b|\bexplainer video\b", text):
        return "aivideo"
    if re.search(r"unreal engine|\bue[45]\b|\bsteam\b.{0,40}(page|capsule|release|launch|store)|indie (game|dev|studio)|video game|"
                 r"game (studio|trailer|artist|developer|art)|capsule art|key art|3d character|steam capsule", text):
        return "unreal"
    return ""


NICHE_NAME = {"fivem": "FiveM", "uefn": "Fortnite UEFN", "discord": "Discord bots", "aivideo": "AI video", "vtuber": "VTuber", "unreal": "Unreal Engine", "roblox": "Roblox", "minecraft": "Minecraft", "fortnite": "Fortnite", "valorant": "Valorant", "gaming": "gaming"}


def is_roblox(item):
    return bool(niche_of(item))


BOILERPLATE = re.compile(r"\s*[-|:]\s*(find and hire talent|collaboration|developer forum|roblox|reddit|itch\.io|"
                         r"spigotmc|builtbybit|planet minecraft|minecraft forum|"
                         r"r/\w+|x|twitter|community|help wanted or offered)\b.*$", re.I)
NO_PLAYERS = (r"no players|0 players|zero players|nobody plays|no one plays|get (more )?players|no visits|0 visits|"
              r"player count|grow (my|our) server|server is (dead|empty)|advertis(e|ing) (my|our) server")


def clean_text(item):
    """Title without the site name ("... - Find and Hire Talent - Developer Forum") plus the snippet."""
    title = BOILERPLATE.sub("", item.get("title", ""))
    return f"{title} {item.get('snippet', '')}", title


def is_seller(item):
    text, title = clean_text(item)
    return _hits(SELLER, text) > 0 or _hits(SELLER, title) > 0


# Posts that look like hiring to a keyword match but are not someone buying our services.
NOT_BUYER = re.compile(r"\b(investors?|investment|investing|funding|fundraising|venture|angel|seed round|co-?founders?|business partners?|"
                       r"looking for (an? )?(partners?|publishers?)|publishers?|publishing deal|join (my|our|the) (team|project|studio)|"
                       r"feedback|critique|rate my|review my|play ?testers?|beta test|testers?|volunteers?|student project|school project|"
                       r"for fun|hobby (project|game)|portfolio piece)\b", re.I)
PAYMENT = re.compile(r"\b(hiring|\[paid\]|paid|pay(ing|ment)?|budget|salary|compensat\w*|per (hour|day|week|month|project|piece|asset|animation|thumbnail|task)|"
                     r"usd|robux|commissions?)\b|\$\s?\d", re.I)


STRICT_PAY = re.compile(r"\b(\[paid\]|paid|pay(ing|ment)?|budget|salary|compensat\w*|per (hour|day|week|month|project|piece|asset|animation|thumbnail|task)|"
                        r"usd|robux|commissions?)\b|\$\s?\d", re.I)


def rule_score(item, hint):
    """Returns (score, type) or (0, None) when the result is not a BUYER lead."""
    text, _ = clean_text(item)
    if not is_roblox(item) or is_seller(item):
        return 0, None
    if NOT_BUYER.search(text):
        return 0, None    # an investor, co-founder, feedback or team-up post: not someone buying a service
    if _hits(UNPAID, text) and not STRICT_PAY.search(text):
        return 0, None    # revenue share, volunteer or exposure only
    need = min(6, sum(w for p, w in NEED if re.search(p, text, re.I)))
    link = item.get("link", "").lower()
    if "kickstarter.com/projects" in link and niche_of(item) == "unreal" and not is_seller(item):
        return 6 + recency_bonus(item.get("date", "")), "BUILD"   # a live crowdfunded game: budget, deadline and a gap to fill
    if any(h in link for h in JOB_HOSTS) and not JOB_PROFILE.search(link) and not is_seller(item):
        contract = bool(re.search(CONTRACT, text, re.I))
        if need == 0 or (re.search(r"\bfull[- ]time\b", text, re.I) and not contract) or _hits(UNPAID, text):
            return 0, None
        return need + 3 + (2 if contract else 0) + recency_bonus(item.get("date", "")), classify(text, "ART")
    struggling = bool(re.search(NO_PLAYERS, text, re.I)) and bool(re.search(r"\b(my|our) (first |new |own )?(roblox |minecraft )?(game|experience|server|smp|network)\b", text, re.I))
    buyer = _hits(BUYER, text)
    seeking = bool(re.search(r"\b(looking for|we need|i need|need an?|needed|hiring|seeking|recruiting|wanted)\b", text, re.I))
    if need == 0 and (buyer or seeking) and STRICT_PAY.search(text) and re.search(BUILD_ROLE, text, re.I) and re.search(BUILD_PROJECT, text, re.I):
        score = 3 + min(2, buyer + (1 if seeking else 0)) + recency_bonus(item.get("date", "")) + DOMAIN_BONUS.get(host_of(item.get("link", "")), 0)
        return (score - 7 if _hits(UNPAID, text) else score), "BUILD"
    if buyer == 0 and seeking and STRICT_PAY.search(text) and (re.search(DEV_ROLE, text, re.I) or niche_of(item) in OWN_OFFER):
        buyer = 1   # "looking for a developer, paid": a buyer even without a [hiring] tag
    if need == 0 or (buyer == 0 and not struggling):
        return 0, None
    kind = classify(text, hint)
    if kind == "DEV" and (not STRICT_PAY.search(text)
                          or re.search(r"\bhow (do|can|to|would)\b|\bwhy (is|does|doesn'?t|won'?t|isn'?t)\b|\b(error|not working|help me)\b", clean_text(item)[1], re.I)):
        return 0, None   # a hobbyist asking a question, not a buyer
    score = need + min(6, 3 * buyer) + (3 if struggling else 0) + recency_bonus(item.get("date", ""))
    score += DOMAIN_BONUS.get(host_of(item.get("link", "")), 0)
    if _hits(UNPAID, text):
        score -= 4
    return score, ("VIDEO" if niche_of(item) == "aivideo" else classify(text, hint))


TEMPLATES = {
    "ANIM": ("Hey, I make Roblox animations (R6 and R15, combat, idles, emotes, cutscenes). I can send a few "
             "samples that match your game's style. How many animations do you need and what rig are you using?"),
    "VIDEO": ("Hey, I make Roblox game trailers and cinematics, the short kind that work for the game page, "
              "TikTok and YouTube Shorts. If you send me the game link I can tell you what shots I would use "
              "and send a couple of past examples."),
    "THUMB": ("Hey, I do Roblox thumbnails and game icons. A better icon is usually the cheapest way to get more "
              "clicks from the discover page. Send the game link and I will tell you what I would change."),
    "LAUNCH": ("Most new games get stuck there because the icon and thumbnail do not get clicks, so the algorithm "
               "never tests the game with more players. A short trailer for Shorts and TikTok plus a stronger "
               "icon usually helps more than ads at the start. What is the game link? Happy to give honest feedback."),
    "YTER": ("Hey, I edit Roblox videos and make thumbnails and animated intros for smaller channels. If you "
             "share your channel I can tell you what I would change on a thumbnail or an edit."),
}
TEMPLATES_MC = {
    "ANIM": ("Hey, I make Minecraft animations in Blender (characters, mobs, cinematics) and can send a few samples "
             "close to what you need. How long is the piece and do you have the rigs already?"),
    "VIDEO": ("Hey, I make Minecraft server trailers and cinematics, the short kind that work on server lists, "
              "TikTok and Shorts. If you send me the server IP or a few screenshots I can tell you what shots I would use "
              "and send a couple of past examples."),
    "THUMB": ("Hey, I do Minecraft thumbnails and server banners. Send me the video or server and I will tell you "
              "what I would change to get more clicks."),
    "LAUNCH": ("Most new servers get stuck there because the listing has no trailer and a weak banner, so people scroll "
               "past. A 30 second trailer for the server lists, TikTok and Shorts usually helps more than paid ads at "
               "the start. What kind of server is it? Happy to give honest feedback."),
    "YTER": ("Hey, I edit Minecraft videos and make thumbnails and animated intros for smaller channels. If you share "
             "your channel I can tell you what I would change on a thumbnail or an edit."),
}
TEMPLATES["DEV"] = ("Hey, my team and I do full Roblox game development: Luau scripting, game systems, map building, UI and complete games, "
                    "plus the trailer and art for launch. What do you need built or fixed, and what's your timeline?")
TEMPLATES_MC["DEV"] = ("Hey, my team and I handle Minecraft server development: setup, plugins and mods, custom maps and builds, and fixes. "
                       "What do you need done, and what's the setup (Java or Bedrock, version)?")
TEMPLATES["ART"] = ("Hey, I make game key art, logos and store page graphics. Could you send the game page or a few screenshots, and tell me which assets you need?")
TEMPLATES_MC["ART"] = TEMPLATES["ART"]
TEMPLATES["MODEL"] = ("Hey, I make Roblox characters, accessories and 3D models (Blender, rigged if you need it). "
                      "What do you need made, and what is it for?")
TEMPLATES_MC["MODEL"] = ("Hey, I make Minecraft skins, custom character and mob models and Blender renders. "
                         "What do you need made, and what is it for?")
TEMPLATES["BUILD"] = ("Hey, saw you're putting your game together. My team and I do Roblox development: scripting, map building "
                      "and full game systems, and we also make the trailer, icon and thumbnails for launch. "
                      "Which roles are you still looking to fill, and what's the timeline?")
TEMPLATES_MC["BUILD"] = ("Hey, saw you're putting your server together. My team and I do Minecraft server development: builds and maps, "
                         "plugins and setup, plus the trailer and banner for launch. Which parts are you still looking for help with?")
def swap_game(text, niche):
    """Reply drafts are written for Roblox and Minecraft; other games get the same text with the game name swapped."""
    if niche in ("roblox", ""):
        return text
    name = NICHE_NAME.get(niche, niche.title())
    text = re.sub(r"\s*\(R6 and R15[^)]*\)", "", text).replace("rig are you using", "style are you after").replace("R6 and R15", "")
    return text.replace("Roblox", name)


TEMPLATES_UE = {
    "ART": "Hey, my team and I make Steam capsule and key art, logos and store page graphics for indie games. Could you send the Steam page or a few screenshots, and tell me which assets you need?",
    "VIDEO": "Hey, my team and I make game trailers and cinematics, including Unreal Engine ones, for Steam pages and socials. What's the game, how long should the trailer be, and when's the release?",
    "MODEL": "Hey, my team and I make 3D characters, modelled, textured and rigged to be game-ready for Unreal Engine. What's the character, what style, and how many do you need?",
    "ANIM": "Hey, my team and I do character animation for Unreal Engine games and cinematics. What rig are you on, and how many animations do you need?",
    "DEV": "Hey, my team and I do Unreal Engine game development. What do you need built or fixed, and what's your timeline?",
    "BUILD": "Hey, my team and I make Steam capsule and key art, trailers and 3D characters for indie games. Which of those is on your list before launch?",
}
TEMPLATES_UE["THUMB"] = TEMPLATES_UE["LAUNCH"] = TEMPLATES_UE["YTER"] = TEMPLATES_UE["BUILD"]


TEMPLATE_VT = ("Hey, my team and I make 3D VTuber and VRChat avatars: modelled, textured and rigged, ready for VSeeFace, VTube Studio "
               "and VRChat. What style are you after, and do you have reference art?")
TEMPLATE_AIV = ("Hey, we make AI video: UGC-style ads, product spots, music videos and cinematic trailers, without a film shoot. "
                "What's the product or story, how long should it be, and where will it run?")


def template_for(kind, niche, text=""):
    if niche == "vtuber":
        return TEMPLATE_VT
    if kind in ("DEV", "BUILD") and niche != "aivideo":
        return dev_reply(text, niche)
    if niche == "aivideo":
        return TEMPLATE_AIV
    if niche == "unreal":
        return TEMPLATES_UE.get(kind) or TEMPLATES_UE["BUILD"]
    if niche == "minecraft":
        return TEMPLATES_MC.get(kind) or TEMPLATES[kind]
    return swap_game(TEMPLATES[kind], niche)


LABEL = {"ART": "Needs game art (capsule, key art, concept, logo)", "DEV": "Needs game development (scripting, server setup, plugins, fixes)", "MODEL": "Needs characters, accessories or 3D models",
         "BUILD": "Building a game or server and hiring dev roles (pitch your dev work for the roles they need)", "ANIM": "Needs animations", "VIDEO": "Needs a trailer or cinematic", "THUMB": "Needs thumbnails or icon",
         "LAUNCH": "Game or server launched, no players yet", "YTER": "YouTuber needs editing"}

SYSTEM_PROMPT = """You help Samuel, who runs Iffy Studio, a small game development team. Their main work is paid game development:
Roblox games (Luau scripting, game systems, UI, map building, complete games), Minecraft servers (plugins, setup, builds),
Unreal Engine games, FiveM server scripts (Lua, QBCore and ESX), Fortnite UEFN islands (Verse), Discord bots for gaming
communities, and 3D work: game-ready 3D characters, VTuber models and VRChat avatars (a top priority), models and animation. They also make trailers, key art and thumbnails, but those
are a side line. You judge a public post found by search.
Reply with JSON only, no other text, with these keys:
fit: 0 to 10, how likely the poster would pay Samuel's team for this. The poster must be a BUYER. Score 0 for anyone
selling or advertising their own services (developers, animators, editors, artists, portfolios, commissions open),
and 0 to 2 for closed or filled jobs, tutorials, unpaid or profit share only requests, and anyone who looks under 16.
Game development work (scripting, programming, systems, building, full games, plugins) scores highest when it is paid.
type: one of DEV, BUILD, MODEL, ANIM, ART, VIDEO, THUMB, LAUNCH, YTER, SKIP (DEV = pays for scripting, programming, game systems,
full game development, server setup, plugins, mods, bug fixes; not a hobbyist asking how to do something) (BUILD = recruiting
developers, scripters, builders or modellers for their own game or server) (MODEL = wants characters, avatars, accessories,
clothing, UGC items, rigs or 3D models) (ART = capsule art, key art, concept art, logos, store page graphics)
who: solo dev, small team, studio, youtuber or other
budget: the budget or pay if stated, else empty
summary: at most 20 words on what they need
reply: 2 to 4 short sentences Samuel could post or DM. Answer EXACTLY the role or work the post asks for: if they want a scripter,
talk about scripting the systems they describe; if they want a builder, building. Never pitch thumbnails, trailers or icons unless
the post asks for them. Say it is Samuel and his team. Mention one concrete thing from their post. Ask one useful scoping question
(scope, deadline, budget, game link). Casual, no hype, no links, no dashes of any kind, never suggest a call."""


def ai_judge(item):
    if not ANTHROPIC_KEY:
        return None
    body = json.dumps({
        "model": MODEL, "max_tokens": 500, "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content":
                      f"Source: {host_of(item['link'])}\nTitle: {item.get('title', '')}\n"
                      f"Snippet: {item.get('snippet', '')}\nURL: {item['link']}"}],
    }).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, method="POST", headers={
        "x-api-key": ANTHROPIC_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
        out = json.loads(text)
        out["fit"] = int(out.get("fit", 0))
        out["reply"] = clean_reply(out.get("reply", ""))
        return out
    except Exception as e:  # any failure falls back to rules and templates
        print(f"  ai skipped: {e}")
        return None


def clean_reply(text):
    text = re.sub(r"\s*(?:—|–|--|\s-\s)\s*", ", ", text)
    return re.sub(r"(?<=\w)-(?=\w)", " ", text).strip()


# =========================================================================== source 2: YouTube email leads
YT_TOPICS = [
    "roblox story", "roblox funny moments", "roblox brookhaven", "roblox obby", "roblox horror", "roblox devlog",
    "making a roblox game", "roblox but", "roblox tycoon", "roblox blox fruits", "roblox shorts",
    "roblox studio tutorial", "roblox edit", "roblox doors", "roblox pet simulator", "roblox adopt me",
    "roblox bedwars", "roblox jailbreak", "roblox murder mystery 2", "roblox tower defense", "roblox anime game",
    "roblox simulator", "roblox roleplay", "roblox dress to impress", "roblox grow a garden", "roblox rivals",
    "roblox the strongest battlegrounds", "roblox piggy", "roblox natural disaster", "roblox speedrun",
    "roblox challenge", "roblox trolling", "roblox hide and seek", "roblox family roleplay", "roblox scary story",
    "roblox animation story", "roblox lets play", "roblox update", "roblox new game", "roblox game review",
    "my roblox game", "roblox game dev", "roblox scripting", "roblox building", "roblox ugc",
    "roblox outfit ideas", "roblox avatar", "roblox fashion", "roblox minigames", "roblox with friends",
]
YT_TOPICS_MC = [
    "minecraft smp", "minecraft hardcore", "minecraft survival", "minecraft lets play", "minecraft modded",
    "minecraft but", "minecraft challenge", "minecraft manhunt", "minecraft animation", "minecraft story",
    "minecraft build", "minecraft redstone", "minecraft server", "minecraft bedwars", "minecraft pvp",
    "minecraft skyblock", "minecraft speedrun", "minecraft horror", "minecraft mods", "minecraft modpack",
    "minecraft roleplay", "minecraft parkour", "minecraft funny moments", "minecraft update", "minecraft shorts",
    "minecraft bedrock", "minecraft create mod", "minecraft 100 days", "minecraft cobblemon", "minecraft tutorial",
    "minecraft devlog", "making a minecraft server", "minecraft plugin", "minecraft lifesteal", "minecraft trolling",
]
YT_TOPICS_FN = [
    "fortnite funny moments", "fortnite zero build", "fortnite creative", "fortnite chapter", "fortnite ranked",
    "fortnite montage", "fortnite shorts", "fortnite tips", "fortnite challenge", "fortnite season",
    "fortnite skins", "fortnite custom game", "fortnite lets play", "fortnite clips", "fortnite 1v1",
    "fortnite map code", "fortnite UEFN", "fortnite reload", "fortnite OG", "fortnite tournament",
]
YT_TOPICS_VAL = [
    "valorant ranked", "valorant highlights", "valorant montage", "valorant clutch", "valorant tips",
    "valorant funny moments", "valorant shorts", "valorant agent guide", "valorant immortal", "valorant ace",
    "valorant lineups", "valorant radiant", "valorant gameplay", "valorant clips", "valorant episode",
    "valorant 1v5", "valorant custom", "valorant tournament", "valorant new agent", "valorant sova",
]
LANGS = [l.strip() for l in os.getenv("SCOUT_LANGS", "").split(",") if l.strip()]   # foreign-language YouTuber runs (thumbnail pitch): paused
PAY_REGIONS = [r.strip() for r in os.getenv("PAY_REGIONS", "US,GB,CA,AU,US,NZ,IE,US,SG,AE").split(",") if r.strip()]
LANG_NICHES = ("roblox", "minecraft")
LANG_REGIONS = {"pt": ["BR", "PT"], "es": ["MX", "ES", "AR", "CL", "CO"], "fr": ["FR", "CA", "BE", "CH"], "ja": ["JP"]}
LANG_NAME = {"ja": "Japanese", "pt": "Portuguese", "es": "Spanish", "fr": "French", "en": "English"}
LANG_TOPICS = {
    "pt": {"roblox": ["roblox brasil", "roblox história", "roblox engraçado", "roblox obby", "roblox terror", "criando um jogo no roblox",
                      "roblox tycoon", "roblox adopt me", "roblox brookhaven rp", "roblox blox fruits", "roblox shorts", "roblox roleplay"],
           "minecraft": ["minecraft sobrevivência", "minecraft servidor", "minecraft mods", "minecraft hardcore", "minecraft série",
                         "minecraft construção", "minecraft redstone", "minecraft modpack", "minecraft shorts", "minecraft animação",
                         "minecraft desafio", "minecraft brasil"]},
    "es": {"roblox": ["roblox español", "roblox historia", "roblox divertido", "roblox obby", "roblox terror", "creando un juego en roblox",
                      "roblox tycoon", "roblox brookhaven", "roblox adopt me", "roblox shorts", "roblox roleplay", "roblox blox fruits"],
           "minecraft": ["minecraft supervivencia", "minecraft servidor", "minecraft mods", "minecraft hardcore", "minecraft serie",
                         "minecraft construcción", "minecraft redstone", "minecraft modpack", "minecraft shorts", "minecraft animación",
                         "minecraft reto", "minecraft español"]},
    "ja": {"roblox": ["ロブロックス 実況", "roblox 実況", "ロブロックス ゲーム", "roblox 日本", "ロブロックス 脱出", "roblox ホラー"],
           "minecraft": ["マイクラ 実況", "マインクラフト 実況", "マイクラ 建築", "マイクラ サバイバル", "マイクラ ハードコア", "マイクラ MOD"]},
    "fr": {"roblox": ["roblox français", "roblox histoire", "roblox drôle", "roblox obby", "roblox horreur", "créer un jeu roblox",
                      "roblox tycoon", "roblox brookhaven", "roblox adopt me", "roblox shorts", "roblox roleplay", "roblox blox fruits"],
           "minecraft": ["minecraft survie", "minecraft serveur", "minecraft mods", "minecraft hardcore", "minecraft série",
                         "minecraft construction", "minecraft redstone", "minecraft modpack", "minecraft shorts", "minecraft animation",
                         "minecraft défi", "minecraft français"]},
}


def lang_run():
    """Language scouting runs about three times a day (at least 7 hours apart) to stay inside the YouTube quota."""
    if "--langs" in ARGS:
        return True
    path = os.path.join(STATE_DIR, "last_lang.txt")
    try:
        last = float(open(path).read().strip() or 0)
    except Exception:
        last = 0
    now = datetime.now(timezone.utc).timestamp()
    if now - last < 7 * 3600:
        return False
    if not DRY:
        os.makedirs(STATE_DIR, exist_ok=True)
        open(path, "w").write(str(now))
    return True


YT_TOPICS_UE = [
    "unreal engine devlog", "unreal engine 5 indie game devlog", "my first game unreal engine 5", "solo dev unreal engine",
    "indie game devlog steam page", "unreal engine 5 horror game devlog", "unreal engine 5 survival game dev",
    "making a game in unreal engine 5", "unreal engine game trailer indie", "unreal engine 5 gameplay prototype",
    "unreal engine indie game wishlist", "unreal engine 5 fps game devlog", "unreal engine rpg devlog",
    "unreal engine 5 blueprint game devlog", "unreal engine steam release devlog", "one year making a game unreal",
    "unreal engine 5 stylized game devlog", "unreal engine multiplayer game devlog", "indie game release steam unreal",
    "unreal engine 5 demo steam next fest",
]
YT_TOPICS_VT = ["vtuber debut", "new vtuber", "vtuber model reveal", "pngtuber", "vtuber clips", "indie vtuber",
                "vtuber stream highlights", "vtuber gaming", "vtuber 3d debut", "small vtuber", "vtuber art stream", "envtuber"]
YT_TOPICS_BY = {"vtuber": YT_TOPICS_VT, "unreal": YT_TOPICS_UE, "roblox": YT_TOPICS, "minecraft": YT_TOPICS_MC, "fortnite": YT_TOPICS_FN, "valorant": YT_TOPICS_VAL}
# Popular recent videos whose comment sections are read for small creators (rotated)
BIG_VIDEO_QUERIES = {
    "roblox": ["roblox", "roblox brookhaven", "roblox funny", "roblox obby", "roblox horror", "roblox story",
               "roblox update", "roblox new game", "roblox challenge", "roblox animation"],
    "minecraft": ["minecraft", "minecraft smp", "minecraft hardcore", "minecraft manhunt", "minecraft mods",
                  "minecraft animation", "minecraft challenge", "minecraft but", "minecraft update", "minecraft 100 days"],
    "fortnite": ["fortnite", "fortnite funny", "fortnite zero build", "fortnite season", "fortnite montage",
                 "fortnite challenge", "fortnite creative", "fortnite chapter", "fortnite ranked", "fortnite clips"],
    "unreal": ["unreal engine", "unreal engine devlog", "unreal engine 5", "indie game devlog", "made a game unreal engine"],
    "valorant": ["valorant", "valorant highlights", "valorant ranked", "valorant montage", "valorant clutch",
                 "valorant funny", "valorant tips", "valorant agent", "valorant ace", "valorant episode"],
}
YT_SERPER = [
    'site:youtube.com roblox "@gmail.com" "business"',
    'site:youtube.com roblox "business inquiries" "@gmail.com"',
    'site:youtube.com roblox devlog "@gmail.com" OR "@outlook.com"',
    'site:youtube.com roblox "for business" "@gmail.com" subscribers',
    'site:youtube.com roblox story "@gmail.com"',
    'site:youtube.com "roblox" "contact" "@gmail.com" OR "@hotmail.com" OR "@outlook.com"',
    'site:youtube.com roblox "sponsorships" OR "collabs" "@gmail.com"',
    'site:youtube.com roblox obby OR tycoon "@gmail.com"',
    'site:youtube.com roblox horror "@gmail.com"',
]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+(?:@|\s?\[at\]\s?|\s?\(at\)\s?)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
BAD_EMAIL = re.compile(r"noreply|no-reply|example\.|@youtube|@google|@roblox|support@|privacy@|abuse@|\.png$|\.jpg$", re.I)
# Signs a channel is run by a child. These are skipped: no email, no outreach.
CHILD = [r"\bi(?:'?m| am) (?:[5-9]|1[0-5])\b", r"\b(?:[5-9]|1[0-5]) ?(?:years? old|yo|y/o)\b",
         r"\bmy (?:mom|mum|dad|mother|father|parents?) (?:runs|manages|helps|uploads)",
         r"\bparent(?:s|al)? (?:email|managed|supervised)", r"\bkid(?:s)? channel\b", r"\bi(?:'?m| am) a kid\b",
         r"\bage (?:[5-9]|1[0-5])\b", r"\bgrade [1-9]\b",
         # softer signs: school, parents, teen, "kid" content. When in doubt the channel is skipped.
         r"\b(?:middle|elementary|primary|junior high|high) ?school\b", r"\b(?:6th|7th|8th|9th|10th) grade\b",
         r"\b(?:homework|after school|school holidays?|summer break)\b", r"\bmy (?:mom|mum|dad|mother|father|parents?)\b",
         r"\b(?:1[0-6]|[6-9])\s?(?:yrs?|yr old|y\.?o\.?|years)\b", r"\bi(?:'?m| am) (?:a )?(?:young|teen(?:ager)?|minor|underage)\b",
         r"\b(?:kid|kids|child|children)[- ]friendly\b", r"\bfor (?:kids|children)\b", r"\bborn (?:in )?(?:200[9]|201\d)\b",
         r"\b(?:2009|201\d)\b.{0,12}\b(?:born|bday|birthday)\b", r"\b(?:he/him|she/her)?\s*\b1[0-5]\s?(?:y|yr|yrs)\b",
         # Spanish, Portuguese, French
         r"\b(?:[6-9]|1[0-5]) a[ñn]os\b", r"\bmi (?:mam[aá]|pap[aá]|madre|padre)\b", r"\b(?:escuela primaria|secundaria|colegio|primaria)\b",
         r"\bpara ni[ñn]os\b", r"\b(?:[6-9]|1[0-5]) anos\b", r"\b(?:minha m[aã]e|meu pai|meus pais)\b",
         r"\b(?:ensino fundamental|escola)\b", r"\bpara crian[cç]as\b", r"\bj'ai (?:[6-9]|1[0-5]) ans\b",
         r"\b(?:[6-9]|1[0-5]) ans\b", r"\b(?:ma (?:maman|m[eè]re)|mon (?:papa|p[eè]re))\b", r"\b(?:coll[eè]ge|[eé]cole primaire)\b",
         r"\bpour (?:les )?enfants\b"]
SUBS_RE = re.compile(r"([\d.,]+)\s*([KkMm])?\s+subscribers")


# Channels that SELL editing, thumbnails, GFX or animation are competitors, not buyers
SELLER_CHANNEL = [r"\bcommissions?\b", r"\bfor hire\b", r"\bhire me\b", r"\bportfolio\b", r"\bfiverr\b", r"\bupwork\b",
                  r"\b(thumbnail|gfx|graphic|logo|icon) (designer|artist|maker|design)\b", r"\bgfx\b",
                  r"\b(video )?editor for\b", r"\bediting services\b", r"\bmy services\b", r"\bprices?\b", r"\brates\b",
                  r"\border(s|ing)?\b", r"\bdm (me )?for\b", r"\bi (make|do|edit|design|create) (thumbnails|edits|videos|animations|intros|logos) for\b",
                  r"\bfreelanc", r"\bclients?\b", r"\bstudio services\b", r"\banimator for hire\b",
                  r"\b(?:encargos|comisiones|portafolio|miniaturas? por encargo|servicios de edici[oó]n)\b",
                  r"\b(?:portf[oó]lio|encomendas|or[cç]amento|servi[cç]os de edi[cç][aã]o)\b",
                  r"\b(?:sur commande|tarifs|prestations|services de montage|miniatures? sur)\b"]


def is_seller_channel(text):
    return _hits(SELLER_CHANNEL, text or "") > 0


def find_emails(text):
    out = []
    for raw in EMAIL_RE.findall(text or ""):
        e = re.sub(r"\s?[\[\(]at[\]\)]\s?", "@", raw).strip(".,;:()[]<>").lower()
        if "@" in e and not BAD_EMAIL.search(e) and e not in out:
            out.append(e)
    return out


def looks_like_child(text):
    return _hits(CHILD, text or "") > 0


def parse_subs(text):
    m = SUBS_RE.search(text or "")
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    mult = {"k": 1_000, "m": 1_000_000}.get((m.group(2) or "").lower(), 1)
    return int(n * mult)


def angle_for(text, niche="roblox"):
    t = (text or "").lower()
    if niche == "unreal":
        return "Indie game dev: offer Steam capsule and key art, a trailer, or 3D characters"
    if niche == "vtuber":
        return "VTuber or streamer: offer a 3D model, a model refresh, a mascot or emotes"
    if niche == "minecraft" and re.search(r"\bserver\b|\bnetwork\b|\bip:|join (us|our)|play\.\w+\.\w+", t):
        return "Server owner: offer a server trailer, banner or promo clips"
    if re.search(r"devlog|making a (roblox |minecraft )?(game|mod|server)|my game|studio|developer|\bdev\b|modpack|\bmod\b", t):
        return "Game or mod dev: offer a trailer, animations or a thumbnail"
    if re.search(r"animat|story|stories|cartoon|skit", t):
        return "Story/animation channel: offer animation help or faster turnaround"
    if re.search(r"shorts|tiktok", t):
        return "Shorts creator: offer short edits and thumbnails"
    return "Gameplay channel: offer editing, thumbnails or an animated intro"


def yt_get(path, params):
    params = dict(params, key=YOUTUBE_KEY)
    url = f"https://www.googleapis.com/youtube/v3/{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=40) as r:
        return json.load(r)


CONTACT_CUE = re.compile(r"business|contact|inquir|enquir|collab|sponsor|partnership|e-?mail|\bmail\b|📧|✉|reach (me|us)|"
                         r"correo|negocios|propuestas|colaboraci|patrocin|contato|neg[oó]cios|parcerias|publicidade|proposta|"
                         r"professionnel|partenariat|affaires|courriel|pour toute demande", re.I)


CHAT_FOUND = []          # leads with a Discord or WhatsApp but no email, collected during the run
CHAT_YT_MAX = int(os.getenv("CHAT_YT_MAX", "0"))   # Discord-only channels did not post a need, so they are not collected


# Markets: leave out the countries where your replies have not turned into paid work (SKIP_COUNTRIES, ISO codes,
# default India). Channels that do not set a country are judged by language, script and wording instead.
# Low-paying markets, always skipped (your rule, 16 Dec: "people with better currencies"). Add more in the dashboard.
LOW_PAY = {c.strip().upper() for c in os.getenv("LOW_PAY_COUNTRIES", "IN,PK,BD,NP,LK,PH,ID,EG,VN,MM,KH,AF,NG,GH,KE,ET,UG,TZ,DZ,MA,TN,ZA").split(",") if c.strip()}
def scout_settings():
    """Scouting settings saved in the dashboard (Controls, Scouting): HQ_STATE key "scout". Empty when not saved."""
    try:
        import hq_state
        return hq_state.load().get("scout") or {}
    except Exception:
        return {}


_SC = scout_settings()
if isinstance(_SC.get("low_pay"), list):
    LOW_PAY = {str(c).strip().upper() for c in _SC["low_pay"] if str(c).strip()}
SKIP_COUNTRIES = {c.strip().upper() for c in os.getenv("SKIP_COUNTRIES", "IN").split(",") if c.strip() and c.strip().upper() != "NONE"} | LOW_PAY
LOW_PAY_HINTS = re.compile(r"[\u0600-\u06FF\u0D80-\u0DFF]|\b(pakistan|pakistani|urdu|lahore|karachi|islamabad|bangladesh|bangla|dhaka|"
                           r"nepal|nepali|kathmandu|sri lanka|sinhala|pinoy|tagalog|filipino|philippines|manila|indonesia|bahasa|jakarta|"
                           r"egypt|egyptian|cairo|vietnam|tiếng việt|naija|lagos|nigeria|ghana|accra|kenya|nairobi)\b", re.I)
LOW_PAY_TLDS = (".pk", ".bd", ".np", ".lk", ".ph", ".id", ".eg", ".vn", ".ng", ".gh", ".ke")
INDIA_HINTS = re.compile(r"[\u0900-\u097F\u0980-\u09FF\u0A00-\u0A7F\u0A80-\u0AFF\u0B80-\u0BFF\u0C00-\u0C7F\u0C80-\u0CFF\u0D00-\u0D7F]|"
                         r"\b(hindi|india|indian|bharat|desi|tamil|telugu|bengali|marathi|kannada|malayalam|punjabi)\b", re.I)


KANA = re.compile(r"[\u3040-\u30ff]")
HANGUL = re.compile(r"[\uac00-\ud7af]")
DISTINCT = {
    "pt": r"\b(não|você|vídeos|inscreva|inscritos|meu canal|minha|também|então|obrigad[oa]|é|com|para)\b",
    "es": r"\b(el|los|las|que|para|con|suscríbete|suscriptores|mi canal|también|gracias|juegos|está)\b",
    "fr": r"\b(le|les|des|une|abonnez|abonnés|chaîne|vidéos|merci|avec|pour|je|mes|est)\b",
    "de": r"\b(der|die|das|und|ich|mit|für|auf|nicht|abonnieren|abonnenten|kanal)\b",
    "it": r"\b(il|gli|che|per|con|iscriviti|iscritti|canale|anche|grazie|sono)\b",
}
ENGLISH = r"\b(the|and|you|my|to|of|is|in|for|with|subscribe|videos|channel|this|on)\b"


def detect_lang(text):
    """The language a channel writes in, from its own name and description. 'en' when unsure."""
    t = text or ""
    if len(KANA.findall(t)) >= 5:
        return "ja"
    if len(HANGUL.findall(t)) >= 5:
        return "ko"
    low = t.lower()
    en = len(re.findall(ENGLISH, low))
    scores = {k: len(re.findall(v, low)) for k, v in DISTINCT.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 3 and scores[best] > en else "en"


def skip_market(country, text="", email=""):
    if (country or "").upper() in SKIP_COUNTRIES:
        return True
    if "IN" in SKIP_COUNTRIES and (INDIA_HINTS.search(text or "") or (email or "").lower().endswith((".in", ".co.in"))):
        return True
    if not country and (LOW_PAY_HINTS.search(text or "") or (email or "").lower().endswith(LOW_PAY_TLDS)):
        return True   # no country set: judged by script, place names and the email's country domain
    return False


def is_india(lead):
    """True for a lead from India: its country, an .in email address, or Indian names, scripts and words on its page."""
    text = " ".join(str(lead.get(k) or "") for k in ("channel", "name", "game", "latest_title", "angle", "post_title", "snippet", "url"))
    return skip_market("IN" if (lead.get("country") or "").upper() == "IN" else "", text, lead.get("email", "")) and (
        (lead.get("country") or "").upper() == "IN" or bool(INDIA_HINTS.search(text)) or (lead.get("email") or "").lower().endswith((".in", ".co.in")))


def check_channels(cids, last_upload, niche, source, seen, need_word=False, lang="en"):
    """Fetches channel details 50 at a time and keeps small creators with a business email."""
    leads, checked = [], []
    cids = [c for c in dict.fromkeys(cids) if f"yt:{c}" not in seen]
    for i in range(0, len(cids), 50):
        batch = cids[i:i + 50]
        try:
            data = yt_get("channels", {"part": "snippet,statistics,contentDetails", "id": ",".join(batch), "maxResults": 50})
        except urllib.error.HTTPError as e:
            print(f"YouTube channels failed (HTTP {e.code})")
            break
        for ch in data.get("items", []):
            cid, sn, st = ch["id"], ch["snippet"], ch.get("statistics", {})
            uploads = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads", "")
            checked.append(f"yt:{cid}")
            subs = int(st.get("subscriberCount", 0) or 0)
            desc = sn.get("description", "")
            words = (sn.get("title", "") + " " + desc).lower()
            if not (YT_MIN_SUBS <= subs <= YT_MAX_SUBS) or int(st.get("videoCount", 0) or 0) < MIN_VIDEOS:
                continue
            if need_word and niche not in words:
                continue  # commenters must actually make content about this game
            if skip_market(sn.get("country", ""), sn.get("title", "") + " " + desc):
                continue  # a market where replies have not turned into paid work
            if looks_like_child(sn.get("title", "") + " " + desc) or sn.get("madeForKids") or is_seller_channel(sn.get("title", "") + " " + desc):
                continue
            emails = [e for e in find_emails(desc) if usable_email(e)]
            if not emails or not CONTACT_CUE.search(desc):
                disc = chat_leads.discord_in(desc)
                wa = signals.extract_contacts(desc).get("whatsapp", "")
                if (disc or wa) and lang == "en" and niche in ("unreal", "vtuber") and sum(1 for c in CHAT_FOUND if c["source"] == "youtube_chat") < CHAT_YT_MAX:
                    CHAT_FOUND.append({"source": "youtube_chat", "niche": niche, "channel": sn.get("title", ""), "url": f"https://www.youtube.com/channel/{cid}",
                                       "subscribers": subs, "discord": disc, "whatsapp": wa, "uploads": uploads, "snippet": desc[:200],
                                       "key": f"yt:{cid}"})
                continue  # only addresses the creator presents as a contact; random ones in descriptions bounce
            if lang == "en":
                lang_found = detect_lang(sn.get("title", "") + " " + desc)
            else:
                lang_found = lang
            leads.append({
                "source": source, "niche": niche, "lang": lang_found, "channel": sn.get("title", ""), "channel_id": cid,
                "url": f"https://www.youtube.com/channel/{cid}", "email": emails[0], "other_emails": emails[1:],
                "subscribers": subs, "videos": int(st.get("videoCount", 0) or 0),
                "country": sn.get("country", ""), "last_upload": (last_upload.get(cid, "") or "")[:10],
                "angle": angle_for(sn.get("title", "") + " " + desc, niche), "key": f"yt:{cid}",
                "uploads": uploads,
            })
    for l in leads:
        add_latest_video(l)
    return leads, checked


def add_latest_video(lead):
    """Latest upload title and views, so the email can mention a real video. About 2 units per lead."""
    pl = lead.pop("uploads", "")
    if not pl:
        return
    try:
        items = yt_get("playlistItems", {"part": "contentDetails,snippet", "playlistId": pl, "maxResults": 10}).get("items", [])
        ids = [i["contentDetails"]["videoId"] for i in items[:3]]
        if not ids:
            return
        stats = {v["id"]: int(v.get("statistics", {}).get("viewCount", 0) or 0)
                 for v in yt_get("videos", {"part": "statistics", "id": ",".join(ids)}).get("items", [])}
    except Exception as e:
        print(f"latest video lookup failed: {type(e).__name__}")
        return
    first = items[0]["snippet"]
    lead["latest_title"] = first.get("title", "")
    lead["latest_video_id"] = ids[0]
    lead["latest_views"] = stats.get(ids[0], 0)
    lead["avg_views"] = sum(stats.values()) // max(1, len(stats))
    lead["last_upload"] = lead.get("last_upload") or (items[0]["contentDetails"].get("videoPublishedAt") or "")[:10]
    now_ = datetime.now(timezone.utc)
    dates = []
    for it in items:
        try:
            dates.append(datetime.fromisoformat((it["contentDetails"].get("videoPublishedAt") or "").replace("Z", "+00:00")))
        except Exception:
            pass
    lead["uploads_7d"] = sum(1 for d in dates if now_ - d <= timedelta(days=7))
    lead["uploads_30d"] = sum(1 for d in dates if now_ - d <= timedelta(days=30))   # of the last 10 uploads
    try:
        signals.add_signals(lead, items)
    except Exception as e:
        print(f"signals failed: {type(e).__name__}")


def _slot(n_items, per_run):
    now_ = datetime.now(timezone.utc)
    return ((now_.timetuple().tm_yday * 6 + now_.hour // 4) * per_run) % max(1, n_items)


def youtube_api_leads(seen, niche="roblox", lang="en"):
    after = (datetime.now(timezone.utc) - timedelta(days=YT_RECENT_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    channels, last_upload = [], {}
    topics = list(LANG_TOPICS[lang][niche] if lang != "en" else YT_TOPICS_BY[niche])
    per = 1 if lang != "en" else (YT_MAX_QUERIES if os.getenv("YT_MAX_QUERIES") else {"unreal": 3, "minecraft": 2}.get(niche, 1))
    k = _slot(len(topics), per)
    topics = topics[k:] + topics[:k]  # each 4 hour run starts where the last one stopped
    for q in topics[:per]:
        params = {"part": "snippet", "q": q, "type": "video", "order": "date",
                  "publishedAfter": after, "maxResults": 50, "relevanceLanguage": lang}
        regions = LANG_REGIONS[lang] if lang != "en" else PAY_REGIONS
        params["regionCode"] = regions[_slot(len(regions), 1) % len(regions)]
        try:
            data = yt_get("search", params)
        except urllib.error.HTTPError as e:
            print(f"YouTube search failed (HTTP {e.code}) for {q}: {e.read()[:200]!r}")
            if e.code in (400, 403):
                break
            continue
        for it in data.get("items", []):
            cid = it["snippet"]["channelId"]
            if f"yt:{cid}" in seen or cid in channels:
                continue
            channels.append(cid)
            last_upload.setdefault(cid, it["snippet"].get("publishedAt", ""))
    print(f"YouTube {niche} ({lang}): {len(channels)} new channels to check")
    return check_channels(channels, last_upload, niche, "youtube_api", seen, lang=lang)


# Small creators who post very regularly (your ask, 16 Dec): any niche, matched to what you sell them.
#   (search, niche used for the email and portfolio page, category)
DAILY_TOPICS = [
    ("roblox", "roblox", "gaming"), ("minecraft", "minecraft", "gaming"), ("fortnite", "fortnite", "gaming"),
    ("gta 5 roleplay", "gaming", "gaming"), ("gaming shorts", "gaming", "gaming"), ("let's play", "gaming", "gaming"),
    ("horror game", "gaming", "gaming"), ("indie game devlog", "unreal", "gaming"),
    ("vtuber stream", "vtuber", "vtuber"), ("vtuber shorts", "vtuber", "vtuber"), ("pngtuber", "vtuber", "vtuber"), ("small streamer highlights", "vtuber", "vtuber"),
    ("reddit stories", "aivideo", "channel"), ("true crime", "aivideo", "channel"), ("history explained", "aivideo", "channel"),
    ("personal finance tips", "aivideo", "channel"), ("motivation", "aivideo", "channel"), ("ai news", "aivideo", "channel"),
    ("tech review", "aivideo", "channel"), ("did you know facts", "aivideo", "channel"), ("scary stories", "aivideo", "channel"),
    ("daily vlog", "creator", "creator"), ("fitness tips", "creator", "creator"), ("cooking recipe", "creator", "creator"),
]
DAILY_PER_RUN = int(os.getenv("DAILY_QUERIES_PER_RUN", "6") or 6)   # 100 YouTube units each, 6 runs a day: about 3,600 of the 10,000 daily
_D = _SC.get("daily") or {}   # the dashboard's settings win over the defaults
DAILY_ON = _D.get("on", True) is not False
DAILY_MIN_SUBS = int(_D.get("min_subs") or os.getenv("DAILY_MIN_SUBS", "300") or 300)
DAILY_MAX_SUBS = int(_D.get("max_subs") or os.getenv("DAILY_MAX_SUBS", "50000") or 50000)
DAILY_MIN_30D = int(_D.get("min_30d") or os.getenv("DAILY_MIN_UPLOADS_30D", "8") or 8)   # of their last 10 uploads, this many in 30 days (about 2 a week or more)


def daily_creator_leads(seen):
    """Small channels (300 to 50,000 subscribers) that upload very regularly, in strong-paying markets, with a business
    email. Searches the newest uploads (last 2 days) so only active channels come up, then checks how often they post."""
    global YT_MIN_SUBS, YT_MAX_SUBS
    after = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    k = _slot(len(DAILY_TOPICS), DAILY_PER_RUN)
    picks = (DAILY_TOPICS[k:] + DAILY_TOPICS[:k])[:DAILY_PER_RUN]
    leads, checked = [], []
    saved = (YT_MIN_SUBS, YT_MAX_SUBS)
    YT_MIN_SUBS, YT_MAX_SUBS = DAILY_MIN_SUBS, DAILY_MAX_SUBS
    try:
        for q, niche, cat in picks:
            params = {"part": "snippet", "q": q, "type": "video", "order": "date", "publishedAfter": after,
                      "maxResults": 50, "relevanceLanguage": "en", "regionCode": PAY_REGIONS[_slot(len(PAY_REGIONS), 1) % len(PAY_REGIONS)]}
            try:
                data = yt_get("search", params)
            except urllib.error.HTTPError as e:
                print(f"YouTube daily-creator search failed (HTTP {e.code}) for {q}")
                if e.code in (400, 403):
                    break
                continue
            cids, last = [], {}
            for it in data.get("items", []):
                cid = it["snippet"]["channelId"]
                if f"yt:{cid}" not in seen and cid not in cids:
                    cids.append(cid)
                    last[cid] = it["snippet"].get("publishedAt", "")
            got, chk = check_channels(cids, last, niche if niche != "creator" else "gaming", "youtube_daily", seen)
            checked += chk
            kept = 0
            for l in got:
                if (l.get("uploads_30d") or 0) < DAILY_MIN_30D:
                    continue   # posts now and then: not the regular poster you want
                if l.get("lang", "en") != "en":
                    continue
                l["niche"], l["category"] = niche if niche != "creator" else "gaming", cat
                l["angle"] = f"Small {cat} channel posting {l.get('uploads_7d', 0)} times this week"
                leads.append(l)
                kept += 1
            print(f"daily creators ({q}): {len(cids)} channels, {len(got)} small with an email, {kept} post very regularly")
    finally:
        YT_MIN_SUBS, YT_MAX_SUBS = saved
    return leads, checked


def youtube_comment_leads(seen, niche="roblox"):
    """Reads the comment sections of popular recent videos and checks the commenters' own channels."""
    queries = BIG_VIDEO_QUERIES[niche]
    q = queries[_slot(len(queries), 1)]
    after = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        data = yt_get("search", {"part": "snippet", "q": q, "type": "video", "order": "viewCount",
                                 "publishedAfter": after, "maxResults": YT_COMMENT_VIDEOS, "relevanceLanguage": "en"})
    except urllib.error.HTTPError as e:
        print(f"YouTube comment search failed (HTTP {e.code})")
        return [], []
    authors = []
    for it in data.get("items", []):
        vid, owner = it["id"].get("videoId"), it["snippet"]["channelId"]
        if not vid:
            continue
        try:
            th = yt_get("commentThreads", {"part": "snippet", "videoId": vid, "maxResults": 100,
                                           "order": "relevance", "textFormat": "plainText"})
        except urllib.error.HTTPError:
            continue  # comments turned off
        for t in th.get("items", []):
            a = t["snippet"]["topLevelComment"]["snippet"].get("authorChannelId", {}).get("value")
            if a and a != owner and f"yt:{a}" not in seen:
                authors.append(a)
    authors = list(dict.fromkeys(authors))
    print(f"YouTube {niche} comments ({q}): {len(authors)} commenters to check")
    return check_channels(authors, {}, niche, "youtube_comments", seen, need_word=True)


def youtube_serper_leads(seen, niche="roblox"):
    leads, checked = [], []
    day = datetime.now(timezone.utc).timetuple().tm_yday
    base = [q.replace("roblox", niche) for q in YT_SERPER]
    queries = base[day % len(base):] + base[:day % len(base)]
    for q in queries[:YT_SERPER_QUERIES]:
        try:
            results = serper(q, window="m")
        except Exception as e:
            print(f"search failed ({e}): {q}")
            if isinstance(e, urllib.error.HTTPError):
                break
            continue
        for item in results:
            link = item.get("link", "")
            m = re.search(r"youtube\.com/(@[\w.\-]+|channel/[\w\-]+|c/[\w.\-]+|user/[\w.\-]+)", link)
            if not m:
                continue
            handle = m.group(1)
            key = f"yt:{handle.lower()}"
            text = f"{item.get('title', '')} {item.get('snippet', '')}"
            checked.append(key)
            if key in seen or niche not in text.lower() or looks_like_child(text) or is_seller_channel(text):
                continue
            emails = [e for e in find_emails(text) if usable_email(e)]
            subs = parse_subs(text)
            if not emails or (subs is not None and not (YT_MIN_SUBS <= subs <= YT_MAX_SUBS)):
                continue
            leads.append({
                "source": "youtube_search", "niche": niche, "channel": re.sub(r"\s*-\s*YouTube\s*$", "", item.get("title", "")),
                "channel_id": handle, "url": f"https://www.youtube.com/{handle}", "email": emails[0],
                "other_emails": emails[1:], "subscribers": subs if subs is not None else "",
                "videos": "", "country": "", "last_upload": "", "angle": angle_for(text, niche), "key": key,
            })
    return leads, checked



# =========================================================================== source 3: web email leads
# Businesses and adult creators who publish a contact email on their own site or link-in-bio page, and who buy
# animation, trailers, thumbnails, UGC items or video. (search, kind). Rotated so each run covers a different part.
WEB_QUERIES = [
    ('"roblox" "game studio" "contact us" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox" studio "we make roblox games" OR "we build roblox experiences" contact', "STUDIO"),
    ('"roblox development studio" OR "roblox game studio" "work with us" OR "get in touch"', "STUDIO"),
    ('"roblox" "press kit" OR "presskit" game contact email', "STUDIO"),
    ('"roblox experience" agency OR studio brands "contact" -site:roblox.com', "AGENCY"),
    ('"roblox marketing agency" OR "roblox agency" contact', "AGENCY"),
    ('"roblox" "brand experiences" OR "branded experiences" agency OR studio "contact"', "AGENCY"),
    ('"metaverse" agency roblox OR fortnite OR uefn brands "contact us"', "AGENCY"),
    ('"UEFN" studio OR agency "fortnite creative" brands "contact"', "AGENCY"),
    ('"roblox" "ugc" shop OR brand OR group "business inquiries" OR "contact us" -commissions', "UGC"),
    ('"roblox ugc" "limited" brand OR store "contact"', "UGC"),
    ('"roblox coding" class OR camp OR academy OR course "contact us"', "EDU"),
    ('"roblox game design" camp OR class OR academy "contact"', "EDU"),
    ('site:linktr.ee roblox "@gmail.com"', "CREATOR"),
    ('site:linktr.ee roblox youtuber OR streamer OR developer business', "CREATOR"),
    ('site:beacons.ai roblox', "CREATOR"),
    ('site:carrd.co roblox studio OR developer OR youtuber', "CREATOR"),
    ('"roblox" youtuber OR streamer "business inquiries" "@gmail.com" -editor -gfx -commissions', "CREATOR"),
    ('"roblox" tiktok creator "business" "@gmail.com" -editor -gfx -commissions', "CREATOR"),
    ('"roblox simulator game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox tycoon game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox horror game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox obby game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox anime game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox fighting game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox roleplay game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox tower defense game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox racing game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox survival game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox battlegrounds game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox fashion game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox pet game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox shooter game" studio OR team OR developers "contact" -site:roblox.com -site:youtube.com', "STUDIO"),
    ('"roblox" game studio UK "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp UK "contact us"', "EDU"),
    ('"roblox" game studio Canada "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Canada "contact us"', "EDU"),
    ('"roblox" game studio Australia "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Australia "contact us"', "EDU"),
    ('"roblox" game studio Germany "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Germany "contact us"', "EDU"),
    ('"roblox" game studio Netherlands "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Netherlands "contact us"', "EDU"),
    ('"roblox" game studio Sweden "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Sweden "contact us"', "EDU"),
    ('"roblox" game studio Brazil "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Brazil "contact us"', "EDU"),
    ('"roblox" game studio Philippines "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Philippines "contact us"', "EDU"),
    ('"roblox" game studio Indonesia "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Indonesia "contact us"', "EDU"),
    ('"roblox" game studio Poland "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Poland "contact us"', "EDU"),
    ('"roblox" game studio Spain "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Spain "contact us"', "EDU"),
    ('"roblox" game studio France "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp France "contact us"', "EDU"),
    ('"roblox" game studio Singapore "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Singapore "contact us"', "EDU"),
    ('"roblox" game studio Los Angeles "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Los Angeles "contact us"', "EDU"),
    ('"roblox" game studio New York "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp New York "contact us"', "EDU"),
    ('"roblox" game studio Texas "contact" -site:roblox.com', "STUDIO"),
    ('"roblox" coding OR "game design" class OR camp Texas "contact us"', "EDU"),
    ('site:linktr.ee roblox developer', "CREATOR"),
    ('site:linktr.ee roblox studio', "CREATOR"),
    ('site:linktr.ee "roblox" creator business', "CREATOR"),
    ('site:beacons.ai roblox youtuber', "CREATOR"),
    ('site:carrd.co "roblox developer"', "CREATOR"),
    ('site:bio.link roblox', "CREATOR"),
    ('site:about.me roblox developer', "CREATOR"),
    ('site:solo.to roblox', "CREATOR"),
    ('site:lnk.bio roblox', "CREATOR"),
    ('"roblox" brand partnerships agency "contact"', "AGENCY"),
    ('"roblox" "metaverse agency" contact', "AGENCY"),
    ('"roblox" esports team "business inquiries"', "AGENCY"),
    ('"roblox" group owner "business" "@gmail.com"', "AGENCY"),
    ('"roblox" studio "hiring" "contact" -site:roblox.com -site:devforum.roblox.com', "AGENCY"),
]
WEB_QUERIES_MC = [
    ('"minecraft server" "contact us" store -site:minecraft.net -site:planetminecraft.com', "SERVER"),
    ('"join our minecraft server" "contact"', "SERVER"),
    ('"minecraft network" "contact us" -site:minecraft.net -site:minecraft.wiki', "SERVER"),
    ('"minecraft smp" server website "contact" -site:reddit.com', "SERVER"),
    ('"minecraft server" "business inquiries" OR "partnerships" email', "SERVER"),
    ('"minecraft marketplace partner" studio contact', "STUDIO"),
    ('"minecraft marketplace" creator studio "contact us" -site:minecraft.net', "STUDIO"),
    ('"bedrock" marketplace studio maps skins "contact us"', "STUDIO"),
    ('"minecraft" map OR adventure studio "contact us" -site:minecraft.net -site:planetminecraft.com', "STUDIO"),
    ('"minecraft modpack" OR "minecraft mod" team "contact us" -site:curseforge.com -site:modrinth.com', "STUDIO"),
    ('"minecraft coding" class OR camp OR academy "contact us"', "EDU"),
    ('"minecraft education" camp OR club OR course "contact us"', "EDU"),
    ('site:linktr.ee minecraft youtuber OR streamer business', "CREATOR"),
    ('site:linktr.ee minecraft "@gmail.com"', "CREATOR"),
    ('site:beacons.ai minecraft', "CREATOR"),
    ('site:carrd.co minecraft server OR youtuber OR developer', "CREATOR"),
    ('"minecraft" youtuber OR streamer "business inquiries" "@gmail.com" -editor -commissions', "CREATOR"),
] + [(f'"minecraft server" {place} "contact" -site:minecraft.net', "SERVER")
     for place in ["UK", "Canada", "Australia", "Germany", "Netherlands", "Poland", "Brazil", "Philippines",
                   "Sweden", "Spain", "France", "USA"]]
WEB_MAX_QUERIES = int(os.getenv("WEB_MAX_QUERIES", "4"))
WEB_MAX_SITES = int(os.getenv("WEB_MAX_SITES", "40"))
WEB_SKIP = ("roblox.com", "rbxcdn.com", "youtube.com", "youtu.be", "reddit.com", "fandom.com", "wikipedia.org",
            "x.com", "twitter.com", "facebook.com", "instagram.com", "tiktok.com", "linkedin.com", "medium.com",
            "fiverr.com", "upwork.com", "freelancer.com", "amazon.", "apple.com", "google.", "microsoft.com",
            "ign.com", "polygon.com", "theverge.com", "forbes.com", "techcrunch.com", "businessinsider.com",
            "gamerant.com", "pcgamer.com", "dexerto.com", "sportskeeda.com", "screenrant.com", "kotaku.com",
            "rolimons.com", "rbxrocks", "bloxfruits", "minecraft.net", "mojang.com", "minecraft.wiki",
            "minecraft-server-list.com", "minecraftservers.org", "topg.org", "minecraft-mp.com", "servers-minecraft.net",
            "planetminecraft.com", "namemc.com", "curseforge.com", "modrinth.com", "spigotmc.org", "builtbybit.com",
            "minecraftforum.net", "tebex.io", "aternos", "apexminecrafthosting", "shockbyte", "bisecthosting",
            "hypixel.net", "minehut", "pebblehost", "sparkedhost", "discord.com", "discord.gg", "github.com", "pinterest.",
            "quora.com", "steamcommunity.com", "twitch.tv", "playstation.com", "xbox.com", "nintendo.com",
            "glassdoor.", "indeed.", "crunchbase.com", "zoominfo.com", "trustpilot.com", "itch.io", "gamejolt")
LINK_IN_BIO = ("linktr.ee", "beacons.ai", "carrd.co", "bio.link", "about.me", "lnk.bio", "solo.to")
CONTACT_PATHS = ("/contact", "/contact-us", "/about", "/press", "/work-with-us")
WEB_ANGLE = {
    "STUDIO": "Studio: offer development help (scripting, systems, builds, UI) for their current or next game",
    "AGENCY": "Agency: offer to be their outside development team (scripting, systems, builds) for client games",
    "UGC": "UGC brand: offer item thumbnails, promo videos or accessory showcase clips",
    "EDU": "Coding class or camp: offer promo videos or animated explainer clips",
    "CREATOR": "Creator: offer editing, thumbnails or an animated intro",
    "SERVER": "Server owner: offer a server trailer, banner or promo clips for the listing and TikTok",
}
TAG_RE = re.compile(r"<script.*?</script>|<style.*?</style>|<[^>]+>", re.S | re.I)
MAILTO_RE = re.compile(r'mailto:([^"\'?>\s]+)', re.I)


def fetch(url, limit=400_000):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=12) as r:
        if "html" not in (r.headers.get("Content-Type") or "html"):
            return ""
        return r.read(limit).decode("utf-8", "ignore")


def page_emails(html):
    emails = [urllib.parse.unquote(m).lower() for m in MAILTO_RE.findall(html)]
    text = TAG_RE.sub(" ", html)
    for e in find_emails(text) + emails:
        e = e.strip(".,;:()[]<>")
        if e not in emails and "@" in e and not BAD_EMAIL.search(e):
            emails.append(e)
    return [e for e in dict.fromkeys(emails) if not BAD_EMAIL.search(e)], text


def best_email(emails, host):
    """Prefer an address on the site's own domain, then a personal mailbox; skip legal and support addresses."""
    root = ".".join(host.split(".")[-2:])
    useful = [e for e in emails if not re.match(r"(legal|dmca|privacy|abuse|security|billing|careers|jobs|hr|"
                                               r"support|help|noreply|webmaster)@", e)]
    useful = useful or emails
    for pref in (r"^(business|partner|hello|contact|info|team|studio|press|hi)@", ""):
        for e in useful:
            if e.endswith("@" + root) and re.search(pref, e):
                return e
    return useful[0] if useful else ""


STRICT_EMAIL = re.compile(r"^[a-z0-9][a-z0-9._%+\-]*@[a-z0-9\-]+(\.[a-z0-9\-]+)*\.[a-z]{2,}$")
FREE_MAIL = ("gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "proton.me", "protonmail.com",
             "aol.com", "live.com", "msn.com", "gmx.com", "zoho.com", "yandex.com", "mail.com", "fixated.com")
ROLE_SKIP = re.compile(r"^(ads?|advertis\w*|press|media|pr|news|newsroom|editor\w*|journalist|subscriptions?|"
                       r"group-[a-z]+|investors?|ir|legal|privacy|careers|jobs|hr|recruit\w*|webmaster|admin)@")
ARTICLE = re.compile(r"/(news|blog|blogs|article|articles|insights|stories|press|press-releases?|release|magazine|"
                     r"resources|guides?|wiki|learn|faq)(/|$)|\d{4}/\d{2}/", re.I)
ARTICLE_TITLE = re.compile(r"^(how|why|what|when|where|who|is|are|can|top \d+|\d+ (ways|tips|best))\b|\?|"
                           r"\b(guide|explained|what parents should know|everything you need|tips|news|report|"
                           r"session|webinar|interview|case study)\b", re.I)
BIG_COMPANY = ("dentsu", "accessintel", "chiefmarketer", "invenglobal", "wpp", "publicis", "omnicom", "ogilvy",
               "havas", "adweek", "marketingdive", "variety", "reuters", "bloomberg", "cnbc", "nytimes", "bbc",
               "trustmrr", "producthunt", "g2.com", "clutch.co", "sortlist", "designrush", "goodfirms")


def usable_email(email, site_host=""):
    """A real address that belongs to the business we found (or a creator's personal mailbox)."""
    e = (email or "").strip().lower()
    if not STRICT_EMAIL.match(e) or ROLE_SKIP.match(e) or BAD_EMAIL.search(e):
        return False
    try:   # the same free checks the sending run makes: scraped junk, placeholders, addresses that reach no person
        from roblox_outreach import address_problem
        if address_problem(e):
            return False
    except Exception:
        pass
    domain = e.split("@", 1)[1]
    if domain in FREE_MAIL:
        return True
    if not site_host:
        return True
    root = ".".join(site_host.lower().replace("www.", "").split(".")[-2:])
    return domain == root or domain.endswith("." + root) or root.split(".")[0] in domain


def web_leads(seen):
    leads, checked, sites = [], [], []
    per = max(1, WEB_MAX_QUERIES // max(1, len(NICHES))) if WEB_MAX_QUERIES else 0
    queries = []
    skip = {k.strip().upper() for k in os.getenv("WEB_SKIP_KINDS", "UGC,AGENCY").split(",") if k.strip()}   # 0 replies so far
    for niche, pool in (("roblox", WEB_QUERIES), ("minecraft", WEB_QUERIES_MC)):
        if niche not in NICHES:
            continue
        pool = [(q, kind) for q, kind in pool if kind not in skip]
        k = _slot(len(pool), per)
        queries += [(q, kind, niche) for q, kind in (pool[k:] + pool[:k])[:per]]
    for q, kind, niche in queries:
        try:
            results = serper(q, window="y")
        except Exception as e:
            print(f"web search failed ({e}): {q}")
            if isinstance(e, urllib.error.HTTPError):
                break
            continue
        for item in results:
            link = item.get("link", "")
            host = host_of(link)
            bio = any(b in host for b in LINK_IN_BIO)
            key = "web:" + (norm_url(link) if bio else host)
            if not host or key in seen or any(k == key for k, _, _, _ in sites) or any(sk in host for sk in WEB_SKIP):
                continue
            if any(b in host for b in BIG_COMPANY) or (not bio and (ARTICLE.search(urllib.parse.urlsplit(link).path)
                                                                     or ARTICLE_TITLE.search(item.get("title", "")))):
                continue
            sites.append((key, item, kind, niche))
    print(f"web: {len(sites)} new sites to open")
    for key, item, kind, niche in sites[:WEB_MAX_SITES]:
        checked.append(key)
        link, host = item["link"], host_of(item["link"])
        bio = any(b in host for b in LINK_IN_BIO)
        pages = [link] if bio else [link] + [f"{urllib.parse.urlsplit(link).scheme}://{urllib.parse.urlsplit(link).netloc}{p}"
                                            for p in CONTACT_PATHS]
        emails, text = find_emails(f"{item.get('title', '')} {item.get('snippet', '')}"), ""
        for url in pages[:4]:
            try:
                found, page_text = page_emails(fetch(url))
            except Exception:
                continue
            text += " " + page_text[:6000]
            emails += [e for e in found if e not in emails]
            if emails and not bio and url != link:
                break
        whole = f"{item.get('title', '')} {item.get('snippet', '')} {text}"
        if not emails or niche not in whole.lower():
            continue
        if looks_like_child(whole) or is_seller_channel(f"{item.get('title', '')} {item.get('snippet', '')}"):
            continue
        site = "" if bio else host
        emails = [e for e in emails if usable_email(e, site)]
        email = best_email(emails, host) if emails else ""
        if not email:
            continue
        name = re.split(r"\s+[|\-–—]\s+", item.get("title", ""))[0][:80] or host
        leads.append({"source": f"web_{kind.lower()}", "niche": niche, "channel": name, "channel_id": host, "url": link,
                      "email": email, "other_emails": [e for e in emails if e != email][:3], "subscribers": "",
                      "videos": "", "country": "", "last_upload": "", "angle": WEB_ANGLE[kind], "key": key})
    return leads, checked

# =========================================================================== source 4: DM leads (Threads, Instagram, TikTok)
# Small creators who show a growth goal in their bio. Found through Google, sent to the digest with a DM opener in
# their language. Nothing is sent to them automatically.
DM_QUERIES = [
    'site:threads.net minecraft "road to 1k"', 'site:threads.net roblox "road to 1k"',
    'site:instagram.com minecraft "road to 1k"', 'site:instagram.com roblox "road to 1k"',
    'site:tiktok.com/@ minecraft "road to 1k"', 'site:tiktok.com/@ roblox "road to 1k"',
    'site:threads.net minecraft youtuber OR streamer "small creator"', 'site:threads.net roblox youtuber OR streamer',
    'site:threads.net minecraft "objectif 1k" OR "vers les 1k"', 'site:instagram.com minecraft "objectif 1k" OR "abonnés"',
    'site:threads.net roblox OR minecraft "rumbo a los 1k" OR "rumbo a los 1000"', 'site:instagram.com roblox OR minecraft "rumo aos 1k" OR "rumo aos mil"',
    'site:instagram.com minecraft "content creator" "road to"', 'site:tiktok.com/@ minecraft "small creator" youtube',
    'site:threads.net minecraft "twitch" "road to"', 'site:instagram.com roblox "youtuber" "road to"',
]
DM_PER_RUN = int(os.getenv("DM_QUERIES_PER_RUN", "4"))
LANG_WORDS = {
    "fr": r"\b(le|la|les|des|une|qui|sur|ce|pour|avec|je|abonnés|vidéos|monde|aux|du|mes|chaîne)\b",
    "es": r"\b(el|los|las|una|que|por|para|con|del|mis|videos|rumbo|suscriptores|hacia|mi|canal|juegos)\b",
    "pt": r"\b(o|os|as|uma|que|por|para|com|do|da|meus|vídeos|rumo|inscritos|aos|sem|meu|minha|não|canal)\b",
    "de": r"\b(der|die|das|und|ich|mit|für|auf|ein|eine|videos)\b",
}


LANG_STRONG = {"fr": r"objectif|abonnés|chaîne|vers les", "es": r"rumbo a|suscriptores|seguidores de|mi canal",
               "pt": r"rumo a|inscritos|meu canal|sem intimidade|seguidores no", "de": r"abonnenten|mein kanal"}


def guess_lang(text):
    t = (text or "").lower()
    scores = {k: len(re.findall(v, t)) + 2 * len(re.findall(LANG_STRONG[k], t)) for k, v in LANG_WORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 2 else "en"


def dm_opener(lang, niche, kind):
    game = niche.title()
    what = {"stream": {"en": "Do you stream mostly, or post videos too?", "fr": "Tu streames surtout, ou tu postes aussi des vidéos ?",
                       "es": "¿Haces más streams o también subes videos?", "pt": "Você faz mais live ou também posta vídeos?",
                       "de": "Streamst du hauptsächlich oder machst du auch Videos?"},
            "video": {"en": "What kind of videos are you working on right now?", "fr": "Tu bosses sur quel genre de vidéos en ce moment ?",
                      "es": "¿Qué tipo de videos estás haciendo ahora?", "pt": "Que tipo de vídeo você está fazendo agora?",
                      "de": "An was für Videos arbeitest du gerade?"}}[kind]
    hi = {"en": f"Hey! Saw your {game} stuff and the road to 1K, love it 🙌", "fr": f"Salut ! J'ai vu ton contenu {game} et ton objectif 1K, trop bien 🙌",
          "es": f"¡Hola! Vi tu contenido de {game} y tu meta de 1K, me encanta 🙌", "pt": f"Oi! Vi seu conteúdo de {game} e a meta de 1K, curti muito 🙌",
          "de": f"Hey! Hab deinen {game} Content und dein 1K Ziel gesehen, richtig cool 🙌"}
    return f"{hi.get(lang, hi['en'])} {what.get(lang, what['en'])}"


def dm_leads(seen):
    out, checked = [], []
    k = _slot(len(DM_QUERIES), DM_PER_RUN)
    for q in (DM_QUERIES[k:] + DM_QUERIES[:k])[:DM_PER_RUN]:
        try:
            results = serper(q, window="m")
        except Exception as e:
            print(f"dm search failed ({e}): {q}")
            if isinstance(e, urllib.error.HTTPError):
                break
            continue
        for item in results:
            link = item.get("link", "")
            m = re.search(r"(threads\.(?:net|com)|instagram\.com|tiktok\.com)/@?([A-Za-z0-9._]{2,30})", link)
            if not m or m.group(2).lower() in ("p", "reel", "reels", "explore", "stories", "tag", "search", "discover", "music"):
                continue
            platform = {"threads.net": "Threads", "threads.com": "Threads", "instagram.com": "Instagram", "tiktok.com": "TikTok"}[m.group(1)]
            handle = m.group(2).rstrip(".")
            key = f"dm:{platform.lower()}:{handle.lower()}"
            text = f"{item.get('title', '')} {item.get('snippet', '')}"
            checked.append(key)
            if key in seen or any(o["key"] == key for o in out):
                continue
            niche = "minecraft" if "minecraft" in text.lower() else ("roblox" if "roblox" in text.lower() else "")
            if not niche or looks_like_child(text) or is_seller_channel(text):
                continue
            fm = re.search(r"([\d.,]+)\s*([KkMm])?\s*(followers|abonnés|seguidores|follower)", text, re.I)
            followers = None
            if fm:
                followers = int(float(fm.group(1).replace(",", "")) * {"k": 1000, "m": 1000000}.get((fm.group(2) or "").lower(), 1))
                if followers > 10000:
                    continue
            kind = "stream" if re.search(r"twitch|stream|live", text, re.I) else "video"
            lang = guess_lang(text)
            url = f"https://www.threads.net/@{handle}" if platform == "Threads" else (f"https://www.instagram.com/{handle}" if platform == "Instagram" else f"https://www.tiktok.com/@{handle}")
            out.append({"key": key, "platform": platform, "handle": handle, "url": url, "niche": niche, "lang": lang,
                        "followers": followers, "bio": re.sub(r"\s+", " ", item.get("snippet", ""))[:200], "opener": dm_opener(lang, niche, kind)})
    return out, checked


def format_dm(leads):
    lines = [f"{len(leads)} small creators to DM (Threads, Instagram, TikTok). Follow them first, then send the opener."]
    for i, l in enumerate(leads, 1):
        f = f"{l['followers']:,} followers" if l["followers"] else "followers not shown"
        lines.append(f"\n{i}. [{l['niche'].title()}] @{l['handle']} on {l['platform']} ({f}, {l['lang'].upper()})\n{l['url']}\n"
                     f"Bio: {l['bio']}\nOpener: {l['opener']}")
    return "\n".join(lines)


# =========================================================================== shared plumbing
def serper_balance():
    """Credits left on the Serper account, or None when it cannot be read."""
    if not SERPER_KEY:
        return None
    req = urllib.request.Request("https://google.serper.dev/account", headers={"X-API-KEY": SERPER_KEY})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
        for k in ("balance", "credits", "creditsLeft", "remaining"):
            if k in data:
                return int(float(data[k]))
        print(f"serper account answer: {list(data)}")
    except Exception as e:
        print(f"serper balance check failed: {e}")
    return None


def serper(query, window=None, page=1, gl=None):
    q = {"q": query, "num": 10, "tbs": f"qdr:{window or WINDOW}"}
    if page > 1:
        q["page"] = page
    if gl:
        q["gl"] = gl
    body = json.dumps(q).encode()
    req = urllib.request.Request("https://google.serper.dev/search", data=body, method="POST",
                                 headers={"X-API-KEY": SERPER_KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r).get("organic", [])


def load_json(name, default):
    try:
        with open(os.path.join(STATE_DIR, name)) as f:
            return json.load(f)
    except Exception:
        return default


def save_json(name, data):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, name), "w") as f:
        json.dump(data, f, indent=1)


def prune(seen, days=180):
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return {k: v for k, v in seen.items() if v >= cutoff}


def telegram(text):
    if DRY or not (TG_TOKEN and TG_CHAT):
        print(("(dry run) " if DRY else "(no Telegram secrets) ") + "message:\n" + text + "\n")
        return
    time.sleep(0.6)
    data = urllib.parse.urlencode({"chat_id": TG_CHAT, "text": text[:3900], "disable_web_page_preview": "true"}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", data=data, timeout=30)
    except Exception as e:
        print(f"telegram failed: {e}")


def why_matched(lead):
    text = f"{lead.get('title', '')} {lead.get('snippet', '')}"
    hits = []
    for p, w in NEED:
        m = re.search(p, text, re.I)
        if m and m.group(0).lower() not in hits:
            hits.append(m.group(0).lower())
    paid = "yes" if PAYMENT.search(text) else "not stated"
    return f"Matched on: {', '.join(hits[:5]) or lead.get('type', '')} | pay or budget mentioned: {paid}"


def format_post(n, lead):
    when = age_text(lead.get("date", ""))
    extra = ", ".join(x for x in (f"by a {lead['who']}" if lead.get("who") else "",
                                  f"budget {lead['budget']}" if lead.get("budget") else "", when) if x)
    return (f"{(niche_of(lead) or 'roblox').title()} lead {n}: {LABEL.get(lead['type'], lead['type'])}\n"
            f"Fit {lead['fit']}/10 on {host_of(lead['link'])}" + (f", {extra}" if extra else "") + "\n\n"
            f"{lead.get('summary') or lead.get('title', '')}\n"
            + (f"Their words: \"{re.sub(chr(10), ' ', lead.get('snippet', ''))[:240]}\"\n" if lead.get("snippet") else "")
            + f"{why_matched(lead)}\n{lead['link']}\n"
            + ((signals.contact_line(lead.get("contact") or {}) + "\n") if (lead.get("contact") or {}) else "")
            + (f"\nMessage to send (Discord or DM):\n{forum_dm(lead)}\n" if (lead.get("contact") or {}).get("discord") or (lead.get("contact") or {}).get("dm_link") else "") + "\n"
            f"Draft reply:\n{lead['reply']}")


def format_emails(leads, total):
    by = {n: sum(1 for l in leads if l.get("niche", "roblox") == n) for n in NICHES}
    lines = [f"Email leads: {len(leads)} new (" + ", ".join(f"{v} {k.title()}" for k, v in by.items()) +
             f"), sellers and kids filtered out. {total} saved in total."]
    for i, l in enumerate(leads, 1):
        if l["source"].startswith("web_"):
            lines.append(f"\n{i}. [{l.get('niche', 'roblox').title()}] {l['channel']} ({l['source'][4:]})\n{l['email']}\n{l['url']}\n{l['angle']}")
            continue
        subs = f"{l['subscribers']:,} subs" if isinstance(l["subscribers"], int) else "subs unknown"
        up = f", last upload {l['last_upload']}" if l.get("last_upload") else ""
        via = " via comments" if l["source"] == "youtube_comments" else ""
        lines.append(f"\n{i}. [{l.get('niche', 'roblox').title()}] {l['channel']} ({subs}{up}{via})\n{l['email']}\n{l['url']}\n{l['angle']}")
    return "\n".join(lines)


# =========================================================================== runs
DEVFORUM_QUERIES = ["hiring programmer paid order:latest", "need scripter paid order:latest", "looking for 3d artist order:latest", "need accessory ugc order:latest", "character model rig order:latest", "[Hiring] order:latest", "looking for scripter order:latest", "looking for builder order:latest",
                    "looking for modeler order:latest", "need animator order:latest", "trailer thumbnail icon order:latest",
                    "starting a new game team order:latest"]


def rel_date(ts):
    """'3 hours ago' from an ISO time or unix seconds, the form the rest of the scout understands."""
    try:
        t = datetime.fromtimestamp(float(ts), timezone.utc) if isinstance(ts, (int, float)) else datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return ""
    mins = max(0, int((datetime.now(timezone.utc) - t).total_seconds() // 60))
    return f"{mins} minutes ago" if mins < 60 else (f"{mins // 60} hours ago" if mins < 2880 else f"{mins // 1440} days ago")


def get_json(url, limit=600_000, timeout=15):
    return json.loads(signals.get_bytes(url, timeout, limit).decode("utf-8", "ignore") or "{}")


def devforum_items(seen, per_run=3):
    """The DevForum's own search (Discourse) costs no Serper credits. Results look like search results so the same rules apply."""
    out = []
    k = _slot(len(DEVFORUM_QUERIES), per_run)
    for q in (DEVFORUM_QUERIES[k:] + DEVFORUM_QUERIES[:k])[:per_run]:
        data, err = None, ""
        for attempt in (1, 2):
            try:
                data = get_json("https://devforum.roblox.com/search.json?" + urllib.parse.urlencode({"q": q}))
                break
            except Exception as e:
                err = type(e).__name__
                if attempt == 1:
                    time.sleep(1.0)
        if data is None:
            print(f"devforum search failed ({err}): {q}")
            continue
        if not data.get("topics"):
            print(f"devforum search gave no topics for {q!r}; keys: {list(data)[:6]} {str(data)[:160]}")
        blurbs = {p.get("topic_id"): p.get("blurb", "") for p in data.get("posts", [])}
        for t in data.get("topics", []):
            link = f"https://devforum.roblox.com/t/{t.get('slug')}/{t.get('id')}"
            if norm_url(link) in seen:
                continue
            out.append({"title": t.get("title", "") + " - Developer Forum", "snippet": blurbs.get(t.get("id"), ""),
                        "link": link, "date": rel_date(t.get("created_at") or "")})
    print(f"devforum search: {len(out)} topics")
    return out


def devforum_listing_items(seen, limit=30):
    """The Find and Hire Talent category (c/collaboration/recruitment/82), newest first: every thread the moment it is posted."""
    try:
        data = get_json("https://devforum.roblox.com/c/collaboration/recruitment/82/l/latest.json?order=created")
    except Exception as e:
        print(f"devforum listing failed ({type(e).__name__})")
        return []
    out = []
    for t in ((data.get("topic_list") or {}).get("topics") or [])[:limit]:
        slug, tid = t.get("slug"), t.get("id")
        if not slug or not tid:
            continue
        link = f"https://devforum.roblox.com/t/{slug}/{tid}"
        if norm_url(link) in seen:
            continue
        excerpt = html.unescape(re.sub(r"\s+", " ", t.get("excerpt") or "")).strip()
        out.append({"title": t.get("title", "") + " - Developer Forum", "snippet": excerpt[:600],
                    "link": link, "date": rel_date(t.get("created_at") or ""), "topic_id": tid})
    print(f"devforum listing: {len(out)} new topics")
    return out


def devforum_opening_post(topic_id):
    """Full text of a topic's first post, so a short excerpt does not hide the role, scope or payment."""
    try:
        posts = ((get_json(f"https://devforum.roblox.com/t/{topic_id}.json").get("post_stream") or {}).get("posts") or [])
        text = re.sub(r"<[^>]+>", " ", posts[0].get("cooked") or "") if posts else ""
    except Exception:
        return ""
    return html.unescape(re.sub(r"\s+", " ", text)).strip()


def build_leads(ranked, limit=None):
    """Judges and drafts replies for scored posts, adds how to contact the poster, newest first."""
    limit = limit or MAX_POST_ALERTS
    leads = []
    for item in ranked[:limit * 3]:
        judged = ai_judge(item)
        if judged:
            if judged.get("type") == "SKIP" or judged["fit"] < 5:
                continue
            kind = judged["type"] if judged.get("type") in TEMPLATES else item["type"]
            lead = dict(item, type=kind, fit=judged["fit"], who=judged.get("who", ""), budget=judged.get("budget", ""),
                        summary=judged.get("summary", ""), reply=judged.get("reply") or template_for(kind, niche_of(item), clean_text(item)[0]))
        else:
            lead = dict(item, fit=min(10, item["score"]), who="", budget="", summary="",
                        reply=template_for(item["type"], niche_of(item), clean_text(item)[0]))
        leads.append(lead)
        if len(leads) >= limit:
            break
    leads.sort(key=lambda x: (age_hours(x.get("date", "")) or 999, -x["fit"]))
    for lead in leads:
        if not DRY or os.getenv("FORUM_CONTACTS_DRY") == "1":
            lead["contact"] = signals.forum_contact(lead["link"])
    return leads


def run_posts(seen):
    queries = list(POST_QUERIES)
    for line in os.getenv("ROBLOX_SCOUT_EXTRA", "").splitlines():
        if "|" in line:
            kind, q = line.split("|", 1)
            queries.append((q.strip(), kind.strip().upper()))
    found, titles, stopped = {}, set(), None
    for item in devforum_items(seen) + devforum_listing_items(seen):
        key = norm_url(item["link"])
        score, kind = rule_score(item, "BUILD")
        if score >= MIN_SCORE and key not in found:
            found[key] = dict(item, score=score, type=kind, key=key)
    if len(queries) > MAX_POST_QUERIES:  # rotate: the two posts runs a day cover the whole list between them
        half = (datetime.now(timezone.utc).timetuple().tm_yday * 2 + datetime.now(timezone.utc).hour // 12) % 2
        queries = queries[half::2] + queries[1 - half::2]
    for q, hint in queries[:MAX_POST_QUERIES]:
        try:
            results = serper(q)
        except urllib.error.HTTPError as e:
            stopped = f"Roblox scout stopped: search returned HTTP {e.code}. Check the Serper credits and key."
            break
        except Exception as e:
            print(f"search failed ({e}): {q}")
            continue
        for item in results:
            key = norm_url(item.get("link", ""))
            title_key = re.sub(r"\W+", "", (item.get("title", "") + item.get("snippet", "")[:80]).lower())
            if not key or key in seen or key in found or title_key in titles:
                continue
            score, kind = rule_score(item, hint)
            if score >= MIN_SCORE:
                titles.add(title_key)
                found[key] = dict(item, score=score, type=kind, key=key)
    ranked = sorted(found.values(), key=lambda x: -x["score"])
    print(f"posts: {len(ranked)} candidates after rules")
    leads = build_leads(ranked)
    return leads, [i["key"] for i in ranked], stopped


# ---- hot scan: free sources every 2 hours, an instant Telegram ping for fresh buyer posts
# Where people post paid work for what you do now: game development (Roblox, UEFN, FiveM, Minecraft servers), 3D characters
# and VTuber models, plus the general hiring boards. The thumbnail-era subreddits (NewTubers, thumbnails, VALORANT, r/roblox)
# were dropped on 15 Dec: they gave almost no buyers. Override with the HOT_SUBS variable (comma separated).
HOT_SUBS = tuple(x.strip() for x in (os.getenv("HOT_SUBS") or
                 "forhire,gameDevClassifieds,HungryArtists,hireanartist,commissions,robloxgamedev,ROBLOXStudio,RobloxDevelopers,"
                 "CreatorServices,INAT,FortniteCreative,FiveM,admincraft,vtubers,VirtualYoutubers,VtuberCommissions,"
                 "3Dmodeling,Discord_Bots").split(",") if x.strip())
HOT_MAX_AGE = float(os.getenv("HOT_MAX_AGE_HOURS", "8"))
BOARD_URLS = [u.strip() for u in os.getenv("SCOUT_BOARD_URLS", "").splitlines() if u.strip().startswith("http")]


def reddit_items(seen):
    out = []
    for sub in HOT_SUBS:
        try:
            data = get_json(f"https://www.reddit.com/r/{sub}/new.json?limit=40", 400_000)
        except Exception as e:
            code = getattr(e, "code", type(e).__name__)
            rss = board_items(seen, [f"https://www.reddit.com/r/{sub}/new/.rss?limit=40"])
            print(f"reddit r/{sub} json failed ({code}); rss gave {len(rss)}")
            out += rss
            continue
        for ch in data.get("data", {}).get("children", []):
            d = ch.get("data", {})
            link = "https://www.reddit.com" + d.get("permalink", "")
            if d.get("permalink") and norm_url(link) not in seen:
                out.append({"title": d.get("title", ""), "snippet": (d.get("selftext") or "")[:600], "link": link,
                            "date": rel_date(d.get("created_utc", 0))})
    print(f"reddit: {len(out)} new posts")
    return out


ARCTIC_URL = "https://arctic-shift.photon-reddit.com/api/posts/search"
HOT_REDDIT_LOOKBACK = float(os.getenv("HOT_REDDIT_LOOKBACK_HOURS", "6"))
HOT_REDDIT_LIMIT = int(os.getenv("HOT_REDDIT_LIMIT", "50"))
ARCTIC_FIELDS = "id,title,selftext,created_utc,subreddit"
ARCTIC_WORKERS = int(os.getenv("HOT_ARCTIC_WORKERS", "2"))


def arctic_sub_items(sub, seen, since):
    """One subreddit's newest posts through Arctic Shift (free Reddit archive that cloud runners can reach)."""
    query = urllib.parse.urlencode({"subreddit": sub, "after": int(since), "limit": HOT_REDDIT_LIMIT,
                                    "sort": "desc", "fields": ARCTIC_FIELDS})
    last = ""
    for attempt in range(5):
        try:
            rows = get_json(f"{ARCTIC_URL}?{query}", 400_000, timeout=40).get("data")
            if isinstance(rows, list):
                out = []
                for d in rows:
                    pid = d.get("id")
                    if not pid or not d.get("title"):
                        continue
                    link = f"https://www.reddit.com/r/{sub}/comments/{pid}/"
                    if norm_url(link) in seen:
                        continue
                    body = d.get("selftext") or ""
                    if body.strip().lower() in ("[removed]", "[deleted]"):
                        body = ""
                    out.append({"title": d.get("title", ""), "snippet": body[:600], "link": link,
                                "date": rel_date(d.get("created_utc", 0))})
                return out
            last = "no data"
        except Exception as e:
            code = getattr(e, "code", None)
            last = f"HTTP {code}" if code else type(e).__name__
        if attempt < 4:
            time.sleep(0.5 + attempt)   # the server times out cold queries; the retry usually hits the warm result
    print(f"arctic r/{sub} failed after 5 tries ({last})")
    return None


def arctic_items(seen):
    """Reddit buyer posts from the hot subreddits via Arctic Shift; Reddit's own new.json answers 403 to cloud servers."""
    since = time.time() - max(HOT_REDDIT_LOOKBACK, HOT_MAX_AGE + 4) * 3600
    out, ok = [], 0
    with ThreadPoolExecutor(max_workers=max(1, ARCTIC_WORKERS)) as pool:
        for rows in pool.map(lambda sub: arctic_sub_items(sub, seen, since), HOT_SUBS):
            if rows is None:
                continue
            ok += 1
            out += rows
    print(f"arctic reddit: {len(out)} new posts from {ok}/{len(HOT_SUBS)} subreddits")
    return out


ITEM_RE = re.compile(r"<(?:item|entry)\b.*?</(?:item|entry)>", re.S | re.I)


def board_items(seen, urls=None):
    """Job boards and forum sections you list in SCOUT_BOARD_URLS (one URL per line). RSS/Atom, or a plain page whose links are post titles."""
    out = []
    for url in (BOARD_URLS if urls is None else urls):
        try:
            raw = signals.get_bytes(url, 15, 600_000).decode("utf-8", "ignore")
        except Exception as e:
            print(f"board failed ({type(e).__name__}): {host_of(url)}")
            continue
        host = urllib.parse.urlparse(url).netloc
        entries = []
        if re.search(r"<(rss|feed)\b", raw[:500], re.I):
            for m in ITEM_RE.findall(raw):
                title = re.sub(r"<[^>]+>|<!\[CDATA\[|\]\]>", "", (re.search(r"<title[^>]*>(.*?)</title>", m, re.S | re.I) or [None, ""])[1]).strip()
                link = (re.search(r"<link[^>]*href=[\"']([^\"']+)", m, re.I) or re.search(r"<link[^>]*>(.*?)</link>", m, re.S | re.I) or [None, ""])[1].strip()
                desc = re.sub(r"<[^>]+>|<!\[CDATA\[|\]\]>", " ", (re.search(r"<(?:description|summary|content)[^>]*>(.*?)</(?:description|summary|content)>", m, re.S | re.I) or [None, ""])[1])
                when = (re.search(r"<(?:updated|published|pubDate|dc:date)[^>]*>(.*?)</", m, re.S | re.I) or [None, ""])[1].strip()
                entries.append((title, link, re.sub(r"\s+", " ", desc)[:400], when))
        else:
            for href, text in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', raw, re.S | re.I):
                text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
                full = urllib.parse.urljoin(url, href)
                if len(text) >= 18 and urllib.parse.urlparse(full).netloc == host and full != url:
                    entries.append((text, full, "", ""))
        for title, link, desc, when in entries:
            if link and norm_url(link) not in seen:
                date = ""
                if when:
                    try:
                        from email.utils import parsedate_to_datetime
                        date = rel_date(parsedate_to_datetime(when).timestamp()) if not when[:2].isdigit() or "," in when else rel_date(when)
                    except Exception:
                        date = rel_date(when)
                out.append({"title": title, "snippet": desc, "link": link, "date": date})
    print(f"boards: {len(out)} new entries")
    return out


def run_hot(seen):
    """Free sources only (no Serper credits): the DevForum, Reddit and your own board list. Only fresh buyer posts are sent."""
    listing = devforum_listing_items(seen)
    fresh_listing = []
    for i in listing:
        h = age_hours(i.get("date", ""))
        if h is not None and h <= HOT_MAX_AGE:
            fresh_listing.append(i)
    for item in fresh_listing[:10]:
        body = devforum_opening_post(item["topic_id"])
        if len(body) > len(item.get("snippet", "")):
            item["snippet"] = body[:1200]
    items = devforum_items(seen, per_run=len(DEVFORUM_QUERIES)) + listing + board_items(seen)
    if os.getenv("HOT_REDDIT") == "1":   # Reddit answers 403 to GitHub's servers, so it is off unless a proxy makes it work
        items += reddit_items(seen)
    elif os.getenv("HOT_ARCTIC", "1") != "0":
        try:
            items += arctic_items(seen)
        except Exception as e:
            print(f"arctic reddit failed ({type(e).__name__})")
    found, keys = {}, []
    for item in items:
        key = norm_url(item["link"])
        keys.append(key)
        age = age_hours(item.get("date", ""))
        if age is not None and age > HOT_MAX_AGE:
            continue
        score, kind = rule_score(item, "BUILD")
        if score >= MIN_SCORE and key not in found:
            found[key] = dict(item, score=score, type=kind, key=key)
    ranked = sorted(found.values(), key=lambda x: -x["score"])
    fresh = sum(1 for i in items if (age_hours(i.get("date", "")) if age_hours(i.get("date", "")) is not None else 1e9) <= HOT_MAX_AGE)
    anyage = sum(1 for i in items if rule_score(i, "BUILD")[0] >= MIN_SCORE)
    print(f"hot: {len(items)} posts looked at, {fresh} within {HOT_MAX_AGE:g}h, {anyage} buyer posts at any age, {len(ranked)} fresh buyer posts")
    return build_leads(ranked, limit=8), keys


def _work_link(lead):
    """The portfolio page that matches what this post asked for (animation, thumbnails, development, 3D), not just the home page."""
    from portfolio_pages import page_for, url
    page, anchor = page_for(niche=niche_of(lead) or "roblox", post_type=lead.get("type"))
    return url(os.getenv("PORTFOLIO_URL", "portfolio.iffystudio.site"), page, anchor)


def forum_dm(lead):
    """A short first message to send by hand to someone who posted that they need help: no price, no free offer."""
    host = host_of(lead.get("link", ""))
    where = {"devforum.roblox.com": " on the DevForum", "reddit.com": " on Reddit"}.get(host, f" on {host}" if host else "")
    post = re.sub(BOILERPLATE, "", lead.get("title", "")).strip()
    post = re.sub(r"^\[[^\]]*\]\s*", "", post)[:70]
    game = NICHE_NAME.get(niche_of(lead) or "roblox", "Roblox")
    if niche_of(lead) == "aivideo":
        return (f"Hey, saw your post \"{post}\"{where}. We make AI video: UGC-style ads, product spots, music videos and trailers, "
                f"without a film shoot. My work: {_work_link(lead)}. "
                f"What's the product or story and when do you need it? I'll send a quote once I know.")
    if niche_of(lead) == "unreal":
        what = {"ART": "Steam capsule and key art", "VIDEO": "game trailers", "MODEL": "3D characters", "ANIM": "character animation",
                "DEV": "Unreal Engine development"}.get(lead.get("type"), "Steam capsule art, trailers and 3D characters")
        return (f"Hey, saw your post \"{post}\"{where}. My team and I make {what} for indie games. My work: "
                f"{_work_link(lead)}. What exactly do you need and by when? I'll send a quote once I know.")
    what = {"ANIM": f"{game} animations", "VIDEO": f"{game} trailers and cinematics", "THUMB": f"{game} thumbnails and icons",
            "LAUNCH": f"{game} trailers and thumbnails", "YTER": f"{game} video editing and thumbnails", "BUILD": f"{game} development (scripting, maps, full games) plus trailers and art", "MODEL": f"{game} characters, accessories and 3D models", "DEV": f"{game} development: scripting, maps and full games"}.get(lead.get("type"), f"{game} animations and trailers")
    return (f"Hey, saw your post \"{post}\"{where}. {"My team and I do" if lead.get("type") in ("BUILD", "DEV") else "I make"} {what}. My work: {_work_link(lead)}. "
            + ("Which roles are you still looking to fill? I'll send a quote once I know." if lead.get("type") == "BUILD" else
               "What exactly do you need and by when? I'll send a quote once I know."))


def forum_email_leads(posts):
    """A poster who published an email in their post or profile becomes an email lead for the outreach."""
    out = []
    for p in posts:
        c = p.get("contact") or {}
        e = (c.get("email") or "").lower()
        if not e or not usable_email(e):
            continue
        if p.get("type") in ("BUILD", "DEV") or not PAYMENT.search(f"{p.get('title', '')} {p.get('snippet', '')}"):
            continue   # these only ever come to you as an alert: they need a person to read the post first
        out.append({"source": "forum", "niche": niche_of(p) or "roblox", "channel": c.get("profile", ""),
                    "channel_id": c.get("profile", ""), "url": p["link"], "email": e, "subscribers": None,
                    "post_title": re.sub(BOILERPLATE, "", p.get("title", "")).strip()[:90], "post_type": p.get("type", ""), "forum_checked": True,
                    "angle": LABEL.get(p.get("type"), "Buyer post"), "key": "forum:" + p["key"], "need": 9})
    return out


# ---- Steam: indie games coming soon or just released, with a public support email, and what their page is missing
STEAM_BIG = ("electronic arts", "ubisoft", "activision", "sony", "microsoft", "bandai", "square enix", "capcom", "sega",
             "bethesda", "2k", "take-two", "nintendo", "valve", "tencent", "netease", "embracer", "annapurna", "devolver", "team17",
             "paradox", "focus", "nacon", "thq", "warner", "konami", "koei", "wb games", "xbox", "playstation")
STEAM_PER_RUN = int(os.getenv("STEAM_APPS_PER_RUN", "20"))


def steam_app_ids(offset):
    url = ("https://store.steampowered.com/search/results/?query&start=%d&count=50&filter=comingsoon&category1=998&infinite=1" % offset)
    data = json.loads(signals.get_bytes(url, 20, 900_000).decode("utf-8", "ignore") or "{}")
    return list(dict.fromkeys(re.findall(r'data-ds-appid="(\d+)"', data.get("results_html", ""))))


def steam_details(appid):
    url = f"https://store.steampowered.com/api/appdetails?appids={appid}&cc=us&l=english"
    d = json.loads(signals.get_bytes(url, 20, 600_000).decode("utf-8", "ignore") or "{}").get(str(appid), {})
    return d.get("data") if d.get("success") else None


def steam_lead(app):
    """A lead from Steam app data, or None. Pure function (no network) so it can be tested."""
    if not app or app.get("type") != "game":
        return None
    devs, pubs = app.get("developers") or [], app.get("publishers") or []
    names = " ".join(devs + pubs).lower()
    if not devs or any(b in names for b in STEAM_BIG):
        return None
    if pubs and pubs[0].strip().lower() != devs[0].strip().lower():
        return None   # published by someone else: the publisher handles marketing
    support = (app.get("support_info") or {})
    email = (support.get("email") or "").strip().lower()
    web = (app.get("website") or "").strip()
    if not usable_email(email):
        email = ""
    movies, shots = len(app.get("movies") or []), len(app.get("screenshots") or [])
    text = " ".join(str(app.get(k) or "") for k in ("short_description", "about_the_game", "detailed_description")).lower()
    reqs = json.dumps(app.get("pc_requirements") or "").lower()
    ue = "unreal" in text or "unreal" in reqs
    release = (app.get("release_date") or {})
    need = (3 if movies == 0 else 0) + (1 if shots < 6 else 0) + (2 if ue else 0) + (1 if release.get("coming_soon") else 0)
    disc = chat_leads.discord_in(" ".join(str(app.get(k) or "") for k in ("about_the_game", "detailed_description", "short_description", "website")))
    return {"source": "steam", "niche": "unreal", "lang": "en", "channel": devs[0], "game": app.get("name", ""),
            "channel_id": str(app.get("steam_appid", "")), "url": f"https://store.steampowered.com/app/{app.get('steam_appid')}/",
            "email": email, "website": web, "subscribers": None, "movies": movies, "screenshots": shots, "unreal": ue,
            "coming_soon": bool(release.get("coming_soon")), "need": need, "key": f"steam:{app.get('steam_appid')}", "discord": disc,
            "angle": ("No trailer on the Steam page" if movies == 0 else "Steam page: capsule, key art or trailer refresh")}


def steam_leads(seen):
    leads, checked = [], []
    try:
        offset = (_slot(40, 1) % 40) * 50
        ids = [i for i in steam_app_ids(offset) if f"steam:{i}" not in seen][:STEAM_PER_RUN]
    except Exception as e:
        print(f"steam list failed ({type(e).__name__})")
        return [], []
    for appid in ids:
        checked.append(f"steam:{appid}")
        try:
            lead = steam_lead(steam_details(appid))
        except Exception as e:
            print(f"steam app {appid} failed ({type(e).__name__})")
            continue
        time.sleep(1.2)
        if not lead:
            continue
        if not lead["email"] and lead["website"] and not any(h in lead["website"] for h in ("steampowered", "twitter.com", "x.com", "discord", "youtube", "facebook", "instagram")):
            try:
                host = urllib.parse.urlparse(lead["website"]).netloc
                emails, _ = page_emails(fetch(lead["website"]))
                emails = [e for e in emails if usable_email(e, host)]
                lead["email"] = best_email(emails, host) if emails else ""
            except Exception:
                pass
        if lead["email"]:
            leads.append(lead)
        elif lead.get("discord"):
            CHAT_FOUND.append(dict(lead, source="steam_chat", name=lead["game"], snippet=""))
    print(f"steam: {len(ids)} games checked, {len(leads)} with an email; {sum(1 for l in leads if l['movies'] == 0)} have no trailer")
    return leads, checked


def backfill_signals(limit=60):
    """Adds thumbnail and activity signals to waiting leads that were saved before the signals existed."""
    if not YOUTUBE_KEY:
        return 0
    allp = load_json("email_leads.json", [])
    todo = [l for l in allp if l.get("status", "new") == "new" and l.get("channel_id")
            and str(l.get("source", "")).startswith("youtube")
            and (not l.get("sig") or ("thumb_punch" not in l and l.get("sig_retry", 0) < 2))][:limit]
    for l in todo:
        l["sig_retry"] = l.get("sig_retry", 0) + (1 if l.get("sig") else 0)
    if os.getenv("BACKFILL_LIMIT"):
        todo = todo[:int(os.environ["BACKFILL_LIMIT"])]
    for l in todo:
        try:
            ch = yt_get("channels", {"part": "snippet,contentDetails", "id": l["channel_id"]}).get("items", [])
            pl = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"] if ch else ""
            if ch and (looks_like_child(ch[0]["snippet"].get("title", "") + " " + ch[0]["snippet"].get("description", ""))
                       or ch[0]["snippet"].get("madeForKids")):
                l["status"] = "skipped"      # possibly run by a child: never emailed
                l["skip_reason"] = "age"
                l["sig"] = 1
                continue
            items = yt_get("playlistItems", {"part": "contentDetails,snippet", "playlistId": pl, "maxResults": 10}).get("items", []) if pl else []
            signals.add_signals(l, items)
        except Exception as e:
            l["sig"] = 1  # do not retry a channel that fails
            print(f"backfill failed: {type(e).__name__}")
    if todo and not DRY:
        save_json("email_leads.json", allp)
    print(f"signals added to {len(todo)} waiting leads; weak thumbnails: {sum(1 for l in todo if l.get('thumb_weak'))}; "
          f"skipped as possibly young: {sum(1 for l in todo if l.get('skip_reason') == 'age')}")
    return len(todo)


def run_emails(seen):
    leads, checked = [], []
    backfill_signals()
    for niche in NICHES:
        got, chk = [], []
        if YOUTUBE_KEY:
            got, chk = youtube_api_leads(seen, niche)
            if YT_COMMENTS and niche in ("roblox", "minecraft"):
                more, more_chk = youtube_comment_leads(seen, niche)
                got, chk = got + more, chk + more_chk
        if not got and SERPER_KEY and YT_SERPER_QUERIES:
            more, more_chk = youtube_serper_leads(seen, niche)
            got, chk = got + more, chk + more_chk
        leads, checked = leads + got, checked + chk
    if YOUTUBE_KEY and os.getenv("DAILY_CREATORS", "1") != "0" and DAILY_ON:
        try:
            more, more_chk = daily_creator_leads(seen)
            leads, checked = leads + more, checked + more_chk
        except Exception as e:
            print(f"daily creator scout failed ({type(e).__name__})")
    if os.getenv("STEAM_SCOUT", "1") != "0":
        try:
            more, more_chk = steam_leads(seen)
            leads, checked = leads + more, checked + more_chk
        except Exception as e:
            print(f"steam scout failed ({type(e).__name__})")
    if YOUTUBE_KEY and LANGS and lang_run():
        for lang in LANGS:
            if lang not in LANG_TOPICS:
                continue
            for niche in LANG_NICHES:
                got, chk = youtube_api_leads(seen, niche, lang)
                leads, checked = leads + got, checked + chk
    if SERPER_KEY and "--no-web" not in ARGS and ("--web" in ARGS or os.getenv("WEB_EVERY_RUN") == "1"):
        more, more_checked = web_leads(seen)
        leads, checked = leads + more, checked + more_checked
    unique, emails = [], set()
    for l in leads:
        if l["email"] not in emails:
            emails.add(l["email"])
            unique.append(l)
    return unique, checked


def save_email_leads(new):
    """All email leads ever found, in roblox_scout_state/ (cached, never committed) plus an encrypted copy."""
    allp = load_json("email_leads.json", [])
    known = {(l.get("email") or "").strip().lower() for l in allp}
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for l in new:
        l["email"] = (l.get("email") or "").strip().lower()
        from countries import lead_excluded
        if lead_excluded(l):
            continue   # excluded market: never saved
        if l["email"] and l["email"] not in known:
            known.add(l["email"])
            allp.append(dict(l, found=stamp, status="new"))
    save_json("email_leads.json", allp)
    fields = ["found", "status", "channel", "email", "other_emails", "subscribers", "videos", "country",
              "last_upload", "angle", "url", "source"]
    path = os.path.join(STATE_DIR, "roblox_email_leads.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for l in allp:
            w.writerow(dict(l, other_emails=" ".join(l.get("other_emails", []))))
    return len(allp)


URGENT_CHAT_MAX = int(os.getenv("URGENT_CHAT_MAX", "12"))


HIGH_VALUE_TYPES = ("VIDEO", "MODEL", "ANIM", "ART", "DEV", "BUILD", "LAUNCH")   # trailers, 3D, animation, key art, dev work


def high_value_post(p):
    """A post worth a personal reply: the big-ticket work, not thumbnails and simple edits."""
    return p.get("type") in HIGH_VALUE_TYPES and p.get("type") != "THUMB"


def urgent_chat_leads(blocks):
    """Posts where someone asked for work you offer and listed a Discord or WhatsApp: one Telegram message each, at once."""
    if DRY:
        return 0
    sent = 0
    for text in blocks[:URGENT_CHAT_MAX]:
        digest.urgent("POSTED A JOB YOU DO, AND YOU CAN CHAT WITH THEM: message them now, the first good reply usually wins.\n\n" + text)
        sent += 1
    return sent


def has_chat(c):
    c = c or {}
    return bool(c.get("discord") or c.get("whatsapp"))


def holiday_active():
    return datetime.now(timezone.utc).date() <= datetime.fromisoformat(os.getenv("HOLIDAY_UNTIL", "2027-01-05")).date()


NICHE3D_PER_RUN = int(os.getenv("NICHE3D_QUERIES_PER_RUN", "4"))


def run_3d(seen):
    """Miniature brands and e-commerce brands (search, one query per niche per paid run). VTubers come from YouTube."""
    leads, checked = [], []
    for niche, pool in niche3d.QUERIES.items():
        per = int(os.getenv("AIVIDEO_QUERIES_PER_RUN", "4")) if niche == "aivideo" else max(1, NICHE3D_PER_RUN // 2)
        k = _slot(len(pool), per)
        picks = (pool[k:] + pool[:k])[:per]
        if niche == "aivideo" and holiday_active():   # half the AI video searches go to Christmas and New Year buyers
            h = niche3d.HOLIDAY_QUERIES
            hk = _slot(len(h), 2)
            picks = (h[hk:] + h[:hk])[:2] + picks[:max(1, per - 2)]
        for entry in picks:
            q, where, category = (entry + ("",))[:3]
            try:
                results = serper(q, window="y")
            except Exception as e:
                print(f"3d search failed ({type(e).__name__}): {q[:50]}")
                continue
            for item in results:
                lead = niche3d.lead_from_result(item, niche, where, category)
                if not lead or lead["key"] in seen or any(l["key"] == lead["key"] for l in leads):
                    continue
                checked.append(lead["key"])
                text = f"{item.get('title', '')} {item.get('snippet', '')}"
                if looks_like_child(text) or is_seller_channel(text):
                    continue
                niche3d.enrich(lead, lambda u: signals.get_bytes(u, 15, 600_000).decode("utf-8", "ignore"))
                if lead["email"] and not usable_email(lead["email"]):
                    lead["email"] = ""
                leads.append(lead)
    print(f"3d niches: {len(leads)} leads ({sum(1 for l in leads if l['email'])} with an email, "
          f"{sum(1 for l in leads if l['contacts'] and not l['email'])} with only social or Discord contacts)")
    return leads, checked


BIG3D_NICHES = [n.strip() for n in os.getenv("BIG3D_NICHES", "aivideo,characters,vtuber,product,minis").split(",") if n.strip()]
BIG3D_TARGET = int(os.getenv("BIG3D_TARGET", "200") or 200)
BIG3D_BUDGET = int(os.getenv("BIG3D_MAX_SEARCHES", "400") or 400)   # Serper credits this run may use at most
BIG3D_MINUTES = int(os.getenv("BIG3D_MINUTES", "85") or 85)   # stop in time to save what was found
BIG3D_COUNTRIES = ("us", "gb", "ca", "au", "nz", "ie")


def run_3d_big(seen, known_emails, target=BIG3D_TARGET, budget=None):
    """One big AI video and 3D scout: every search in those pools, in several countries and two result pages, until
    `target` new leads with an email are found or the search budget is spent. Pages are read 16 at a time."""
    from concurrent.futures import ThreadPoolExecutor
    budget = budget or BIG3D_BUDGET
    plan = []   # (niche, entry, country, page): spread the niches so each gets a fair share before the budget runs out
    for page in (1, 2):
        for gl in BIG3D_COUNTRIES:
            rows = []
            for niche in BIG3D_NICHES:
                rows.append([(niche, e, gl, page) for e in niche3d.QUERIES.get(niche, [])])
            while any(rows):
                for r in rows:
                    if r:
                        plan.append(r.pop(0))
    done = load_json("big3d_done.json", {})   # searches already run in the last 30 days: skipped, they'd find the same pages
    cut = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    done = {k: v for k, v in done.items() if v >= cut}
    plan = [x for x in plan if f"{x[1][0]}|{x[2]}|{x[3]}" not in done]
    print(f"big 3d scout: {len(plan)} searches not run yet", flush=True)
    leads, checked, hosts, used, emails = [], [], set(), 0, set()
    fetch = lambda u: signals.get_bytes(u, 8, 600_000).decode("utf-8", "ignore")
    pool, t0 = ThreadPoolExecutor(16), time.time()
    for niche, entry, gl, page in plan:
        if len(emails) >= target or used >= budget or time.time() - t0 > BIG3D_MINUTES * 60:
            break
        q, where, category = (entry + ("",))[:3]
        used += 1
        done[f"{q}|{gl}|{page}"] = datetime.now(timezone.utc).isoformat()
        try:
            results = serper(q, window="y", page=page, gl=gl)
        except Exception as e:
            print(f"3d search failed ({type(e).__name__}): {q[:50]}")
            continue
        batch = []
        for item in results:
            lead = niche3d.lead_from_result(item, niche, where, category)
            if not lead or lead["key"] in seen or lead["host"] in hosts:
                continue
            hosts.add(lead["host"])
            checked.append(lead["key"])
            text = f"{item.get('title', '')} {item.get('snippet', '')}"
            if looks_like_child(text) or is_seller_channel(text):
                continue
            batch.append(lead)
        list(pool.map(lambda l: niche3d.enrich(l, fetch), batch))
        for lead in batch:
            e = (lead.get("email") or "").strip().lower()
            if e and (not usable_email(e) or e in known_emails or e in emails):
                lead["email"] = ""
            elif e:
                emails.add(e)
            leads.append(lead)
        if used % 10 == 0:
            print(f"big 3d scout: {used} searches, {len(emails)} new leads with an email", flush=True)
    pool.shutdown()
    if not DRY:
        save_json("big3d_done.json", done)
    by = {}
    for l in leads:
        if l.get("email"):
            by[l["niche"]] = by.get(l["niche"], 0) + 1
    print(f"big 3d scout done: {used} searches, {len(emails)} new leads with an email "
          f"({', '.join(f'{k} {v}' for k, v in sorted(by.items(), key=lambda x: -x[1]))})", flush=True)
    return leads, checked, used, by


def main_big3d(seen, now):
    known = {(l.get("email") or "").strip().lower() for l in load_json("email_leads.json", [])}
    leads, checked, used, by = run_3d_big(seen, known)
    withmail = [l for l in leads if l.get("email")]
    if DRY:
        print(f"{len(withmail)} leads with an email (not printed: the log is public)")
        return
    emails = [{"source": f"3d_{l['niche']}", "niche": l["niche"], "lang": "en", "channel": l["name"], "channel_id": l["host"],
               "url": l["url"], "email": l["email"], "subscribers": None, "where": l["where"], "angle": f"3D {l['niche_label']}",
               "category": l.get("category", ""), "key": l["key"]} for l in withmail]
    total = save_email_leads(emails) if emails else len(known)
    for k in checked:
        seen[k] = now
    save_json("seen.json", seen)
    names = {"aivideo": "AI video", "characters": "3D characters (game studios)", "vtuber": "VTubers", "product": "3D product", "minis": "miniatures"}
    summary = (f"Big AI video and 3D scout: {len(withmail)} new leads with an email, added to the sending list.\n"
               + "\n".join(f"• {names.get(k, k)}: {v}" for k, v in sorted(by.items(), key=lambda x: -x[1]))
               + f"\n{used} searches used. Total leads saved: {total}.")
    print(summary, flush=True)
    telegram(summary)


def format_3d(l):
    from portfolio_pages import page_for, url
    page, anchor = page_for(niche=l.get("niche"), kind="THREED", source=f"3d_{l.get('niche')}")
    link = url(os.getenv("PORTFOLIO_URL", "portfolio.iffystudio.site").split("//")[-1], page, anchor)
    return (f"[3D {l['niche_label']}] {l['name']} on {l['where']}\n{l['url']}\n"
            + (f"Their words: \"{l['snippet']}\"\n" if l.get("snippet") else "")
            + f"Contact: {niche3d.contact_line(l.get('contacts') or {}, l['url'])}\n\nMessage to send (email, DM or Discord):\n{niche3d.dm_text(l, link)}")


def main_3d(seen, now):
    leads, checked = run_3d(seen)
    if DRY:
        print("\n\n".join(format_3d(l) for l in leads))
        return len(leads)
    emails = [{"source": f"3d_{l['niche']}", "niche": l["niche"], "lang": "en", "channel": l["name"], "channel_id": l["host"],
               "url": l["url"], "email": l["email"], "subscribers": None, "where": l["where"], "angle": f"3D {l['niche_label']}", "category": l.get("category", ""),
               "key": l["key"]} for l in leads if l["email"]]
    if emails:
        save_email_leads(emails)
    for k in checked:
        seen[k] = now
    if leads:
        digest.add(f"3D and AI video leads: {len(leads)} brands to contact", "\n\n".join(format_3d(l) for l in leads))
        digest.bump(leads_3d=len(leads))
    return len(leads)


def main_chat(seen, now):
    """YouTube channels and Steam games with a Discord but no email, plus Minecraft servers from public server lists."""
    for l in CHAT_FOUND:
        if l["source"] == "youtube_chat":
            add_latest_video(l)
    servers, checked = chat_leads.server_leads(seen, _slot(len(chat_leads.SERVER_SITES) * 8, 1),
                                               lambda u: signals.get_bytes(u, 15, 900_000).decode("utf-8", "ignore"))
    allc = [l for l in CHAT_FOUND + servers if l.get("discord") or l.get("whatsapp")]
    leads = [l for l in allc if chat_leads.is_high_value(l)]
    print(f"chat leads: {len(allc)} with Discord or WhatsApp, {len(leads)} high value (sent to you)")
    if DRY:
        print(f"{len(leads)} chat leads (not printed in a dry run: the log is public)")
        return len(leads)
    emails = [{"source": "web_server", "niche": "minecraft", "lang": "en", "channel": l["name"], "channel_id": l.get("website") or l["url"],
               "url": l["url"], "email": l["email"], "subscribers": None, "angle": "Minecraft server on a public list", "key": l["key"]}
              for l in servers if l.get("email") and usable_email(l["email"])]
    if emails:
        save_email_leads(emails)
    for k in checked + [l["key"] for l in CHAT_FOUND if l.get("key")]:
        seen[k] = now
    # They did not post a need, so they are emailed when they list an email and never sent to your phone.
    digest.bump(chat_leads=len(leads))
    return len(leads)


def format_game_lead(l):
    link = os.getenv("PORTFOLIO_URL", "portfolio.iffystudio.site")
    if l["source"] == "kickstarter":
        stats = f"${l['pledged']:,} pledged of ${l['goal']:,}, {l['backers']} backers, " + ("a video on the page" if l["video"] else "no video on the page")
        msg = (f"Hey, congrats on the campaign for {l['game']}. My team and I make trailers, key art and 3D characters for indie games. "
               f"My work: {link}/steam.html. Is a trailer or new key art on your list before the campaign ends?")
        return (f"[Kickstarter] {l['game']} by {l['channel']}\n{stats}\n{l['url']}\n\nMessage to send on Kickstarter:\n{msg}")
    contact = " | ".join(x for x in (f"email {l['email']}" if l.get("email") else "", f"Discord {l['discord']}" if l.get("discord") else "",
                                    f"X @{l['twitter']}" if l.get("twitter") else "", l.get("youtube", "")) if x)
    stats = f"{l['visits']:,} visits, {l['playing']:,} playing now, " + ("plain icon" if l["weak_icon"] else "icon looks fine")
    msg = (f"Hey, saw {l['game']} on Roblox. My team and I do Roblox development (scripting, maps, new systems for updates) and make trailers, 3D characters and UGC items. "
           f"My work: {link}/games.html. Is any of that on your list for the next update?")
    return (f"[Roblox] {l['game']} ({l['creator_type'].lower()}: {l['channel']})\n{stats}\n{l['url']}\nOwner: {l['creator_url']}"
            + (f"\nContact: {contact}" if contact else "") + f"\n\nMessage to send:\n{msg}")


def run_game_sources(seen):
    """Kickstarter campaigns and busy Roblox games. Alerts for you to message, and an email lead when they published an email."""
    leads, checked = [], []
    k, kc = game_sources.kickstarter_leads(seen) if os.getenv("KICKSTARTER_DIRECT") == "1" else ([], [])
    r, rc = game_sources.roblox_game_leads(seen, _slot(len(game_sources.ROBLOX_QUERIES), 1), is_young=looks_like_child)
    leads = [l for l in k if l["need"] >= 3][:5] + [l for l in r if l["need"] >= 3][:5]
    return leads, kc + rc


def main_game_sources(seen, now):
    leads, checked = run_game_sources(seen)
    if DRY:
        print("\n\n".join(format_game_lead(l) for l in leads))
        return 0
    emails = [l for l in leads if l.get("email") and usable_email(l["email"])]
    if emails:
        save_email_leads(emails)
    for key in checked:
        seen[key] = now
    if leads:
        digest.add(f"Game leads: {len(leads)} Kickstarter campaigns and busy Roblox games to message", "\n\n".join(format_game_lead(l) for l in leads))
        digest.bump(game_leads=len(leads))
    return len(leads)


def job_note(lead):
    """Phone notification for a job post: what they need, tap to open the post."""
    try:
        import notify
        title = re.sub(r"\s*-\s*(Developer Forum|Reddit).*$", "", lead.get("title", "")).strip()
        notify.push("job", ("New job post: " + title)[:110], (lead.get("summary") or lead.get("snippet") or "")[:300],
                    url=lead.get("link"), tag="job-" + str(abs(hash(lead.get("link", ""))) % 10**8))
    except Exception as e:
        print(f"job notification skipped ({type(e).__name__})")


FAST_SEEN = os.getenv("FAST_SEEN", "fast_state/seen.json")   # posts the 20-minute quick scan already sent you


def main_fast():
    """The quick job-post scan (every 20 minutes, its own lane so sending never waits for it): free sources only, every
    fresh buyer post straight to Telegram. It saves nothing to the leads; the regular scan does that later without pinging
    you again about the same post."""
    seen = prune(load_json("seen.json", {}))   # its own memory (ROBLOX_SCOUT_STATE=fast_state)
    try:
        main_seen = json.load(open(os.getenv("MAIN_SEEN", "roblox_scout_state/seen.json")))
    except Exception:
        main_seen = {}
    now = datetime.now(timezone.utc).isoformat()
    leads, keys = run_hot({**main_seen, **seen})
    for i, lead in enumerate(leads, 1):
        text = "NEW JOB POST (found within minutes). Reply fast, the first good reply usually wins.\n\n" + format_post(i, lead)
        print(text) if DRY else (digest.urgent(text, kind="none"), job_note(lead))
    if not DRY:
        for k in keys:
            seen[k] = now
        save_json("seen.json", seen)
    print(f"quick scan done: {len(leads)} alerts")


def main_hot():
    seen = prune(load_json("seen.json", {}))
    now = datetime.now(timezone.utc).isoformat()
    leads, keys = run_hot(seen)
    try:
        already = json.load(open(FAST_SEEN))   # the quick scan pinged you about these already
    except Exception:
        already = {}
    for i, lead in enumerate(leads, 1):
        text = "FRESH BUYER POST. Reply fast, the first good reply usually wins.\n\n" + format_post(i, lead)
        if lead.get("key") in already:
            continue
        if DRY:
            print(text)
        elif has_chat(lead.get("contact")):
            digest.urgent(text, kind="none")   # they posted a need and you can chat with them: straight to your phone
            job_note(lead)
        else:
            digest.add("Buyer posts without a Discord or WhatsApp (reply on the post)", text)
            job_note(lead)
    if not DRY:
        fl = forum_email_leads(leads)
        if fl:
            save_email_leads(fl)
        for k in keys:
            seen[k] = now
        save_json("seen.json", seen)
        digest.bump(buyer_posts=len(leads), forum_emails=len(fl))
    print(f"hot scan done: {len(leads)} alerts")


def import_seed_batch(seen):
    """Externally vetted seed leads (seed_leads.json, decrypted by the workflow from
    seed_leads.json.enc — see SEED_LEADS.md) through the same gates as scout-found leads.
    No file = no-op. Counts-only report; never logs an address."""
    path = os.getenv("SEED_LEADS_FILE", "seed_leads.json")
    if DRY or not os.path.exists(path):
        return None
    try:
        import seed_intake
        import hq_state
        blocked_emails, blocked_domains = hq_state.blocked_sets(hq_state.load())
        batches = load_json("seed_batches.json", [])
        report = seed_intake.import_seed_leads(
            path, existing=load_json("email_leads.json", []), seen=seen,
            blocked_emails=blocked_emails, blocked_domains=blocked_domains,
            usable_email=usable_email, looks_like_child=looks_like_child,
            is_seller_channel=is_seller_channel, save_email_leads=save_email_leads,
            seen_batches=batches, is_skipped_country=__import__('countries').lead_excluded)
        if not report.get("error") and not report.get("already_imported"):
            import hashlib
            batches.append(hashlib.sha256(open(path, "rb").read()).hexdigest())
            save_json("seed_batches.json", batches[-50:])
        if not report.get("already_imported"):
            save_json("seed_last.json", {"at": datetime.now(timezone.utc).isoformat(),
                      "accepted": report.get("accepted", 0), "rejected": report.get("rejected", 0),
                      "reasons": report.get("reasons", {}), "error": report.get("error", ""),
                      "batch": report.get("batch", ""), "batch_id": report.get("batch_id", "")})   # dashboard Leads card reads this
        line = seed_intake.format_report(report)
        print(line, flush=True)
        if report.get("accepted") or report.get("error"):
            digest.add("Seed leads", line)
        return report
    except Exception as e:
        print(f"seed intake failed ({type(e).__name__}); scouting continues", flush=True)
        return None


def main():
    if "--seed-only" in ARGS:
        return import_seed_batch(prune(load_json("seen.json", {})))
    if "--fast" in ARGS:
        return main_fast()
    if "--hot" in ARGS:
        return main_hot()
    if "--big3d" in ARGS:
        return main_big3d(prune(load_json("seen.json", {})), datetime.now(timezone.utc).isoformat())
    if not SERPER_KEY and not YOUTUBE_KEY:
        sys.exit("SERPER_API_KEY is missing (and no YOUTUBE_API_KEY either)")
    do_posts = "--emails" not in ARGS and "--no-posts" not in ARGS
    do_emails = "--posts" not in ARGS and "--no-email-leads" not in ARGS
    seen = prune(load_json("seen.json", {}))
    import_seed_batch(seen)   # vetted external leads first, same gates as scout-found ones
    now = datetime.now(timezone.utc).isoformat()
    posts, email_leads, stopped, total = [], [], None, len(load_json("email_leads.json", []))
    global MAX_POST_QUERIES, WEB_MAX_QUERIES, YT_SERPER_QUERIES
    balance = serper_balance()
    print(f"Serper credits left: {balance if balance is not None else 'unknown'}", flush=True)
    if balance is not None and not DRY:
        save_json("serper_balance.json", {"balance": balance, "at": datetime.now(timezone.utc).isoformat()})
    if balance is not None and balance < 300:   # stretch what is left
        MAX_POST_QUERIES, WEB_MAX_QUERIES, YT_SERPER_QUERIES = min(MAX_POST_QUERIES, 10), min(WEB_MAX_QUERIES, 3), 2
    if balance is not None and balance < 40:
        do_posts = False
        WEB_MAX_QUERIES = YT_SERPER_QUERIES = 0

    if do_posts and SERPER_KEY:
        posts, checked, stopped = run_posts(seen)
        if posts:
            if not DRY:
                urgent_chat_leads([format_post(i, p) for i, p in enumerate(posts, 1) if has_chat(p.get("contact"))])
                fl = forum_email_leads(posts)
                if fl:
                    total = save_email_leads(fl)
                    digest.bump(forum_emails=len(fl))
                digest.add(f"{len(posts)} buyer posts (people hiring or needing help). Reply on the post or DM them",
                           "\n\n".join(format_post(i, lead) for i, lead in enumerate(posts, 1)))
                digest.bump(buyer_posts=len(posts))
            else:
                print("\n\n".join(format_post(i, lead) for i, lead in enumerate(posts, 1)))
        if not DRY:
            for k in checked:
                seen[k] = now
    if do_posts and SERPER_KEY and not stopped and (balance is None or balance >= 80) and os.getenv("NICHE3D", "1") != "0":
        try:
            print(f"3D leads: {main_3d(seen, now)}")
        except Exception as e:
            print(f"3d scout failed ({type(e).__name__})")
    dm = []
    if (do_posts or "--dm" in ARGS) and SERPER_KEY and not stopped and (balance is None or balance >= 60) and DM_PER_RUN:
        dm, checked = dm_leads(seen)
        if not DRY:
            for k in checked:
                seen[k] = now
            if dm:
                digest.add("DM leads", format_dm(dm))
                digest.bump(dm_leads=len(dm))
        else:
            print(format_dm(dm))
    if do_emails and not stopped:
        email_leads, checked = run_emails(seen)
        if not DRY:
            for k in checked:
                seen[k] = now
            total = save_email_leads(email_leads)
        if email_leads and not DRY:
            digest.add("Email leads", format_emails(email_leads, total))
            digest.bump(email_leads=len(email_leads))

    if do_emails and not stopped and os.getenv("CHAT_LEADS", "1") != "0":
        try:
            n_chat = main_chat(seen, now)
            print(f"Discord / WhatsApp leads: {n_chat}")
        except Exception as e:
            print(f"chat leads failed ({type(e).__name__})")
    if do_emails and not stopped and os.getenv("GAME_SOURCES", "1") != "0":
        try:
            n_game = main_game_sources(seen, now)
            print(f"Game leads (Kickstarter and Roblox games): {n_game}")
        except Exception as e:
            print(f"game sources failed ({type(e).__name__})")
    src = "YouTube API" if YOUTUBE_KEY else "Serper search (add YOUTUBE_API_KEY for more and better email leads)"
    summary = (f"Scout finished ({' + '.join(n.title() for n in NICHES)}).\nPost leads: {len(posts)}\nDM leads: {len(dm)}\nNew email leads: {len(email_leads)} "
               f"(total saved: {total})\nEmail source: {src}")
    if balance is not None:
        summary += f"\nSerper credits left: {balance}" + ("  (LOW: top up at serper.dev)" if balance < 300 else "")
    if stopped:
        summary += f"\n\n{stopped}"
    print(summary, flush=True)
    if not DRY:
        digest.add("Scout run", summary)
        if balance is not None:
            digest.note("Serper credits left", balance)
        if stopped:
            digest.urgent(stopped)
        elif balance is not None and balance < 300 and load_json("low_credit_warned.txt", "") != str(balance // 100):
            digest.urgent(f"Serper credits are low: {balance} left. Scouting is cutting back; top up at serper.dev to keep the hiring posts and web leads coming.")
            save_json("low_credit_warned.txt", str(balance // 100))
    if not DRY:
        save_json("seen.json", seen)
        with open("roblox_leads_today.json", "w") as f:  # posts are public pages, safe to keep as an artifact
            json.dump(posts, f, indent=2)


def selftest():
    def item(title, snippet, link, date="1 day ago"):
        return {"title": title, "snippet": snippet, "link": link, "date": date}
    good = [
        (item("[HIRING] Animator for anime fighting game", "Looking for an animator, paying 1500 robux per animation",
              "https://devforum.roblox.com/t/hiring-animator/123"), "ANIM"),
        (item("My roblox game has 0 players, how do I get players?", "Released my first game last week, need help",
              "https://www.reddit.com/r/robloxgamedev/comments/abc/x/"), "LAUNCH"),
        (item("Need a trailer for my Roblox game", "Looking for someone to make a game trailer, budget $50",
              "https://x.com/somedev/status/1"), "VIDEO"),
        (item("Looking for a video editor for my roblox channel", "Small youtuber, need help editing, paying per video",
              "https://www.reddit.com/r/NewTubers/comments/def/y/"), "YTER"),
    ]
    bad = [
        item("Roblox Animator Portfolio - Find and Hire Talent - Developer Forum",
             "Hi, I'm a roblox animator with 3 years of experience, looking for work. Paid commissions, DM me.",
             "https://devforum.roblox.com/t/animator-portfolio/5"),
        item("Roblox trailers and cinematics, cheap", "I make cinematic trailers for your roblox game, starting at $20",
             "https://x.com/seller/status/2"),
        item("Thumbnail and icon commissions", "Roblox GFX artist, need a thumbnail? Slots open, check out my work",
             "https://www.reddit.com/r/roblox/comments/s/y/"),
        item("[FH] Roblox video editor", "Looking for clients who need a video editor for roblox videos, paid",
             "https://www.reddit.com/r/forhire/comments/z/"),
        item("Need an animator? Hire me", "Roblox animator, open for commissions", "https://devforum.roblox.com/t/x/6"),
        item("[FOR HIRE] Roblox animator, commissions open", "My portfolio, looking for work, paid",
             "https://devforum.roblox.com/t/for-hire/1"),
        item("[CLOSED] Hiring animator", "looking for an animator, paid robux", "https://devforum.roblox.com/t/c/2"),
        item("How to animate in Roblox Studio tutorial", "learn animation", "https://youtube.com/watch?v=1"),
        item("Looking for an animator", "need an animator for my game paid", "https://reddit.com/r/Fortnite/x"),
    ]
    ok = True
    for it, want in good:
        s, k = rule_score(it, "ANIM")
        print(f"good  score={s:2} type={k} want={want}  {it['title']}")
        ok &= s >= MIN_SCORE and k == want
    for it in bad:
        s, k = rule_score(it, "ANIM")
        print(f"bad   score={s:2} type={k}  {it['title']}")
        ok &= s < MIN_SCORE
    assert find_emails("Business: cool.dev [at] gmail.com or noreply@youtube.com") == ["cool.dev@gmail.com"]
    assert find_emails("contact me: Ben.Edits@Outlook.com.") == ["ben.edits@outlook.com"]
    assert looks_like_child("hi im 12 and i play roblox") and looks_like_child("My mom runs this channel")
    assert not looks_like_child("I post roblox videos 3 times a week. Business: a@gmail.com")
    assert parse_subs("Roblox stuff. 12.4K subscribers. 230 videos") == 12400
    assert parse_subs("1,250 subscribers") == 1250
    assert is_seller_channel("Roblox thumbnail designer, DM for prices. Business: x@gmail.com")
    assert niche_of({"title": "Looking for a trailer for my minecraft server", "link": "https://x.com/a"}) == "minecraft"
    assert niche_of({"title": "Hiring", "link": "https://www.spigotmc.org/threads/x"}) == "minecraft"
    s_, k_ = rule_score(item("[Hiring] Minecraft server trailer", "Need a 30 second trailer for our SMP, budget $80",
                             "https://www.reddit.com/r/forhire/comments/mc/"), "VIDEO")
    assert s_ >= MIN_SCORE and k_ == "VIDEO", (s_, k_)
    s_, k_ = rule_score(item("My minecraft server has no players", "How do I grow my server? Launched last week",
                             "https://www.reddit.com/r/admincraft/comments/q/"), "LAUNCH")
    assert s_ >= MIN_SCORE and k_ == "LAUNCH", (s_, k_)
    assert "Server owner" in angle_for("Our SMP server, join now", "minecraft")
    assert "Server owner" not in angle_for("Minecraft SMP videos weekly", "minecraft")
    assert CONTACT_CUE.search("Business inquiries: x@gmail.com") and not CONTACT_CUE.search("i love roblox x@gmail.com")
    assert guess_lang("Capt'ain qui navigue sur ce Monde cubique ! Minecraft Guides pour les abonnés") == "fr"
    assert guess_lang("Minecraft guides, updates and memes. Road to 1K") == "en"
    assert guess_lang("Rumo aos 1k yt:mascote_YT. Sem intimidade!! #humor #roblox #edit") == "pt"
    assert guess_lang("Rumbo a los 1000 suscriptores, roblox") == "es"
    assert "Salut" in dm_opener("fr", "minecraft", "stream") and "streames" in dm_opener("fr", "minecraft", "stream")
    assert not usable_email("email us") and not usable_email("ads@invenglobal.com", "www.invenglobal.com")
    assert not usable_email("hi@marclou.com", "trustmrr.com") and usable_email("hello@bloxforge.com", "bloxforge.com")
    assert usable_email("tom.biz@gmail.com", "linktr.ee") and not usable_email("press@studio.com", "studio.com")
    assert ARTICLE.search("/en/news/release/001687.html") and ARTICLE_TITLE.search("Why Has Roblox Become the Hub for UGC?")
    assert not ARTICLE_TITLE.search("Blox Forge Studio | Roblox game studio")
    em, _ = page_emails('<a href="mailto:hello@bloxstudio.com">mail</a> or legal@bloxstudio.com, team at studio')
    assert em == ["hello@bloxstudio.com", "legal@bloxstudio.com"], em
    assert best_email(["legal@bloxstudio.com", "dev@gmail.com", "hello@bloxstudio.com"], "www.bloxstudio.com") == "hello@bloxstudio.com"
    assert best_email(["support@x.com"], "x.com") == "support@x.com"
    assert not is_seller_channel("I upload roblox obby videos every week! Business: x@gmail.com")
    ok &= rule_score(item("[Hiring] Roblox animator", "Need 10 combat animations, budget $100",
                          "https://www.reddit.com/r/forhire/comments/q/"), "ANIM")[0] >= MIN_SCORE
    assert "Game or mod dev" in angle_for("Roblox devlog: making a roblox game")
    assert clean_reply("Hey - I can help—fast") == "Hey, I can help, fast"
    print("selftest", "passed" if ok else "FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    selftest() if "--selftest" in ARGS else main()
