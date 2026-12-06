"""Two more places to find people who can pay and have a visible gap.

  Kickstarter   live video game campaigns: money raised, a goal, a creator to message, and whether the page has a video.
  Roblox games  games with lots of visits that are being played now, owned by a group where possible, with a weak icon.

Parsing is separate from fetching so it can be tested without a network. Every fetch is allowed to fail: the scout just
logs it and carries on. Only public pages and APIs are read.
"""
import json
import re
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone

import signals

KS_URL = ("https://www.kickstarter.com/discover/advanced?google_chrome_workaround&woe_id=0&sort=newest"
          "&category_id=35&state=live&seed=1&page={page}&format=json")
ROBLOX_QUERIES = ["simulator", "tycoon", "obby", "horror", "rpg", "anime", "tower defense", "survival", "roleplay",
                  "fighting", "racing", "shooter", "adventure", "story", "sandbox"]


def get_json(url, limit=900_000):
    return json.loads(signals.get_bytes(url, 20, limit).decode("utf-8", "ignore") or "{}")


# ----------------------------------------------------------------------------- Kickstarter
def kickstarter_lead(p):
    """A lead from one Kickstarter project dict, or None."""
    if not isinstance(p, dict) or p.get("state") not in (None, "live"):
        return None
    name = (p.get("name") or "").strip()
    url = ((p.get("urls") or {}).get("web") or {}).get("project", "")
    if not name or not url:
        return None
    pledged = float(p.get("usd_pledged") or p.get("pledged") or 0)
    goal = float(p.get("goal") or 0)
    backers = int(p.get("backers_count") or 0)
    if pledged < 500 and goal < 5000:
        return None                       # no sign of a budget yet
    text = f"{name} {p.get('blurb') or ''}".lower()
    if re.search(r"\b(board|card|tabletop|dice|miniature|rpg book|zine|comic|tcg)\b", text):
        return None                       # video games only
    has_video = bool(p.get("video"))
    need = (3 if not has_video else 0) + (1 if backers < 100 else 0) + (2 if "unreal" in text else 0) + (1 if pledged >= 5000 else 0)
    creator = p.get("creator") or {}
    return {"source": "kickstarter", "niche": "unreal", "lang": "en", "channel": creator.get("name", ""), "game": name,
            "channel_id": str(p.get("id", "")), "url": url, "email": "", "subscribers": None, "pledged": round(pledged),
            "goal": round(goal), "backers": backers, "video": has_video, "need": need, "key": f"ks:{p.get('id')}",
            "angle": ("Live Kickstarter with no video" if not has_video else "Live Kickstarter: trailer, key art or 3D characters"),
            "blurb": (p.get("blurb") or "")[:200]}


def kickstarter_leads(seen, page=1):
    try:
        data = get_json(KS_URL.format(page=page))
    except Exception as e:
        print(f"kickstarter failed ({getattr(e, 'code', type(e).__name__)})")
        return [], []
    leads, checked = [], []
    for p in data.get("projects", []):
        key = f"ks:{p.get('id')}"
        if key in seen:
            continue
        checked.append(key)
        lead = kickstarter_lead(p)
        if lead:
            leads.append(lead)
    leads.sort(key=lambda l: -l["need"])
    print(f"kickstarter: {len(checked)} new campaigns, {len(leads)} with a budget, {sum(1 for l in leads if not l['video'])} without a video")
    return leads, checked


# ----------------------------------------------------------------------------- Roblox games
def walk_universe_ids(obj, out=None):
    """Collects universe ids from any search response shape (the API has changed shape before)."""
    out = [] if out is None else out
    if isinstance(obj, dict):
        uid = obj.get("universeId")
        if isinstance(uid, int) and uid not in out:
            out.append(uid)
        for v in obj.values():
            walk_universe_ids(v, out)
    elif isinstance(obj, list):
        for v in obj:
            walk_universe_ids(v, out)
    return out


def roblox_game_lead(g, punch=None, is_young=lambda text: False, now=None):
    """A lead from one games.roblox.com/v1/games item, or None."""
    now = now or datetime.now(timezone.utc)
    creator = g.get("creator") or {}
    if creator.get("id") == 1 or (creator.get("name") or "").lower() in ("roblox",):
        return None
    visits, playing = int(g.get("visits") or 0), int(g.get("playing") or 0)
    if visits < 1_000_000 or playing < 20:
        return None
    try:
        updated = datetime.fromisoformat((g.get("updated") or "").replace("Z", "+00:00"))
        if now - updated > timedelta(days=120):
            return None                   # an abandoned game is not a buyer
    except Exception:
        pass
    desc = g.get("description") or ""
    name = g.get("name") or ""
    if is_young(f"{name} {desc} {creator.get('name', '')}"):
        return None
    contacts = signals.extract_contacts(desc)
    weak = punch is not None and punch < 0.65
    group = creator.get("type") == "Group"
    need = (3 if weak else 0) + (2 if group else 0) + (1 if playing >= 500 else 0) + (1 if len(desc.strip()) < 40 else 0) + (2 if contacts.get("email") else 0)
    place = g.get("rootPlaceId")
    return {"source": "roblox_game", "niche": "roblox", "lang": "en", "channel": creator.get("name", ""), "game": name,
            "channel_id": str(g.get("id", "")), "url": f"https://www.roblox.com/games/{place}/" if place else "",
            "creator_type": creator.get("type", ""), "creator_id": creator.get("id"),
            "creator_url": (f"https://www.roblox.com/groups/{creator.get('id')}" if group else f"https://www.roblox.com/users/{creator.get('id')}/profile"),
            "email": contacts.get("email", ""), "discord": contacts.get("discord", ""), "twitter": contacts.get("twitter", ""),
            "youtube": contacts.get("youtube", ""), "subscribers": None, "visits": visits, "playing": playing,
            "icon_punch": punch, "weak_icon": weak, "need": need, "key": f"rbx:{g.get('id')}",
            "angle": ("Popular Roblox game with a plain icon" if weak else "Popular Roblox game: icon, trailer or characters")}


def roblox_game_leads(seen, rotate, is_young=lambda t: False, fetch_punch=True):
    query = ROBLOX_QUERIES[rotate % len(ROBLOX_QUERIES)]
    try:
        search = get_json("https://apis.roblox.com/search-api/omni-search?" + urllib.parse.urlencode(
            {"searchQuery": query, "pageToken": "", "sessionId": str(uuid.uuid4()), "pageType": "all"}))
        ids = [i for i in walk_universe_ids(search) if f"rbx:{i}" not in seen][:50]
    except Exception as e:
        print(f"roblox search failed ({getattr(e, 'code', type(e).__name__)})")
        return [], []
    if not ids:
        print(f"roblox games ({query}): none new")
        return [], []
    try:
        details = get_json("https://games.roblox.com/v1/games?universeIds=" + ",".join(map(str, ids))).get("data", [])
    except Exception as e:
        print(f"roblox details failed ({getattr(e, 'code', type(e).__name__)})")
        return [], []
    icons = {}
    if fetch_punch:
        try:
            for it in get_json("https://thumbnails.roblox.com/v1/games/icons?" + urllib.parse.urlencode(
                    {"universeIds": ",".join(map(str, ids)), "returnPolicy": "PlaceHolder", "size": "256x256", "format": "Png", "isCircular": "false"})).get("data", []):
                icons[it.get("targetId")] = it.get("imageUrl")
        except Exception as e:
            print(f"roblox icons failed ({type(e).__name__})")
    leads, checked = [], [f"rbx:{i}" for i in ids]
    for g in details:
        punch = None
        url = icons.get(g.get("id"))
        if url:
            try:
                punch = signals.thumb_punch(signals.get_bytes(url, 12))
            except Exception:
                punch = None
        lead = roblox_game_lead(g, punch, is_young)
        if lead:
            leads.append(lead)
    leads.sort(key=lambda l: -l["need"])
    print(f"roblox games ({query}): {len(ids)} looked at, {len(leads)} popular and active, {sum(1 for l in leads if l['weak_icon'])} with a plain icon")
    return leads, checked
