"""Need signals for the scout: who actually looks like they need help, and where to reach people who post in forums.

  thumbnails   a plain, low-punch thumbnail on the latest videos (saturation, contrast, edge detail)
  activity     uploads in the last 30 days (a creator who keeps posting is committed, so more likely to pay)
  forum        contact details a forum poster published themselves: a Discourse profile (DevForum), the post text,
               an email, a Discord name, a Twitter/X or YouTube link, or a direct message link (Reddit)

Only details the person put in public (their profile or their own post) are used. Pure functions where possible so
they can be tested without a network.
"""
import io
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36"}


# ----------------------------------------------------------------------------- thumbnails
def thumb_punch(jpeg):
    """0 to 1. Low means a plain frame (grey, flat, little detail); high means a designed, punchy thumbnail."""
    from PIL import Image, ImageFilter, ImageStat
    im = Image.open(io.BytesIO(jpeg)).convert("RGB").resize((320, 180))
    sat = ImageStat.Stat(im.convert("HSV").split()[1]).mean[0] / 255
    grey = im.convert("L")
    contrast = ImageStat.Stat(grey).stddev[0] / 255
    edge = ImageStat.Stat(grey.filter(ImageFilter.FIND_EDGES)).mean[0] / 255
    return round(0.5 * min(1, sat / 0.5) + 0.3 * min(1, contrast / 0.28) + 0.2 * min(1, edge / 0.12), 3)


def thumbs_weak(punches, cutoff=0.65):
    """Weak only when most of the latest thumbnails are plain, so one odd frame does not decide it."""
    if len(punches) < 2:
        return False
    return sum(1 for p in punches if p < cutoff) * 2 > len(punches)


def get_bytes(url, timeout=12, limit=400_000):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit)


# ----------------------------------------------------------------------------- activity
def uploads_in(dates, days=30, now=None):
    now = now or datetime.now(timezone.utc)
    n = 0
    for d in dates:
        try:
            t = datetime.fromisoformat(d.replace("Z", "+00:00"))
        except Exception:
            continue
        if now - t <= timedelta(days=days):
            n += 1
    return n


def need_score(lead):
    """Higher means more likely to want and use help. Used to order leads inside the same size tier."""
    s = 0
    if lead.get("thumb_weak"):
        s += 3
    n = lead.get("uploads_30d")
    if isinstance(n, int):
        s += 2 if n >= 5 else (1 if n >= 3 else 0)
    subs, avg = lead.get("subscribers"), lead.get("avg_views")
    if isinstance(subs, int) and isinstance(avg, int) and subs >= 200 and avg < subs * 0.15:
        s += 1  # most of their own subscribers are not clicking
    return s


def add_signals(lead, playlist_items, fetch=get_bytes):
    """playlist_items: the channel's recent uploads from playlistItems (snippet + contentDetails)."""
    dates = [(i.get("contentDetails", {}).get("videoPublishedAt") or i.get("snippet", {}).get("publishedAt") or "")
             for i in playlist_items]
    lead["uploads_30d"] = uploads_in([d for d in dates if d])
    punches = []
    for i in playlist_items[:3]:
        thumbs = i.get("snippet", {}).get("thumbnails", {})
        vid = i.get("contentDetails", {}).get("videoId")
        url = (thumbs.get("medium") or thumbs.get("high") or {}).get("url") or (f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg" if vid else "")
        if not url:
            continue
        try:
            punches.append(thumb_punch(fetch(url)))
        except Exception:
            continue
    if punches:
        lead["thumb_punch"] = round(sum(punches) / len(punches), 2)
        lead["thumb_weak"] = thumbs_weak(punches)
    lead["need"] = need_score(lead)
    lead["sig"] = 1
    return lead


# ----------------------------------------------------------------------------- forum contacts
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+(?:@|\s?\[at\]\s?|\s?\(at\)\s?)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
DISCORD = re.compile(r"(?:discord(?:\s*(?:tag|user(?:name)?|id|handle))?\s*(?:is|:|-|=)?\s*)(@?[A-Za-z0-9_.]{2,32}(?:#\d{4})?)", re.I)
DISCORD_BAD = {"me", "dm", "server", "link", "here", "is", "or", "if", "and", "the", "my", "to", "for", "com", "gg"}
TWITTER = re.compile(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]{2,15})\b", re.I)
YOUTUBE = re.compile(r"youtube\.com/((?:@|channel/|c/)[A-Za-z0-9_.\-]+)", re.I)
BAD_MAIL = re.compile(r"noreply|no-reply|example\.|support@|privacy@|abuse@|@roblox|@reddit|\.png$|\.jpg$", re.I)


def extract_contacts(text):
    """Contact details written in the text itself."""
    text = text or ""
    out = {}
    emails = []
    for m in EMAIL.findall(text):
        e = re.sub(r"\s?[\[(]at[\])]\s?", "@", m, flags=re.I).strip(".,;:()[]<>").lower()
        if "@" in e and not BAD_MAIL.search(e) and e not in emails:
            emails.append(e)
    if emails:
        out["email"] = emails[0]
        if emails[1:]:
            out["other_emails"] = emails[1:]
    for m in DISCORD.findall(text):
        h = m.strip(".")
        if h.lower().lstrip("@") not in DISCORD_BAD and not h.lower().startswith(("http", "discord")):
            out["discord"] = h
            break
    m = re.search(r"(?:wa\.me/|api\.whatsapp\.com/send\?phone=|whats\s?app\s*(?:me|us|number|no\.?)?\s*[:\-]?\s*)(\+?\d[\d\s\-]{7,16}\d)", text, re.I)
    if m:
        out["whatsapp"] = re.sub(r"[\s\-]", "", m.group(1))
    m = TWITTER.search(text)
    if m and m.group(1).lower() not in ("share", "intent", "home", "search", "i"):
        out["twitter"] = m.group(1)
    m = YOUTUBE.search(text)
    if m:
        out["youtube"] = "https://www.youtube.com/" + m.group(1)
    return out


def parse_discourse_profile(data):
    """DevForum (Discourse) /u/{name}.json: the bio the person wrote, their website and location."""
    u = (data or {}).get("user", {})
    text = " ".join(str(u.get(k) or "") for k in ("bio_raw", "website", "location"))
    contacts = extract_contacts(text)
    if u.get("website") and "website" not in contacts:
        contacts["website"] = u["website"]
    if u.get("username"):
        contacts["profile"] = u["username"]
    return contacts


def post_author(link):
    """(kind, username) from a post link when it can be told from the URL."""
    p = urllib.parse.urlparse(link)
    host = p.netloc.lower().replace("www.", "")
    if host.endswith("reddit.com"):
        return "reddit", ""
    if host == "devforum.roblox.com":
        return "devforum", ""
    return host, ""


def forum_contact(link, fetch_text=None):
    """Looks for how to reach the person who wrote a forum post. fetch_text(url) -> str (JSON or HTML)."""
    fetch_text = fetch_text or (lambda u: get_bytes(u, 15, 600_000).decode("utf-8", "ignore"))
    kind, _ = post_author(link)
    contacts = {}
    try:
        if kind == "devforum":
            topic = json.loads(fetch_text(link.split("?")[0].rstrip("/") + ".json"))
            posts = topic.get("post_stream", {}).get("posts", [])
            first = posts[0] if posts else {}
            user = first.get("username", "")
            body = re.sub(r"<[^>]+>", " ", first.get("cooked", ""))
            contacts.update(extract_contacts(body))
            if user:
                contacts["profile"] = user
                contacts["dm_link"] = f"https://devforum.roblox.com/new-message?username={urllib.parse.quote(user)}"
                prof = parse_discourse_profile(json.loads(fetch_text(f"https://devforum.roblox.com/u/{urllib.parse.quote(user)}.json")))
                for k, v in prof.items():
                    contacts.setdefault(k, v)
        elif kind == "reddit":
            data = json.loads(fetch_text(link.split("?")[0].rstrip("/") + ".json"))
            post = data[0]["data"]["children"][0]["data"]
            user = post.get("author", "")
            contacts.update(extract_contacts(post.get("selftext", "")))
            if user and user not in ("[deleted]", "AutoModerator"):
                contacts["profile"] = user
                contacts["dm_link"] = f"https://www.reddit.com/message/compose/?to={urllib.parse.quote(user)}"
        else:
            html = fetch_text(link)
            contacts.update(extract_contacts(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S | re.I)))
    except Exception as e:
        contacts["error"] = type(e).__name__
    return contacts


def contact_line(c):
    parts = []
    if c.get("email"):
        parts.append(f"email {c['email']}")
    if c.get("discord"):
        parts.append(f"Discord {c['discord']}")
    if c.get("twitter"):
        parts.append(f"X @{c['twitter']}")
    if c.get("youtube"):
        parts.append(c["youtube"])
    if c.get("whatsapp"):
        parts.append(f"WhatsApp {c['whatsapp']}")
    if c.get("dm_link"):
        parts.append(f"message: {c['dm_link']}")
    return "Contact: " + " | ".join(parts) if parts else ""
