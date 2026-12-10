"""Leads you can message on Discord (or WhatsApp): YouTube channels and Steam games that list a Discord but no email,
and Minecraft servers from public server lists (nearly every listing shows a Discord invite and the live player count).

Nothing here sends a message. Each lead becomes an instant Telegram alert with a message written for that person.
"""
import re
import urllib.parse

import signals

DISCORD = re.compile(r"(?:https?://)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/([A-Za-z0-9-]{2,32})", re.I)
PORTFOLIO = "portfolio.iffystudio.site"
PAGE = {"roblox": "games.html", "minecraft": "minecraft.html", "unreal": "steam.html"}


HV_MIN_PLAYERS = 50    # a server this busy earns from ranks and can pay for a trailer, builds and branding


def is_high_value(l):
    """Only leads worth a personal DM: buyers of trailers, 3D, builds and dev work, not thumbnail jobs."""
    src = l.get("source", "")
    if src == "mc_server_list":
        return l.get("players", 0) >= HV_MIN_PLAYERS
    if src == "steam_chat":
        return True
    if src == "youtube_chat":
        return l.get("niche") in ("unreal", "vtuber")   # indie devs (capsule, trailer, 3D) and VTubers (3D model)
    return False


def discord_in(text):
    m = DISCORD.search(text or "")
    return m.group(1) if m else ""


# ----------------------------------------------------------------------------- Minecraft server lists
# Each site: list page pattern, a regex for server detail links, and how to make the detail URL absolute.
SERVER_SITES = [
    ("minecraftservers.org", "https://minecraftservers.org/index/{page}", r'href="(/server/\d+)"'),
    ("minecraft-server-list.com", "https://minecraft-server-list.com/page/{page}/", r'href="(/server/\d+/?)"'),
    ("minecraft-mp.com", "https://minecraft-mp.com/servers/list/{page}/", r'href="(/server-s\d+)"'),
    ("topg.org", "https://topg.org/minecraft-servers/page/{page}", r'href="((?:https://topg\.org)?/minecraft-servers/server-\d+)"'),
]
PLAYERS = [re.compile(p, re.I) for p in (r"(\d{1,6})\s*/\s*\d{1,6}\s*(?:players|online)", r"players?\s*(?:online)?\s*[:\-]?\s*(\d{1,6})\s*/",
                                          r"(\d{1,6})\s+players?\s+online", r"online\s*players?\s*[:\-]?\s*(\d{1,6})")]


def parse_server_page(html, url, site):
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html or "", flags=re.S | re.I)
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
    name = ""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S | re.I) or re.search(r"<title>(.*?)</title>", text, re.S | re.I)
    if m:
        name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip()
        name = re.split(r"\s+[|\-–]\s+", name)[0][:60]
    players = 0
    for rx in PLAYERS:
        m = rx.search(plain)
        if m:
            players = int(m.group(1))
            break
    web = ""
    for href in re.findall(r'href="(https?://[^"]+)"', html or ""):
        h = urllib.parse.urlparse(href).netloc.lower()
        if site not in h and not any(x in h for x in ("discord", "google", "facebook", "twitter", "x.com", "youtube", "instagram",
                                                       "tiktok", "minecraft.net", "mojang", "cloudflare", "patreon", "paypal", "store.")):
            web = href
            break
    c = signals.extract_contacts(plain)
    disc = discord_in(html)
    ip = (re.search(r"\b((?:play|mc|join|hub)\.[a-z0-9\-]+\.[a-z]{2,})\b", plain, re.I) or [None, ""])[1]
    return {"source": "mc_server_list", "niche": "minecraft", "site": site, "name": name or ip or url, "url": url, "players": players,
            "discord": disc, "whatsapp": c.get("whatsapp", ""), "email": c.get("email", ""), "website": web, "ip": ip,
            "snippet": plain[:220]}


def server_leads(seen, rotate, fetch, max_servers=16, min_players=10):
    """Reads a page of one or two server lists per run (rotating sites and pages), then each server's page."""
    leads, checked, blocked = [], [], []
    for k in range(2):
        site, list_url, rx = SERVER_SITES[(rotate + k) % len(SERVER_SITES)]
        page = 1 + (rotate // len(SERVER_SITES)) % 8
        try:
            html = fetch(list_url.format(page=page))
        except Exception as e:
            blocked.append(f"{site} ({getattr(e, 'code', type(e).__name__)})")
            continue
        links = []
        for href in re.findall(rx, html):
            full = href if href.startswith("http") else f"https://{site}{href}"
            if full not in links:
                links.append(full)
        if not links:
            blocked.append(f"{site} (no server links found, the page layout may have changed)")
        for url in links:
            key = f"mcs:{url}"
            if key in seen or len(checked) >= max_servers * 2:
                continue
            checked.append(key)
            try:
                lead = parse_server_page(fetch(url), url, site)
            except Exception:
                continue
            if lead["players"] >= min_players and (lead["discord"] or lead["email"] or lead["whatsapp"]):
                lead["key"] = key
                leads.append(lead)
            if len(leads) >= max_servers:
                break
    leads.sort(key=lambda l: -l["players"])
    print(f"server lists: {len(checked)} servers read, {len(leads)} active with a Discord or email" + (f"; blocked: {', '.join(blocked)}" if blocked else ""))
    return leads, checked


# ----------------------------------------------------------------------------- messages
def message(l):
    from portfolio_pages import page_for, url
    link = url(PORTFOLIO, *page_for(niche=l.get("niche") or "roblox", source=l.get("source")))
    src = l.get("source", "")
    if src == "mc_server_list":
        busy = f" with {l['players']} players on" if l.get("players") else ""
        return (f"Hey, saw {l['name']} on {l['site']}{busy}. My team and I do server development and launch packages: "
                f"custom plugins and setup, spawn and hub builds and maps, a cinematic trailer, and the logo and banner set. My work: {link}. "
                f"Are you planning anything for your next season or update?")
    if src == "steam_chat":
        gap = " I noticed the store page doesn't have a trailer yet." if l.get("movies") == 0 else ""
        return (f"Hey, saw {l['game']} on Steam.{gap} My team and I make Steam capsule and key art, trailers and 3D characters for indie games. "
                f"My work: {PORTFOLIO}/steam.html. Is a trailer or capsule art on your list before launch?")
    niche = l.get("niche", "roblox")
    title = f" \"{l['latest_title']}\"" if l.get("latest_title") else ""
    what = {"unreal": "Steam capsule art, trailers and 3D characters for indie games",
            "vtuber": "3D VTuber models, rigged for VSeeFace and VTube Studio, plus emotes",
            "minecraft": "Minecraft thumbnails, edits and server trailers",
            "roblox": "Roblox thumbnails, edits and animations",
            "fortnite": "Fortnite thumbnails and edits", "valorant": "Valorant thumbnails and edits"}.get(niche, "thumbnails and edits")
    return (f"Hey {l.get('channel', '')}, found your channel through{title or ' your latest upload'}. My team and I make {what}. "
            f"My work: {link}. Is that something you'd want help with?")


def alert_text(l):
    where = {"mc_server_list": f"Minecraft server on {l.get('site')}", "steam_chat": "Steam game", "youtube_chat": "YouTube channel"}.get(l.get("source"), "lead")
    head = l.get("name") or l.get("game") or l.get("channel") or ""
    lines = [f"[{where}] {head}", l.get("url", "")]
    stats = []
    if l.get("players"):
        stats.append(f"{l['players']} players online")
    if l.get("subscribers"):
        stats.append(f"{l['subscribers']:,} subscribers")
    if l.get("ip"):
        stats.append(f"IP {l['ip']}")
    if l.get("movies") == 0:
        stats.append("no trailer on Steam")
    if stats:
        lines.append(", ".join(stats))
    contact = []
    if l.get("discord"):
        contact.append(f"Discord https://discord.gg/{l['discord']}")
    if l.get("whatsapp"):
        contact.append(f"WhatsApp {l['whatsapp']}")
    if l.get("email"):
        contact.append(f"email {l['email']}")
    if l.get("website"):
        contact.append(f"site {l['website']}")
    lines.append("Contact: " + " | ".join(contact))
    if l.get("snippet"):
        lines.append(f"Their words: \"{l['snippet'][:200]}\"")
    lines += ["", "Message to send (join their Discord, then DM the owner or use their ticket or partner channel):", message(l)]
    return "\n".join(x for x in lines if x is not None)
