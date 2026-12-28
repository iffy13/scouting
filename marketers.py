#!/usr/bin/env python3
"""Digital-marketer line: find course sellers (mostly abroad), audit how a buyer gets from their profile to paying, and
email them as a real buyer who wants the course. The audit and the follow-up messages are ready in the dashboard
(Marketers tab) before the first email goes out; they are never in the first email.

  python marketers.py --all          # read replies and bounces, scout more if the pool is low, send today's share
  python marketers.py --scout 40     # find and audit up to 40 new sellers
  python marketers.py --send         # send today's share now
  python marketers.py --watch        # read replies and bounces only
  python marketers.py --reply <id>   # send a reply you picked in the dashboard (text kept encrypted in HQ_STATE)

Sends from this line's mailbox (MARKETERS_BOX, default the admin@ login), as its plain Gmail address.
admin@ is fully unreserved: studio sending may use it too, so both tracks share one daily budget for
the mailbox (mailbox_ledger.py) -- buyer emails sent today shrink studio room and vice versa. This
line still never sends from the other studio mailboxes.

Daily limit: MK_START (15) on the first day, MK_STEP (7) more each day, up to MK_MAX. It slows down by itself on
bounces: 2 bounces in a day stop that day, and a bounce rate over 12% across the last 40 (last 7 days) holds sending until it clears.
State lives in marketers_state/ (its own cache). Emails never appear in logs (masked).
"""
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

STATE = os.getenv("MK_STATE_DIR", "marketers_state")
START = int(os.getenv("MK_START", "15"))
STEP = int(os.getenv("MK_STEP", "7"))
MAX = int(os.getenv("MK_MAX", "80"))
HOURS = [int(x) for x in os.getenv("MK_HOURS", "13,22").split(",")]   # UTC: morning in the US, afternoon in the UK
FOLLOWUP_DAYS = 4
GAP = (float(os.getenv("MK_GAP_MIN", "150")), float(os.getenv("MK_GAP_MAX", "420")))
BOX = os.getenv("MARKETERS_BOX", "admin").strip().lower()
ME = os.getenv("MK_NAME") or (os.getenv("SENDER_NAME") or "Samuel").split()[0]
SERPER_KEY = os.getenv("SERPER_API_KEY", "")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
DRY = os.getenv("MK_DRY") == "1"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36"
STORE_HOSTS = ("stan.store", "gumroad.com", "payhip.com", "kajabi.com", "mykajabi.com", "teachable.com", "thinkific.com",
               "podia.com", "systeme.io", "beacons.ai", "linktr.ee", "selar.co", "selar.com", "koji.to", "hotmart.com",
               "skool.com", "lemonsqueezy.com", "samcart.com", "thrivecart.com", "clickfunnels.com", "myshopify.com",
               "carrd.co", "start.page", "taplink.cc", "linkin.bio", "bio.site", "lnk.bio")
LINK_PAGES = ("linktr.ee", "beacons.ai", "koji.to", "carrd.co", "start.page", "taplink.cc", "linkin.bio", "bio.site", "lnk.bio")
NICHE = ("digital marketing", "digital products", "faceless", "resell rights", "mrr", "plr", "instagram growth",
         "tiktok growth", "social media marketing", "affiliate marketing", "email marketing", "content creat", "ugc",
         "pinterest marketing", "online business", "marketing course", "sell digital", "passive income")
LOW_PAY = re.compile(r"₦|\bngn\b|₹|\binr\b|\bpkr\b|\brs\.?\s?\d|\bbdt\b|\b(nigeria|naija|lagos|abuja|ghana|accra|kenya|nairobi|"
                     r"india|indian|pakistan|lahore|karachi|bangladesh|dhaka|philippines|pinoy|manila|indonesia|jakarta|"
                     r"egypt|cairo|vietnam|nepal|sri lanka)\b|[ऀ-ॿ؀-ۿ]", re.I)
SKIP_LANG = re.compile(r"\b(deutsch|österreich|kurs kaufen|jetzt kaufen|impressum)\b|[가-힯]", re.I)
SKIP_TLD = (".de", ".at", ".kr") + __import__("countries").TLDS
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
TAG_RE = re.compile(r"<script.*?</script>|<style.*?</style>|<[^>]+>", re.S | re.I)

# Google searches that surface sellers with a contact address in their bio or store. Rotated a few per run.
# (The Serper plan refuses searches for "@gmail.com" with the @, so the address is searched as a plain word.)
QUERIES = [
    'site:stan.store "digital marketing" gmail', 'site:stan.store "digital products" gmail',
    'site:stan.store "course" gmail marketing', 'site:stan.store "faceless" gmail',
    'site:stan.store "resell rights" gmail', 'site:stan.store "instagram" "course" gmail',
    'site:stan.store "tiktok" "course" gmail', 'site:stan.store "affiliate marketing" gmail',
    'site:stan.store "email marketing" gmail', 'site:stan.store "ugc" "course" gmail',
    'site:stan.store "digital marketing" outlook OR yahoo OR icloud',
    'site:beacons.ai "digital marketing" gmail', 'site:beacons.ai "digital products" course gmail',
    'site:linktr.ee "digital marketing" course gmail', 'site:linktr.ee "digital products" gmail',
    'site:tiktok.com "digital marketing" gmail', 'site:tiktok.com "digital products" gmail course',
    'site:tiktok.com "faceless marketing" gmail', 'site:instagram.com "digital marketing" course gmail',
    'site:instagram.com "digital products" gmail course', 'site:gumroad.com "marketing" course gmail',
    'site:payhip.com "marketing" course gmail', 'site:mykajabi.com "marketing" course gmail',
    'site:thinkific.com "marketing" course gmail', 'site:teachable.com "marketing" course gmail',
    'site:podia.com "marketing" course gmail', 'site:systeme.io "marketing" course gmail',
    '"digital marketing course" "business inquiries" gmail',
    '"faceless digital marketing" course gmail', '"master resell rights" course gmail',
]
COUNTRIES = ["us"]   # the Serper plan refuses other Google countries; US results are mostly US, UK, Canada and Australia sellers


# ----------------------------------------------------------------------------------------------- small helpers
def now():
    return datetime.now(timezone.utc)


def today():
    return (now() + timedelta(hours=1)).date().isoformat()   # the day runs on Lagos time, like the studio line


def day_of(stamp):
    try:
        t = datetime.fromisoformat(str(stamp))
        return ((t if t.tzinfo else t.replace(tzinfo=timezone.utc)) + timedelta(hours=1)).date().isoformat()
    except Exception:
        return str(stamp or "")[:10]


def mask(e):
    u, _, d = (e or "").partition("@")
    return (u[:2] + "***@" + d) if d else "***"


def lid(email):
    import hashlib
    return hashlib.sha1((email or "").strip().lower().encode()).hexdigest()[:10]


def load(name, default):
    try:
        return json.load(open(os.path.join(STATE, name)))
    except Exception:
        return default


def save(name, data):
    if DRY:
        return
    os.makedirs(STATE, exist_ok=True)
    json.dump(data, open(os.path.join(STATE, name), "w"), indent=1)


def fetch(url, limit=600_000):
    t0 = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=15) as r:
        html = r.read(limit).decode("utf-8", "ignore")
        return html, time.time() - t0, r.geturl()


def serper(q, gl="us"):
    if not SERPER_KEY:
        return []
    req = urllib.request.Request("https://google.serper.dev/search", data=json.dumps({"q": q, "num": 10, "gl": gl}).encode(),
                                 method="POST", headers={"X-API-KEY": SERPER_KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r).get("organic", [])


def host_of(url):
    return urllib.parse.urlparse(url or "").netloc.lower().replace("www.", "")


def text_of(html):
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", html or "")).strip()


def clean_email(e):
    e = (e or "").strip(".,;:()[]<>'\"").lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._%+\-]*@[a-z0-9\-]+(\.[a-z0-9\-]+)*\.[a-z]{2,}", e):
        return ""
    if re.search(r"\.(png|jpe?g|gif|webp|svg)$|example\.|sentry|wixpress|stanmail\.|@(stan\.store|gumroad|beacons|linktr|kajabi|teachable|"
                 r"thinkific|podia|systeme|payhip)", e):
        return ""
    if re.search(r"@(yourschool|yourdomain|yourcompany|domain|email|example|test|mysite|yoursite)\.", e):
        return ""   # template placeholders
    if re.match(r"(support|help|noreply|no-reply|privacy|legal|abuse|billing|dmca|team@stan)", e):
        return ""
    return e


def handle_of(url):
    p = urllib.parse.urlparse(url or "")
    seg = [s for s in p.path.split("/") if s]
    h = host_of(url)
    if h.endswith(("tiktok.com", "instagram.com")) and seg:
        return seg[0].lstrip("@").lower()
    if h in ("stan.store", "beacons.ai", "linktr.ee", "koji.to", "lnk.bio", "linkin.bio", "taplink.cc") and seg:
        return seg[0].lower()
    if h.endswith(("gumroad.com", "mykajabi.com", "teachable.com", "thinkific.com", "podia.com", "systeme.io", "payhip.com")):
        sub = h.split(".")[0]
        return (sub if sub not in ("www", "app") else (seg[0] if seg else h)).lower()
    return h


# ----------------------------------------------------------------------------------------------- the audit
def _num(s):
    try:
        return float(s.replace(",", ""))
    except Exception:
        return 0.0


def audit(url, html, secs, text, platform):
    """What a buyer meets on the way to paying. Every point says what was seen on the page, why it likely costs sales
    and how it's fixed. Only things the page itself shows are claimed; a page that needs JavaScript to show anything is
    marked to check by eye instead of guessing."""
    low = text.lower()
    found = []

    def add(key, weight, title, saw, why, fix):
        found.append({"key": key, "w": weight, "title": title, "saw": saw, "why": why, "fix": fix})

    thin = len(text) < 400
    prices = re.findall(r"(?:\$|£|€|usd\s?)\s?(\d[\d,]*(?:\.\d{1,2})?)", text, re.I)
    paid = [p for p in prices if _num(p) > 0]
    frees = len(re.findall(r"\bfree\b|\$0(?:\.00)?\b", low))
    buys = len(re.findall(r"\b(buy now|buy|get it|get access|enroll|enrol|join now|purchase|add to cart|checkout|grab|order now|"
                          r"download now|get instant access|start now)\b", low))
    if platform in LINK_PAGES:
        add("linkpage", 9, "Buyers land on a link page, not the course",
            "Their bio sends people to a list of links instead of straight to the offer.",
            "Every extra tap loses buyers, and on a list of links nobody knows which one is the thing to buy.",
            "Point the bio link straight at the main course's sales page, and keep the link page for everything else.")
    if secs > 3.5:
        add("slow", 8, "The page is slow to open", f"It took about {secs:.0f} seconds to load for me.",
            "Most people coming from TikTok or Instagram leave if a page takes more than 3 seconds.",
            "Compress the images and videos on the page and cut what isn't needed above the buy button.")
    if len(html) > 2_500_000:
        add("heavy", 6, "The page is very heavy", f"The page is about {len(html) // 1_000_000} MB before images.",
            "Heavy pages load slowly on phones and mobile data, where most of their buyers are.",
            "Remove unused embeds and scripts, and use compressed images.")
    if thin:
        add("js", 3, "Check the page on a phone", "The page shows almost nothing until it fully loads its scripts.",
            "If anything hangs on a slow connection, buyers see a blank page.",
            "Open it on a phone with mobile data and check what shows in the first 2 seconds.")
        return sorted(found, key=lambda x: -x["w"])[:3], {"thin": True}
    if len(paid) > 8:
        add("choice", 8, "Too many products fighting for attention", f"I counted about {len(paid)} priced items on one page.",
            "When everything is on offer, the main course gets lost and people put off deciding.",
            "Put one flagship offer at the top, with 2 or 3 smaller ones under it, and move the rest to a second page.")
    if not paid and not frees:
        add("price", 7, "The price isn't clear", "I couldn't see a price on the page before clicking through.",
            "Buyers who can't see the price often assume it's too high and leave.",
            "Show the price (and any payment plan) next to the buy button.")
    elif not paid and frees >= 2:
        add("allfree", 6, "Mostly free items up front", "The first things on the page are free downloads.",
            "Free items collect emails, but without a clear paid next step nobody buys.",
            "Put the paid course first, and make the free item lead into it.")
    if not re.search(r"review|testimonial|student|client|result|★|⭐|stars?\b|rated|success stor|what (people|they) say|"
                     r"members|customers|sold|happy", low):
        add("proof", 9, "No proof it works", "I didn't see reviews, student results or screenshots on the page.",
            "Without proof, a stranger from social media has no reason to trust the course over a free video.",
            "Add 3 to 5 short results from real buyers (screenshots work best), close to the buy button.")
    if not re.search(r"module|lesson|chapter|curriculum|what you('|’)ll (learn|get)|inside (the|this)|you will learn|"
                     r"what('|’)s included|includes|step[- ]by[- ]step|training", low):
        add("outline", 7, "No outline of what's inside", "The page doesn't list what the course covers.",
            "People pay for a clear result. Without a module list, they can't tell if it's for them.",
            "Add a short list of modules or lessons and what each one helps them do.")
    if not re.search(r"refund|guarantee|money[- ]back", low):
        add("guarantee", 5, "No guarantee or refund promise", "I didn't see a refund policy or guarantee.",
            "First-time buyers worry about wasting money; a guarantee takes that fear away.",
            "Add a simple guarantee line under the price, for example 7 or 14 days.")
    if not buys:
        add("cta", 7, "No clear buy button", "I couldn't find a clear 'buy' or 'get access' button.",
            "If people have to hunt for how to pay, most give up.",
            "Use one bold button with action words like 'Get instant access', repeated after each section.")
    elif buys > 14:
        add("ctas", 4, "Buttons pulling in different directions", "There are a lot of different buttons and links on one page.",
            "Too many directions makes people click away instead of buying.",
            "Keep one main action per section.")
    years = [int(y) for y in re.findall(r"\b(20(?:1\d|2[0-4]))\b", text)]
    if years and max(years) <= now().year - 2:
        add("dated", 6, "Looks out of date", f"The page mentions {max(years)} as if it's current.",
            "Marketing buyers want what works now; an old year makes them think the method is outdated.",
            "Update the dates and add a line about what's new this year.")
    if not re.search(r"faq|frequently asked|question|contact|email me|dm me|whatsapp|reach out|support", low):
        add("contact", 5, "No way to ask a question first", "There's no FAQ or contact option on the page.",
            "Buyers with one doubt (is it for beginners? how long is access?) leave instead of asking.",
            "Add 4 or 5 FAQs and a contact link (email or DM).")
    if not re.search(r"instant|immediate|lifetime|access|delivered|download", low):
        add("access", 3, "Unclear what happens after paying", "It doesn't say how or when the course is delivered.",
            "Uncertainty about access (instant? lifetime?) slows people down at checkout.",
            "Add one line: 'Instant access, yours for life' (or whatever is true).")
    return sorted(found, key=lambda x: -x["w"])[:3], {"prices": len(paid), "buttons": buys, "free": frees}


def course_name(html, text, url):
    """The product they sell, as a buyer would name it."""
    for pat in (r'<meta[^>]+property="og:title"[^>]+content="([^"]{4,90})"', r"<h1[^>]*>(.*?)</h1>", r"<title>(.*?)</title>"):
        m = re.search(pat, html or "", re.I | re.S)
        if m:
            t = re.sub(r"\s+", " ", TAG_RE.sub("", m.group(1))).strip(" |-–")
            t = re.split(r"\s[|–-]\s", t)[0].strip()
            if 4 <= len(t) <= 80 and not re.fullmatch(r"(stan|stan store|gumroad|linktree|beacons|home|store)", t, re.I):
                return t
    m = re.search(r"([A-Z][\w’'& ]{3,60}(?:Course|Academy|Masterclass|Blueprint|Bundle|Program|Guide|Playbook|Bootcamp))", text or "")
    return m.group(1).strip() if m else ""


def tidy_course(c):
    """'Resell Rights Bundle 2.0 by @findyourmore' -> 'Resell Rights Bundle 2.0'. Free items and teaser titles aren't
    something you'd buy, so they become '' and the email says 'your course'."""
    c = re.sub(r"\s+by\s+@?[\w.]*\S*$", "", str(c or "")).strip(" -|:•")
    c = re.sub(r"\s*\((?:free|freebie)[^)]*\)", "", c, flags=re.I).strip()
    if not c or re.search(r"\bfree\b|freebie|preview|giveaway|^what does|\?$|^(home|links?|shop|store)$|official\s*:|tiktok,\s*instagram|"
                          r"order form|terms|privacy|refund policy|contact|checkout|linktree|link in bio|my links|sign ?up|log ?in|"
                          r"thank you|404|not found", c, re.I) or len(c) < 4:
        return ""
    if c.isupper() and len(c) > 6:
        c = " ".join(w if len(w) <= 3 and w in ("UGC", "SMS", "SEO", "AI", "TIK", "MRR", "PLR") else w.capitalize() for w in c.split())
    return c[:70]


def first_name(name, handle):
    n = re.sub(r"[^A-Za-z ]", " ", name or "").split()
    if n and 2 <= len(n[0]) <= 14 and n[0].lower() not in ("the", "digital", "my", "shop", "store", "official", "marketing"):
        return n[0].capitalize()
    return ""


# ----------------------------------------------------------------------------------------------- the messages
def platform_word(platform):
    return {"stan.store": "Stan Store", "gumroad.com": "Gumroad page", "beacons.ai": "page", "linktr.ee": "page",
            "tiktok.com": "TikTok", "instagram.com": "Instagram"}.get(platform, "page")


def question_for(issues, course):
    keys = {i["key"] for i in issues}
    if "outline" in keys:
        return "what does it cover inside? Is there a list of the modules?"
    if "price" in keys:
        return "what's the price, and is there a payment plan?"
    if "dated" in keys:
        return "is it still up to date for this year?"
    if "access" in keys:
        return "is it instant access, and do I keep it for good?"
    return random.choice(["is it more for beginners, or for people who already sell online?",
                          "how long does it usually take to go through it?",
                          "is it still up to date for this year?"])


def compose(lead):
    """The buyer email plus the messages ready for when they reply. Gemini words them when its key is set; the plain
    templates are the fallback. The first email never mentions the audit."""
    name, course, issues = lead.get("first") or "", lead.get("course") or "", lead.get("audit") or []
    what = course or "course"
    where = platform_word(lead.get("platform"))
    hi = f"Hi {name}," if name else "Hi there,"
    q = question_for(issues, course)
    subj = (f"question about {course}" if course and len(course) <= 50 else "question about your course")
    first = (f"{hi}\n\nI came across your {what} on your {where} and I'd like to add it to my collection. "
             f"I buy a lot of marketing courses and this one caught my eye.\n\nBefore I get it, quick question: {q}\n\nThanks,\n{ME}")
    top = issues[0] if issues else None
    topic = {"linkpage": "getting your bio link straight to the sale", "slow": "speeding up your page", "heavy": "speeding up your page",
             "js": "your page setup", "choice": "laying out your offers", "price": "your pricing and checkout",
             "allfree": "turning free downloads into sales", "proof": "getting proof and testimonials working for you",
             "outline": "your sales page", "guarantee": "your sales page", "cta": "your buy buttons and checkout",
             "ctas": "your sales page", "dated": "freshening up your offer", "contact": "your sales page",
             "access": "your checkout"}.get(top["key"], "this") if top else "this"
    issue = (f"By the way, while I was going through your {where} to buy, I noticed a couple of things that might be "
             f"costing you sales:\n\n" + "\n".join(f"- {i['saw']} {i['why']}" for i in issues) +
             "\n\nHope that's useful, I've been through the same thing with my own courses.") if issues else ""
    fix = ("What fixed it for me:\n\n" + "\n".join(f"- {i['fix']}" for i in issues)) if issues else ""
    msgs = {
        "buy": f"Thanks{(' ' + name) if name else ''}! That helps. I'll grab it now. Is the link on your {where} the best way to pay?",
        "issue": issue,
        "fix": fix,
        "expert": (f"If you'd like help with {topic}, I can connect you with the person who "
                   f"sorted it out for me: [EXPERT NAME AND LINK]. Full disclosure, they give me a referral fee if you work with "
                   f"them, so no pressure at all."),
    }
    out = {"subject": subj, "body": first, "messages": msgs, "by": "template"}
    w = WORDING or {}
    if w.get("on") and str(w.get("body") or "").strip():   # your own buyer email from the dashboard (Market, Settings)
        vals = {"name": name or "there", "course": course or "course", "where": where, "question": q[:1].upper() + q[1:], "me": ME}
        fill = lambda t: re.sub(r"\{(name|course|where|question|me)\}", lambda x: vals[x.group(1)], str(t))
        out["body"] = fill(w["body"]).replace("\r", "").strip()
        if str(w.get("subject") or "").strip():
            out["subject"] = fill(w["subject"]).strip()[:90]
        out["by"] = "yours"
        return out
    if GEMINI_KEY and not DRY:
        ai = gemini_messages(lead, out)
        if ai:
            out.update(ai)
            out["by"] = "gemini"
    return out


def gemini_messages(lead, base):
    prompt = (
        "You write short, natural emails for a digital marketer who genuinely buys online courses to add to their collection. "
        "Write like a real person, plain and friendly, no hype, no emojis, no exclamation marks in the first email.\n"
        f"Seller first name: {lead.get('first') or 'unknown'}. Their course: {lead.get('course') or 'unknown'}. "
        f"Where it's sold: {platform_word(lead.get('platform'))}. Page text (excerpt): {lead.get('excerpt', '')[:1500]}\n"
        "Problems found on their store (only use these, never invent others):\n" +
        "\n".join(f"- {i['title']}: saw '{i['saw']}', why it matters '{i['why']}', fix '{i['fix']}'" for i in lead.get("audit") or []) +
        f"\n\nReturn JSON only with keys: subject (under 7 words, lowercase start, about their course), body (the FIRST email: "
        f"I want to buy the course for my collection plus ONE genuine pre-purchase question about it; 50-75 words; must NOT mention "
        f"any problem, audit, sales or help; sign off with '{ME}'), buy (a reply saying I'll buy it now, 1-2 sentences), "
        "issue (a later reply that mentions the problems as something I noticed while buying, kind and specific, 60-110 words), "
        "fix (a reply explaining simply how each problem is fixed, 50-100 words), expert (a reply offering to connect them with "
        "the person who fixed this for me, keep the exact placeholder [EXPERT NAME AND LINK] and this sentence exactly: "
        "'Full disclosure, they give me a referral fee if you work with them, so no pressure at all.')."
    )
    try:
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_KEY}",
            data=json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                             "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=40) as r:
            o = json.loads(json.load(r)["candidates"][0]["content"]["parts"][0]["text"])
        body = str(o.get("body") or "").strip()
        if not body or re.search(r"\b(audit|issue|problem|sales|fix|help you|improve)\b", body, re.I) or len(body) > 900:
            return None   # the first email must stay a plain buyer email
        ex = str(o.get("expert") or "")
        if "[EXPERT NAME AND LINK]" not in ex or "referral fee" not in ex:
            ex = base["messages"]["expert"]
        msgs = {k: str(o.get(k) or base["messages"][k]).strip() for k in ("buy", "issue", "fix")}
        msgs["expert"] = ex
        return {"subject": str(o.get("subject") or base["subject"]).strip()[:70], "body": body, "messages": msgs}
    except Exception as e:
        print(f"Gemini wording skipped ({type(e).__name__}); using the templates")
        return None


# ----------------------------------------------------------------------------------------------- scouting
def skip_reason(text, url, email):
    h = host_of(url)
    if LOW_PAY.search(text or ""):
        return "low-paying market"
    if SKIP_LANG.search(text or ""):
        return "German or Korean"
    if h.endswith(SKIP_TLD) or (email or "").endswith(SKIP_TLD):
        return "country skipped"
    if not any(n in (text or "").lower() for n in NICHE):
        return "not a digital marketer"
    return ""


def store_from_links(html):
    for m in re.finditer(r'href="(https?://[^"]+)"', html or ""):
        u = m.group(1)
        h = host_of(u)
        if any(h == s or h.endswith("." + s) for s in STORE_HOSTS if s not in LINK_PAGES) and "/legal" not in u:
            return u
    return ""


def scout(limit=40, budget=8):
    """Finds sellers with a contact address, audits their store, writes the messages. Returns how many were added."""
    leads, seen, meta = load("leads.json", []), set(load("seen.json", [])), load("meta.json", {})
    have = {l["email"] for l in leads} | {l.get("handle") for l in leads}
    added, i0 = 0, int(meta.get("q", 0))
    for n in range(budget):
        q = QUERIES[(i0 + n) % len(QUERIES)]
        gl = COUNTRIES[(i0 + n) % len(COUNTRIES)]
        try:
            res = serper(q, gl)
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "ignore")[:160]
            except Exception:
                pass
            print(f"search failed (HTTP {e.code}: {body}) for: {q} [{gl}]")
            if e.code in (401, 403) or "credit" in body.lower():
                break   # no credits or a bad key: stop searching this run
            continue
        except Exception as e:
            print(f"search failed ({type(e).__name__})")
            continue
        for r in res:
            if added >= limit:
                break
            url, blob = r.get("link", ""), f"{r.get('title', '')} {r.get('snippet', '')}"
            handle = handle_of(url)
            if not url or url in seen or handle in have:
                continue
            seen.add(url)
            emails = [e for e in (clean_email(x) for x in EMAIL_RE.findall(blob)) if e]
            why = skip_reason(blob, url, emails[0] if emails else "")
            if why == "not a digital marketer" and re.search(r"course|marketing|digital", blob, re.I):
                why = ""
            if why:
                continue
            lead = make_lead(url, blob, emails, r.get("title", ""))
            if not lead or lead["email"] in have:
                continue
            have |= {lead["email"], lead.get("handle")}
            leads.append(lead)
            added += 1
            print(f"+ {lead['platform']} seller {mask(lead['email'])}: {len(lead['audit'])} points, '{(lead.get('course') or '')[:40]}'")
        if added >= limit:
            break
    meta["q"] = (i0 + budget) % len(QUERIES)
    save("leads.json", leads)
    save("seen.json", sorted(seen)[-6000:])
    save("meta.json", meta)
    print(f"scouted {added} new sellers ({sum(1 for l in leads if l.get('status') == 'new')} waiting)")
    return added


def make_lead(url, blob, emails, title):
    platform = next((s for s in STORE_HOSTS + ("tiktok.com", "instagram.com") if host_of(url) == s or host_of(url).endswith("." + s)), host_of(url))
    src = url   # where we found them (kept as their profile link)
    store, html, secs, text = url, "", 0.0, ""
    if platform in ("tiktok.com", "instagram.com") or not any(host_of(url) == s or host_of(url).endswith("." + s) for s in STORE_HOSTS):
        # a social profile (or any page) whose bio names their store: audit the store itself
        m = re.search(r"((?:[\w-]+\.)?(?:" + "|".join(re.escape(h) for h in STORE_HOSTS) + r")/[\w.\-/]+|[\w-]+\.(?:gumroad\.com|mykajabi\.com|teachable\.com|thinkific\.com|podia\.com|systeme\.io|payhip\.com))", blob or "", re.I)
        if m:
            url2 = "https://" + m.group(1).rstrip(".,)/")
            platform = next((s for s in STORE_HOSTS if host_of(url2) == s or host_of(url2).endswith("." + s)), platform)
            url, store = url2, url2
    if platform not in ("tiktok.com", "instagram.com"):
        try:
            html, secs, store = fetch(url)
            text = text_of(html)
        except Exception:
            html = ""
        if not emails:
            emails = [e for e in (clean_email(x) for x in EMAIL_RE.findall(text) +
                                  [urllib.parse.unquote(m) for m in re.findall(r'mailto:([^"\'?>\s]+)', html, re.I)]) if e]
        if platform in LINK_PAGES:   # the link page is the first stop; the store it points to is what buyers pay on
            nxt = store_from_links(html)
            if nxt:
                try:
                    h2, s2, u2 = fetch(nxt)
                    t2 = text_of(h2)
                    if len(t2) > 300:
                        lp = audit(store, html, secs, text, platform)[0][:1]   # keep the "link page" point
                        html, secs, store, text = h2, s2, u2, t2
                        issues, facts = audit(store, html, secs, text, host_of(nxt))
                        issues = (lp + issues)[:3]
                        return finish(src, store, platform, blob, emails, title, html, text, issues, facts)
                except Exception:
                    pass
    if not emails:
        return None
    if skip_reason(f"{blob} {text[:4000]}", store, emails[0]) not in ("", "not a digital marketer"):
        return None
    if html:
        issues, facts = audit(store, html, secs, text, platform)
    else:
        issues, facts = [], {"social": True}
    return finish(src, store, platform, blob, emails, title, html, text, issues, facts)


MARKETER_WORDS = NICHE + ("marketing", "marketer", "shopify", "ecommerce", "e-commerce", "amazon", "dropship", "copywriting",
                          "funnel", "facebook ads", "meta ads", "google ads", "seo", "side hustle", "make money online",
                          "personal brand", "brand deals", "lead gen", "course creator", "online course", "coaching business",
                          "sales", "monetiz", "grow your", "content strategy", "social media")


def is_marketer(*parts):
    t = " ".join(str(p or "") for p in parts).lower()
    return any(w in t for w in MARKETER_WORDS)


def finish(url, store, platform, blob, emails, title, html, text, issues, facts):
    if not emails:
        return None
    if not is_marketer(blob, title, (text or "")[:6000]):
        return None   # not someone who sells marketing or online-business courses
    email = emails[0]
    nm = re.split(r"\s[|(•@–-]\s?", title or "")[0].strip()
    course = "" if (platform in LINK_PAGES and store == url) else tidy_course(course_name(html, text, store))
    nm = re.sub(r"\s*official\s*:.*$", "", nm, flags=re.I).strip()
    lead = {"id": lid(email), "email": email, "name": nm[:60], "first": first_name(nm, handle_of(url)), "handle": handle_of(url),
            "platform": platform, "profile": url, "store": store, "course": course,
            "excerpt": (text or blob)[:2000], "audit": issues, "facts": facts, "found": now().isoformat(), "status": "new"}
    lead.update({"first_email": None})
    msg = compose(lead)
    lead["subject"], lead["body"], lead["messages"], lead["by"] = msg["subject"], msg["body"], msg["messages"], msg["by"]
    return lead


# ----------------------------------------------------------------------------------------------- mailbox
def account():
    """The login of this line's mailbox (admin@, shared with studio sending): (cfg, gmail address)."""
    from sender import smtp_mailbox
    for addr, cfg in smtp_mailbox.load_accounts().items():
        if addr.split("@")[0].lower() == BOX:
            return cfg, str(cfg.get("user") or addr).lower()
    return None, ""


def cap_today(meta):
    start = meta.get("start") or today()
    days = max(0, (datetime.fromisoformat(today()) - datetime.fromisoformat(start)).days)
    return min(MAX, START + STEP * days), start


def sent_today(leads):
    t = today()
    return sum(1 for l in leads if l.get("sent_at") and day_of(l["sent_at"]) == t) + \
        sum(1 for l in leads if l.get("followup_at") and day_of(l["followup_at"]) == t)


def health(leads, meta):
    """Stops for the day after 2 bounces; holds everything if more than 12% of the last 40 (last 7 days) bounced.
    Only sends from the last 7 days count, so old bounces age out and the hold clears itself
    instead of waiting for a manual reset that may never come."""
    t = today()
    b_today = sum(1 for l in leads if l.get("bounced_at") and day_of(l["bounced_at"]) == t)
    cutoff = (datetime.fromisoformat(t) - timedelta(days=7)).isoformat()
    recent = sorted([l for l in leads if l.get("sent_at") and day_of(l["sent_at"]) >= cutoff],
                    key=lambda l: l["sent_at"])[-40:]
    rate = sum(1 for l in recent if l.get("status") == "bounced") / len(recent) if len(recent) >= 15 else 0
    if rate > 0.12:   # raised 8% -> 12% by boss, 2026-12-28, same as the studio guard
        meta["hold"] = f"{rate:.0%} of the last {len(recent)} emails bounced"
        return f"held: {meta['hold']}"
    if meta.get("hold"):
        meta.pop("hold", None)   # the bounce window is clean again: the hold clears itself
        meta.pop("hold_ok", None)
    if b_today >= 2:
        return f"{b_today} bounces today: stopped until tomorrow"
    return ""


def verify(lead):
    try:
        import roblox_outreach as o
        prob = o.address_problem(lead["email"]) or ("mistyped domain" if o.typo_domain(lead["email"]) else "")
        if prob:
            return False, prob
        ok, why = o.verify_address(lead)
        if ok is None:   # free mail and no MillionVerifier verdict: the address came from their own bio, so it's used
            return True, "from their own profile"
        return ok, why
    except Exception as e:
        return True, f"not checked ({type(e).__name__})"


def notify(kind, title, body, urgent=None):
    """Returns how many phones it reached (0 = nobody; callers that must not lose a reply check this)."""
    try:
        import notify as n
        return n.push(kind, title, body, url=None, tag="mk-" + kind, urgent=urgent) or 0
    except Exception as e:
        print(f"notification skipped ({type(e).__name__})")
        return 0


NOTIFY_MAX_TRIES = 48   # about two days of hourly runs, then stop retrying a stale reply alert


def retry_pending_notifications(leads):
    """Re-send reply alerts that reached no phone last time. The reply itself is already recorded on the
    lead; this only retries the alert, capped so a switched-off phone does not get stale alerts forever."""
    changed = 0
    for l in leads:
        pending = l.get("notify_pending") or []
        if not pending:
            continue
        keep = []
        for item in pending:
            if (notify("reply", item.get("title") or "Marketer replied", item.get("body") or "", urgent=True) or 0) >= 1:
                changed += 1
                continue
            item["tries"] = int(item.get("tries") or 1) + 1
            if item["tries"] <= NOTIFY_MAX_TRIES:
                keep.append(item)
            else:
                print("giving up on a reply notification that reached no phone after "
                      f"{NOTIFY_MAX_TRIES} tries (check Phone notifications in the dashboard)")
            changed += 1
        if keep:
            l["notify_pending"] = keep
        else:
            l.pop("notify_pending", None)
    return changed


def blocked(email):
    try:
        import suppression
        return suppression.is_suppressed(email)
    except Exception:
        return False


# ----------------------------------------------------------------------------------------------- run visibility
# Every send_share() run stamps why it did or didn't send into meta, so the dashboard can answer
# "am I still sending, and if not, why?" instead of showing the same numbers whether the line is
# alive or stalled. watch() stamps the reply check the same way.
LAST_STATUS_CHANGED = False   # stop reason changed this process: main() refreshes the dashboard


def _parse_stamp(stamp):
    try:
        t = datetime.fromisoformat(str(stamp))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def pool_ready(leads):
    return sum(1 for l in leads if l.get("status") == "new")


def last_sent_at(leads):
    stamps = [l.get(k) for l in leads for k in ("sent_at", "followup_at") if l.get(k)]
    return max(stamps) if stamps else ""


def last_reply_at(leads):
    stamps = [l.get("replied_at") for l in leads if l.get("replied_at")]
    return max(stamps) if stamps else ""


def in_window(at=None):
    f, t = HOURS
    hour = (at or now()).hour
    return f <= hour < t if f < t else (hour >= f or hour < t)   # a window can run past midnight UTC


def stamp_outcome(meta, outcome, stop_reason="", sent=0, at=None):
    """Record this run's outcome in meta. Returns True when the outcome/stop reason changed
    since the previous run (the signal to refresh the dashboard even though nothing was sent)."""
    changed = (meta.get("last_outcome"), meta.get("stop_reason") or "") != (outcome, stop_reason or "")
    meta["last_run_at"] = (at or now()).isoformat()
    meta["last_outcome"] = outcome
    meta["stop_reason"] = stop_reason or ""
    meta["last_run_sent"] = int(sent or 0)
    return changed


def stale_alert_due(meta, leads, at=None, inside=None, paused=None):
    """True when nothing has been sent for over 24h while sending should be happening:
    inside the sending window, not paused, sellers waiting, and not already alerted today."""
    at = at or now()
    if (PAUSED if paused is None else paused) or not (in_window(at) if inside is None else inside):
        return False
    if pool_ready(leads) <= 0:
        return False
    if meta.get("stale_alert_day") == day_of(at.isoformat()):
        return False
    ref = _parse_stamp(last_sent_at(leads))
    if ref is None:
        # never sent yet: only stale once the waiting pool itself is over a day old,
        # so the very first runs don't alert
        found = [_parse_stamp(l.get("found")) for l in leads if l.get("status") == "new"]
        found = [t for t in found if t]
        ref = min(found) if found else None
    return bool(ref) and (at - ref) > timedelta(hours=24)


def maybe_stale_alert(meta, leads, at=None, inside=None):
    """Push one 'problem' notification a day when the line has silently stopped sending."""
    if not stale_alert_due(meta, leads, at=at, inside=inside):
        return False
    meta["stale_alert_day"] = day_of((at or now()).isoformat())
    why = meta.get("stop_reason") or meta.get("last_outcome") or "no sends"
    print(f"stale: no marketer emails sent for over 24h ({why}); alerting")
    notify("problem", "Marketer emails: nothing sent for over a day",
           f"Last run: {why}. {pool_ready(leads)} sellers are waiting. Check the Marketers tab.", urgent=True)
    return True


def send_share(force=False):
    global LAST_STATUS_CHANGED
    leads, meta = load("leads.json", []), load("meta.json", {})
    inside = in_window()

    def finish(outcome, stop_reason="", sent=0):
        """Stamp + save meta on EVERY exit (including 0-send ones), alert if the line has
        gone stale, and flag a dashboard refresh when the stop reason changed."""
        global LAST_STATUS_CHANGED
        if stamp_outcome(meta, outcome, stop_reason, sent):
            LAST_STATUS_CHANGED = True
        maybe_stale_alert(meta, leads, inside=inside)
        save("leads.json", leads)
        save("meta.json", meta)
        return sent

    if PAUSED:
        print("paused in the dashboard: nothing sent")
        return finish("paused", "paused in the dashboard")
    cfg, me = account()
    if not cfg:
        print(f"The {BOX}@ mailbox isn't connected: nothing sent.")
        return finish("mailbox_not_connected", f"the {BOX}@ mailbox isn't connected")
    stop = health(leads, meta)
    if stop:
        print(f"not sending: {stop}")
        if not meta.get("told_" + today()):
            meta["told_" + today()] = 1
            save("meta.json", meta)
            notify("problem", "Marketer emails paused", stop + ". Check the Marketers tab.", urgent=True)
        return finish("bounce_hold", stop)
    cap, start = cap_today(meta)
    done = sent_today(leads)
    # Shared budget: studio/general sends from this same mailbox today eat into this line's room.
    try:
        import mailbox_ledger
        external = mailbox_ledger.external_count([me, BOX], exclude_sources={"marketers"})
        shared = mailbox_ledger.shared_cap(cap)
    except Exception:
        external, shared = 0, cap
    room = max(0, min(cap - done, shared - done - external))
    hour = now().hour
    f, t = HOURS
    if not inside and not force:
        print(f"outside sending hours ({f}:00-{t}:00 UTC); {done} of {cap} sent today"
              + (f", plus {external} from {BOX}@ by other tracks" if external else ""))
        return finish("outside_window", f"outside sending hours ({f}:00-{t}:00 UTC)")
    runs_left = max(1, ((t - hour) % 24 or 24) // 2)   # GitHub skips some hourly runs, so each run takes a double share
    share = room if force else -(-room // runs_left)
    share = max(0, min(share, room))
    print(f"today: {done} of {cap} sent (day {(datetime.fromisoformat(today()) - datetime.fromisoformat(start)).days + 1})"
          + (f", plus {external} from {BOX}@ by other tracks sharing its daily budget" if external else "")
          + f"; sending {share} now")
    if not share:
        return finish("cap_reached", f"today's limit reached ({done} of {cap} sent"
                      + (f", plus {external} from {BOX}@ by other tracks" if external else "") + ")")
    from sender import smtp_mailbox
    sent = 0
    held = skipped = 0
    fu = [l for l in leads if l.get("status") == "sent" and not l.get("followup_at") and not l.get("no_followup") and not l.get("invalid") and l.get("sent_at") and
          now() - datetime.fromisoformat(l["sent_at"]) >= timedelta(days=FOLLOWUP_DAYS)]
    fresh = [l for l in leads if l.get("status") == "new"]
    fresh.sort(key=lambda l: -len(l.get("audit") or []))   # sellers with clear problems to talk about first
    queue = [("followup", l) for l in fu[:max(1, share // 4)]] + [("first", l) for l in fresh]
    for kind, l in queue:
        if sent >= share:
            break
        if blocked(l["email"]):
            l["status"] = "skipped"
            l["skip"] = "blocked in the dashboard"
            skipped += 1
            continue
        if kind == "first":
            ok, why = verify(l)
            if not ok:
                l["status"], l["skip"] = "skipped", why
                skipped += 1
                print(f"skip {mask(l['email'])}: {why}")
                continue
            subject, body, reply_to = l["subject"], l["body"], None
        else:
            nm = l.get("first")
            subject = l["subject"] if l["subject"].lower().startswith("re:") else "Re: " + l["subject"]
            body = (f"Hi{(' ' + nm) if nm else ''}, just checking you saw my message about {l.get('course') or 'the course'}? "
                    f"Still keen to get it.\n\n{ME}")
            reply_to = l.get("message_id")
        if sent:
            time.sleep(random.uniform(*GAP))
        if DRY:
            print(f"[dry] would send {kind} to {mask(l['email'])}: {subject}")
            sent += 1
            continue
        try:
            mid = smtp_mailbox.send(cfg, me, ME, l["email"], subject, body, in_reply_to=reply_to)
        except smtp_mailbox.SendLimited as e:
            held = 1
            print(f"Gmail held back ({e}): stopping this run")
            notify("problem", "Marketer emails: Gmail held back", f"Gmail refused for now ({e}). Trying again next hour.")
            break
        except Exception as e:
            l["status"], l["skip"] = ("bounced", f"refused: {type(e).__name__}") if kind == "first" else (l["status"], l.get("skip"))
            l["bounced_at"] = now().isoformat() if kind == "first" else l.get("bounced_at")
            if kind == "first":
                import suppression
                if suppression.record_bounce(l.get("email"), str(e)) == "hard":
                    l["invalid"] = True
                    l["no_followup"] = "invalid mailbox (hard bounce)"
            skipped += 1
            print(f"refused {mask(l['email'])} ({type(e).__name__})")
            continue
        stamp = now().isoformat()
        if kind == "first":
            l.update(status="sent", sent_at=stamp, message_id=mid, sender=me)
            if not meta.get("start"):
                meta["start"] = today()
        else:
            l.update(followup_at=stamp, followup_id=mid)
        sent += 1
        print(f"sent {kind} to {mask(l['email'])}")
        save("leads.json", leads)
    total = sent_today(leads)
    if sent and total - sent == 0 and not meta.get("began_" + today()):
        meta["began_" + today()] = 1
        notify("sending", "Marketer emails started", f"{sent} sent so far, {cap} planned today from the buyer Gmail.")
    if total >= cap and not meta.get("done_" + today()):
        meta["done_" + today()] = 1
        notify("sending", f"Marketers: {total} of {cap} sent today", "Tomorrow's limit goes up by 7.")
    if held:
        return finish("gmail_held_back", f"Gmail held back after sending {sent} this run", sent)
    if sent:
        return finish("sent", f"sent {sent} this run ({total} of {cap} today)", sent)
    if not queue:
        return finish("pool_empty", "no sellers ready to email (pool empty, no follow-ups due)")
    return finish("all_skipped", f"nothing sent: {skipped} checked and skipped/refused this run")


# ----------------------------------------------------------------------------------------------- replies and bounces
def watch():
    leads, meta = load("leads.json", []), load("meta.json", {})
    meta["last_reply_check"] = now().isoformat()
    save("meta.json", meta)   # stamped on every check, even when the mailbox/inbox can't be read
    if merge_replies(leads):
        save("leads.json", leads)
    if not DRY and retry_pending_notifications(leads):
        save("leads.json", leads)
    cfg, me = account()
    if not cfg or DRY:
        return 0
    from sender import smtp_mailbox
    try:
        msgs = smtp_mailbox.inbound_since(cfg, me, days=21)
    except Exception as e:
        print(f"inbox not read ({type(e).__name__})")
        return 0
    by = {l["email"]: l for l in leads if l.get("sent_at")}
    new = 0
    for m in msgs:
        frm = (re.findall(r"[\w.+%-]+@[\w.-]+", m.get("from") or "") or [""])[-1].lower()
        txt = m.get("text") or ""
        if re.search(r"mailer-daemon|postmaster", frm):
            for e, l in by.items():
                if e in txt.lower() and l.get("status") == "sent":
                    import suppression
                    kind = suppression.record_bounce(e, txt)
                    l.update(status="bounced", bounced_at=now().isoformat(),
                             no_followup="invalid mailbox (hard bounce)" if kind == "hard" else "bounced (temporary)")
                    if kind == "hard":
                        l["invalid"] = True
                    print(f"bounce ({kind}): {mask(e)} marked invalid, follow-ups cancelled, suppressed across all tracks")
            continue
        l = by.get(frm)
        if not l or m.get("id") in (l.get("seen_ids") or []):
            continue
        l.setdefault("seen_ids", []).append(m.get("id"))
        clean = re.split(r"\n(On .{5,80}wrote:|>|-{2,}\s*Original)", txt)[0].strip()
        l.setdefault("thread", []).append({"at": now().isoformat(), "from": "them", "text": clean[:3000], "id": m.get("id")})
        import suppression
        if suppression.is_optout(txt):
            l["status"] = "opted_out"
            l["no_followup"] = "opted out by reply"
            l["replied_at"] = l.get("replied_at") or now().isoformat()
            suppression.record(l.get("email") or frm)
            print(f"opt out: {mask(frm)} (suppressed across all tracks)")
        elif l.get("status") in ("sent",):
            l["status"] = "replied"
            l["replied_at"] = now().isoformat()
        l["last_in"] = m.get("id")
        new += 1
        meta["last_reply_at"] = now().isoformat()
        print(f"reply from {mask(frm)}")
        title = f"Marketer replied: {l.get('name') or l.get('handle')}"
        if (notify("reply", title, clean[:200], urgent=True) or 0) < 1:
            # recorded above, but not notified: keep the alert for the next run instead of losing it
            l.setdefault("notify_pending", []).append(
                {"id": m.get("id"), "title": title, "body": clean[:200], "tries": 1, "at": now().isoformat()})
            print("reply notification reached no phone; will try again next run")
    save("leads.json", leads)
    if new:
        save("meta.json", meta)
    return new


REPLY_DIR = os.getenv("MK_REPLY_DIR", "mk_replies")


def load_replies():
    try:
        return json.load(open(os.path.join(REPLY_DIR, "replies.json")))
    except Exception:
        return {}


def merge_replies(leads):
    """Replies sent from the dashboard (their own cache) go into each lead's conversation."""
    by = {l["id"]: l for l in leads}
    n = 0
    for rid, r in load_replies().items():
        l = by.get(r.get("lid"))
        if not l or rid in (l.get("reply_ids") or []):
            continue
        l.setdefault("reply_ids", []).append(rid)
        l.setdefault("thread", []).append({"at": r.get("at"), "from": "me", "text": r.get("text", ""), "id": r.get("id"), "kind": r.get("kind")})
        if r.get("kind"):
            l.setdefault("used", []).append(r["kind"])
        l["last_out"] = r.get("id")
        n += 1
    return n


def reply(rid):
    import hq_state
    st = hq_state.load()
    item = (st.get("mk_outbox") or {}).get(rid)
    if not item or not str(item.get("text") or "").strip():
        print("That reply isn't in the outbox.")
        return 1
    text = str(item["text"]).strip()
    if re.search(r"\[[A-Z][A-Z0-9 ,'/-]{2,}\]", text):
        print("not sent: fill in the [BRACKETS] first")
        notify("problem", "Marketer reply not sent", "It still has [BRACKETS] to fill in.", urgent=True)
        return 1
    leads = load("leads.json", [])
    l = next((x for x in leads if x["id"] == item.get("lid")), None)
    if l and (blocked(l.get("email")) or l.get("status") == "opted_out"):
        print("not sent: opted out / blocked (shared suppression)")
        notify("problem", "Marketer reply not sent", "They opted out, so nothing was sent.", urgent=True)
        return 1
    cfg, me = account()
    if not l or not cfg:
        print("not sent: lead or mailbox missing")
        return 1
    from sender import smtp_mailbox
    subject = l["subject"] if l["subject"].lower().startswith("re:") else "Re: " + l["subject"]
    try:
        mid = smtp_mailbox.send(cfg, me, ME, l["email"], subject, text, in_reply_to=l.get("last_in") or l.get("message_id"))
    except Exception as e:
        print(f"not sent ({type(e).__name__})")
        notify("problem", "Marketer reply not sent", f"The mail server refused it ({type(e).__name__}).", urgent=True)
        return 1
    # replies run in their own lane (never waiting for a sending run), so they're recorded in their own cache and the
    # next sending run and the dashboard merge them in
    rec = load_replies()
    rec[rid] = {"lid": l["id"], "at": now().isoformat(), "text": text[:3000], "id": mid, "kind": item.get("kind")}
    if not DRY:
        os.makedirs(REPLY_DIR, exist_ok=True)
        json.dump(rec, open(os.path.join(REPLY_DIR, "replies.json"), "w"))
    print(f"reply sent to {mask(l['email'])}")
    notify("sending", "Marketer reply sent", f"To {l.get('name') or l.get('handle')}.", urgent=False)
    return 0


def refresh(why):
    try:
        import roblox_outreach as o
        o.refresh_dashboard(why)
    except Exception:
        pass


def probe():
    """Tries a few search styles once each, to see which the Serper plan accepts (about 6 credits)."""
    tests = [("site+quote", 'site:stan.store "digital marketing"', 10), ("site+gmail", "site:stan.store digital marketing gmail.com", 10),
             ("site+gmail word", 'site:stan.store "digital marketing" gmail', 10), ("no site+gmail", '"digital marketing" stan.store gmail.com', 10),
             ("tiktok bio", 'tiktok "digital marketing" "stan.store" gmail', 10), ("email me", 'site:stan.store "digital marketing" "email me"', 10)]
    for name, q, num in tests:
        try:
            req = urllib.request.Request("https://google.serper.dev/search", data=json.dumps({"q": q, "num": num, "gl": "us"}).encode(),
                                         method="POST", headers={"X-API-KEY": SERPER_KEY, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:
                res = json.load(r).get("organic", [])
            print(f"probe {name}: OK, {len(res)} results, e.g. {[host_of(x.get('link')) for x in res[:4]]}")
        except urllib.error.HTTPError as e:
            print(f"probe {name}: HTTP {e.code} {e.read().decode('utf-8', 'ignore')[:120]}")


def repair():
    """Brings sellers saved by an earlier version up to date before they're emailed (names, system addresses)."""
    leads, n = load("leads.json", []), 0
    for l in leads:
        if l.get("status") != "new":
            continue
        if not clean_email(l.get("email")):
            l["status"], l["skip"] = "skipped", "not the seller's own address"
            n += 1
            continue
        if not is_marketer(l.get("excerpt"), l.get("name"), l.get("course")):
            l["status"], l["skip"] = "skipped", "not a digital marketer"
            n += 1
            continue
        sig = json.dumps(WORDING, sort_keys=True) if WORDING.get("on") else ""
        if sig != l.get("wording_sig", ""):
            l["wording_sig"] = sig
            l["course"] = l.get("course") or ""
            msg = compose(l)
            l["subject"], l["body"], l["messages"], l["by"] = msg["subject"], msg["body"], msg["messages"], msg["by"]
            n += 1
        c = "" if l.get("platform") in LINK_PAGES and l.get("store") == l.get("profile") else tidy_course(l.get("course"))
        nm = re.sub(r"\s*official\s*:.*$", "", l.get("name") or "", flags=re.I).strip()
        if c != l.get("course") or nm != (l.get("name") or ""):
            l["course"], l["name"], l["first"] = c, nm, first_name(nm, l.get("handle"))
            msg = compose(l)
            l["subject"], l["body"], l["messages"], l["by"] = msg["subject"], msg["body"], msg["messages"], msg["by"]
            n += 1
    if n:
        save("leads.json", leads)
        print(f"updated {n} saved sellers")


PAUSED = False
WORDING = {}


def settings():
    """Settings saved in the dashboard (Market tab, Settings), kept encrypted in HQ_STATE under "marketers"."""
    global START, STEP, MAX, HOURS, PAUSED, WORDING
    try:
        import hq_state
        c = hq_state.load().get("marketers") or {}
    except Exception:
        c = {}
    START = int(c.get("start") or START)
    STEP = int(c["step"]) if str(c.get("step", "")).strip() != "" else STEP
    MAX = int(c.get("max") or MAX)
    if isinstance(c.get("hours"), list) and len(c["hours"]) == 2:
        HOURS = [int(c["hours"][0]), int(c["hours"][1])]
    PAUSED = bool(c.get("paused"))
    WORDING = c.get("wording") or {}
    return c


def main():
    a = sys.argv[1:]
    settings()
    if "--reply" not in a and "--probe" not in a:
        repair()
    if "--probe" in a:
        probe()
        return 0
    if "--reply" in a:
        rc = reply(a[a.index("--reply") + 1])
        refresh("marketer reply")
        return rc
    changed = 0
    if "--watch" in a or "--all" in a:
        changed += watch()
    if "--scout" in a:
        changed += scout(int(a[a.index("--scout") + 1]) if a.index("--scout") + 1 < len(a) else 40)
    elif "--all" in a:
        leads = load("leads.json", [])
        waiting = sum(1 for l in leads if l.get("status") == "new")
        cap, _ = cap_today(load("meta.json", {}))
        if waiting < cap * 2:   # keep about two days of sellers ready
            changed += scout(limit=max(20, cap * 2 - waiting + 10), budget=16)
    if "--send" in a or "--all" in a:
        changed += send_share(force="--now" in a)
        try:   # tells the workflow whether to start another run later today (GitHub skips many scheduled runs)
            leads, meta = load("leads.json", []), load("meta.json", {})
            cap, _ = cap_today(meta)
            try:   # no point chaining another run when other tracks used up the shared budget
                import mailbox_ledger
                external = mailbox_ledger.external_count([BOX], exclude_sources={"marketers"})
            except Exception:
                external = 0
            more = not PAUSED and sent_today(leads) + external < cap and not health(leads, dict(meta))
            out = os.getenv("GITHUB_OUTPUT")
            if out:
                open(out, "a").write(f"more={'true' if more else 'false'}\n")
        except Exception as e:
            print(f"next-run check skipped ({type(e).__name__})")
    if changed or LAST_STATUS_CHANGED:
        refresh("marketers" if changed else "marketers status changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
