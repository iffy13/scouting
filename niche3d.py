"""3D niches: the three where buyers pay most per job and show up in public.

  minis     tabletop miniature and 3D-print brands: Kickstarter campaigns, STL shops (Etsy, Cults3D, MyMiniFactory),
            Patreon STL creators. They commission sculpts all the time.
  product   small e-commerce brands in categories where 3D renders replace photo shoots (furniture, lighting, kitchen,
            cosmetics, gadgets): Shopify stores and brand sites.
  vtuber    new and small VTubers and streamers who need a 3D avatar, a mascot or a model refresh (found on YouTube).

For every lead it collects only contact details the person or business published themselves: an email on their site, a
Discord invite, X, Threads, Instagram, TikTok, a WhatsApp link (wa.me) on a business page, or the platform page itself.
Nothing is sent to Discord, WhatsApp or social apps automatically: those come to you as an alert with a message to send.
"""
import re
import urllib.parse

import signals

QUERIES = {
    "minis": [
        ('site:kickstarter.com "miniatures" OR "STL" tabletop 3D printable campaign', "Kickstarter"),
        ('site:patreon.com "STL" miniatures monthly "3D printable"', "Patreon"),
        ('site:cults3d.com OR site:myminifactory.com "miniatures" designer store STL', "STL store"),
        ('site:etsy.com/shop "STL" miniatures OR "3D printable" tabletop', "Etsy"),
        ('"tabletop miniatures" "3D printable" brand "contact us" -fiverr', "Brand site"),
        ('site:kickstarter.com/projects "resin" OR "figures" OR "collectible" miniatures', "Kickstarter"),
        ('"collectible figures" OR "art toys" OR "designer toys" brand "contact us" -amazon -fiverr', "Brand site"),
        ('"wargaming" OR "tabletop" "3D printed" terrain OR miniatures shop "contact us" -etsy.com -amazon', "Brand site"),
    ],
    "aivideo": [   # (search, where found, the kind of business, used in the message)
        ('"powered by shopify" "energy drink" OR beverage OR coffee OR tea brand "contact us"', "Shopify", "drinks"),
        ('"powered by shopify" snacks OR sauce OR "hot sauce" OR chocolate brand "contact us"', "Shopify", "food"),
        ('"powered by shopify" skincare OR haircare OR cosmetics brand "contact us"', "Shopify", "beauty"),
        ('"powered by shopify" supplements OR protein OR wellness brand "contact us"', "Shopify", "wellness"),
        ('"powered by shopify" streetwear OR clothing OR sneakers brand "contact us"', "Shopify", "fashion"),
        ('"powered by shopify" jewelry OR watches OR accessories brand "contact us"', "Shopify", "jewelry and accessories"),
        ('"powered by shopify" gadget OR "phone accessories" OR tech brand "contact us"', "Shopify", "tech"),
        ('"powered by shopify" "pet" OR dog OR cat products brand "contact us"', "Shopify", "pet"),
        ('"powered by shopify" candles OR "home decor" OR kitchen brand "contact us"', "Shopify", "home"),
        ('"powered by shopify" toys OR "baby products" brand "contact us"', "Shopify", "kids"),
        ('restaurant OR cafe OR bakery "order online" "catering" "contact us" -yelp -tripadvisor -doordash -ubereats', "Restaurant site", "restaurant"),
        ('"real estate" agent OR realtor "new listing" "contact me" -zillow -realtor.com -redfin', "Agent site", "real estate"),
        ('"personal trainer" OR "fitness coach" OR gym "online coaching" "contact" -instagram.com', "Coach site", "fitness"),
        ('"download on the app store" startup app "press" OR "contact us" -apple.com -play.google.com', "App site", "app"),
        ('SaaS startup "book a demo" "contact us" product launch -g2 -capterra', "Startup site", "software"),
        ('independent artist "new single" "booking" OR "management" email -spotify.com -apple.com', "Artist site", "music"),
        ('"children\'s book" author "new release" OR "out now" website "contact" -amazon -goodreads', "Author site", "book"),
        ('author "new novel" OR "debut novel" "out now" website "contact" -amazon -goodreads -wikipedia', "Author site", "book"),
        ('"online course" OR "coaching program" creator "work with me" "contact" -udemy -coursera', "Coach site", "course"),
        ('event OR festival OR conference "2027" "sponsors" "contact us" -eventbrite -ticketmaster', "Event site", "event"),
        ('site:kickstarter.com/projects product OR gadget OR design "launching soon" -game -"board game"', "Kickstarter", "product launch"),
        # more buyers (used by the big AI video and 3D scout)
        ('"powered by shopify" perfume OR fragrance OR "body care" brand "contact us"', "Shopify", "beauty"),
        ('"powered by shopify" "coffee roasters" OR "specialty coffee" "contact us"', "Shopify", "drinks"),
        ('"powered by shopify" activewear OR "gym wear" OR yoga brand "contact us"', "Shopify", "fashion"),
        ('"powered by shopify" "hair extensions" OR wigs OR lashes brand "contact us"', "Shopify", "beauty"),
        ('"powered by shopify" "craft beer" OR wine OR spirits OR "non-alcoholic" brand "contact us"', "Shopify", "drinks"),
        ('"powered by shopify" "eco friendly" OR sustainable OR "zero waste" products brand "contact us"', "Shopify", "home"),
        ('"powered by shopify" "outdoor gear" OR camping OR fishing brand "contact us"', "Shopify", "outdoor"),
        ('"powered by shopify" bags OR handbags OR sunglasses brand "contact us"', "Shopify", "jewelry and accessories"),
        ('"powered by shopify" "plant based" OR vegan OR "gluten free" food brand "contact us"', "Shopify", "food"),
        ('"powered by shopify" "golf" OR "tennis" OR "pickleball" brand "contact us"', "Shopify", "sports"),
        ('site:myshopify.com "new collection" OR "new arrivals" brand "contact"', "Shopify", "fashion"),
        ('"medspa" OR "med spa" OR "aesthetics clinic" "book a consultation" "contact us" -yelp -groupon', "Clinic site", "local business"),
        ('dentist OR "dental clinic" "cosmetic dentistry" "book an appointment" "contact us" -yelp -zocdoc', "Clinic site", "local business"),
        ('"luxury" OR "boutique" hotel "book direct" "contact us" -booking.com -expedia -tripadvisor', "Hotel site", "hotel"),
        ('"car dealership" OR "auto detailing" OR "car wrap" "contact us" "get a quote" -yelp -cars.com', "Business site", "local business"),
        ('"wedding venue" OR "event venue" "book a tour" "contact us" -theknot -weddingwire', "Venue site", "event"),
        ('"podcast" "new episode" "sponsor" OR "advertise" "contact" -spotify.com -apple.com', "Podcast site", "podcast"),
        ('"mobile app" startup "seed" OR "pre-seed" "launch" "press" "contact" -crunchbase -linkedin', "Startup site", "app"),
        ('"DJ" OR producer "new EP" OR "new album" "out now" "bookings" email -spotify.com -soundcloud.com', "Artist site", "music"),
        ('"crowdfunding" OR "indiegogo" product "pre-order" "contact us" -kickstarter.com', "Startup site", "product launch"),
    ],
    "vtuber": [   # VTubers about to debut or growing, and VTuber agencies (they also come from YouTube)
        ('vtuber "debut" OR "debuting" "business inquiries" OR "business email" -commissions -fiverr -vgen', "Debut page"),
        ('site:linktr.ee vtuber streamer "business" -commission -commissions', "Linktree"),
        ('"vtuber agency" OR "vtuber group" auditions OR talents "contact" -fiverr', "Agency site"),
        ('site:carrd.co vtuber "business inquiries" -commissions', "Carrd"),
        ('vtuber "model reveal" OR "new model" OR "2.0" debut "business" email -commissions -vgen -fiverr', "Debut page"),
        ('vtuber "pre-debut" OR "coming soon" twitch OR youtube "business inquiries"', "Debut page"),
        ('"vtuber" streamer "sponsorships" OR "brand deals" "contact" -commissions -fiverr', "Streamer site"),
        ('"VRChat" avatar creator OR world OR community "contact" "business" -booth.pm -fiverr', "VRChat site"),
        ('"vtuber agency" OR "vtuber project" "now auditioning" OR "auditions open" 2026', "Agency site"),
        ('site:linktr.ee "vtuber" "business inquiries" OR "business email"', "Linktree"),
    ],
    "characters": [   # game studios and indie devs who need game-ready 3D characters
        ('indie game studio "3D" characters "contact us" -fiverr -artstation.com/artist', "Studio site"),
        ('site:kickstarter.com/projects "video game" "3D" characters OR "character models"', "Kickstarter"),
        ('"indie game" studio unity OR unreal "press kit" "3D" contact -fiverr', "Studio site"),
        ('mobile game studio "3D characters" OR "character art" "contact" -fiverr -upwork', "Studio site"),
        ('indie game "wishlist on steam" "3D" "press" OR "contact" -store.steampowered.com -fiverr', "Studio site"),
        ('"game studio" "we are hiring" OR "outsourcing" "3D artist" OR "character artist" -linkedin -indeed -artstation', "Studio site"),
        ('"metaverse" OR "web3 game" OR "NFT game" "3D characters" OR avatars "contact" -opensea -fiverr', "Studio site"),
        ('"mascot" brand "3D mascot" OR "brand character" "contact us" -fiverr -upwork', "Brand site"),
        ('"animated series" OR "animation studio" indie "3D" characters "contact" -fiverr -imdb', "Studio site"),
        ('site:itch.io "3D" game devlog "characters" "contact" OR "email"', "itch.io"),
        ('"VR game" OR "virtual reality game" studio "3D" "contact us" -fiverr -oculus.com -meta.com', "Studio site"),
        ('"tabletop RPG" OR "board game" "3D" "characters" OR miniatures publisher "contact" -amazon -fiverr', "Publisher site"),
    ],
    "product": [
        ('site:myshopify.com furniture OR lighting OR "home decor" "add to cart"', "Shopify"),
        ('"powered by shopify" furniture OR lamp OR "kitchen" brand "contact us"', "Shopify"),
        ('"wholesale" furniture OR lighting manufacturer catalog "request a quote" -amazon -alibaba', "Manufacturer"),
        ('skincare OR cosmetics brand "our story" "contact us" "powered by shopify"', "Shopify"),
        ('gadget OR "smart home" startup product "pre-order" "contact us" -amazon', "Startup"),
        ('"product design" startup hardware "prototype" "pre-order" OR "launching" "contact" -amazon -alibaba', "Startup"),
        ('"powered by shopify" "water bottle" OR tumbler OR "kitchen gadget" brand "contact us"', "Shopify"),
        ('"powered by shopify" headphones OR speaker OR "phone case" brand "contact us"', "Shopify"),
        ('"powered by shopify" sneakers OR footwear OR watch brand "new release" "contact us"', "Shopify"),
        ('furniture OR "lighting" designer brand "new collection" "trade" OR "contact us" -wayfair -amazon -ikea', "Brand site"),
        ('"packaging" OR "bottle design" beverage startup "launching" "contact us" -alibaba', "Startup"),
    ],
}
SKIP_HOSTS = ("fiverr.com", "upwork.com", "freelancer.com", "amazon.", "alibaba", "aliexpress", "wikipedia", "reddit.com",
              "youtube.com", "facebook.com", "pinterest.", "ikea.com", "wayfair.com", "walmart.com", "target.com")

DISCORD_INVITE = re.compile(r"(?:https?://)?(?:discord\.gg|discord(?:app)?\.com/invite)/([A-Za-z0-9-]{2,32})", re.I)
INSTAGRAM = re.compile(r"instagram\.com/([A-Za-z0-9_.]{2,30})/?(?=[\"'\s?#<]|$)", re.I)
THREADS = re.compile(r"threads\.(?:net|com)/@?([A-Za-z0-9_.]{2,30})", re.I)
TIKTOK = re.compile(r"tiktok\.com/@([A-Za-z0-9_.]{2,30})", re.I)
WHATSAPP = re.compile(r"(?:wa\.me/|api\.whatsapp\.com/send\?phone=)(\+?\d{8,15})", re.I)
X_HANDLE = re.compile(r"(?:twitter|x)\.com/([A-Za-z0-9_]{2,15})(?=[\"'\s/?#<]|$)", re.I)
BAD_HANDLES = {"share", "intent", "home", "search", "i", "p", "explore", "accounts", "reel", "reels", "stories", "tv",
               "hashtag", "about", "privacy", "legal", "help", "login", "signup", "watch"}
CONTACT_PATHS = ("/pages/contact", "/contact", "/contact-us", "/about", "/pages/about-us")


# Christmas and New Year: buyers with a hard deadline this month (used until HOLIDAY_UNTIL)
HOLIDAY_QUERIES = [
    ('restaurant OR cafe "christmas menu" OR "new year\'s eve dinner" "book a table" "contact" -tripadvisor -yelp -opentable', "Restaurant site", "restaurant"),
    ('"new year\'s eve" party OR gala OR countdown 2027 tickets "contact us" -eventbrite -ticketmaster -facebook', "Event site", "event"),
    ('"powered by shopify" "christmas sale" OR "holiday gift guide" OR "black friday" brand "contact us"', "Shopify", "holiday shop"),
    ('independent artist "christmas single" OR "holiday single" OR "christmas song" "out now" "booking" OR "contact" -spotify.com', "Artist site", "music"),
    ('"christmas market" OR "holiday market" OR "winter festival" 2026 vendors "contact us" -facebook', "Event site", "event"),
    ('salon OR spa OR boutique "christmas" "gift card" "book now" "contact us" -yelp -groupon', "Business site", "local business"),
]


def contacts_from_html(html):
    """Every public way to reach the owner that the page itself lists."""
    out = {}
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html or "", flags=re.S | re.I)
    c = signals.extract_contacts(re.sub(r"<[^>]+>", " ", text))
    if c.get("email"):
        out["email"] = c["email"]
    for key, rx in (("discord", DISCORD_INVITE), ("instagram", INSTAGRAM), ("threads", THREADS), ("tiktok", TIKTOK),
                    ("x", X_HANDLE), ("whatsapp", WHATSAPP)):
        for m in rx.findall(html or ""):
            if m.lower() not in BAD_HANDLES:
                out[key] = m
                break
    mails = re.findall(r'mailto:([^"\'?>\s]+)', html or "", re.I)
    if mails and "email" not in out:
        out["email"] = urllib.parse.unquote(mails[0]).lower()
    return out


def contact_line(c, page=""):
    parts = []
    if c.get("email"):
        parts.append(f"email {c['email']}")
    if c.get("discord"):
        parts.append(f"Discord discord.gg/{c['discord']}")
    if c.get("instagram"):
        parts.append(f"Instagram @{c['instagram']}")
    if c.get("threads"):
        parts.append(f"Threads @{c['threads']}")
    if c.get("x"):
        parts.append(f"X @{c['x']}")
    if c.get("tiktok"):
        parts.append(f"TikTok @{c['tiktok']}")
    if c.get("whatsapp"):
        parts.append(f"WhatsApp (listed on their site) {c['whatsapp']}")
    if not parts and page:
        parts.append(f"message them on the page: {page}")
    return " | ".join(parts)


OFFER = {
    "minis": "My team and I sculpt tabletop miniatures and 3D-print-ready STLs (heroes, monsters, bases), supported and tested for resin.",
    "product": "My team and I make photoreal 3D product renders and short product animations, so new products and colourways don't need a photo shoot.",
    "vtuber": "My team and I make 3D VTuber models, rigged and ready for VSeeFace and VTube Studio, plus mascots and emotes.",
    "characters": "My team and I make game-ready 3D characters: modelled, textured and rigged for Unity, Unreal and Roblox, plus their animations.",
    "aivideo": "We make AI video for {category}: UGC-style creator ads, product spots and short cinematic or animated stories, without a film shoot.",
}
ASK = {
    "minis": "Are you commissioning sculpts for your next release?",
    "product": "Would renders be useful for your next launch or for the products you haven't shot yet?",
    "vtuber": "Is a 3D model or a model refresh on your list?",
    "characters": "Are you looking for help with characters for your current game?",
    "aivideo": "Would a few video ads be useful for your next campaign?",
}


AIV_FOR = {"drinks": "drinks brands", "food": "food brands", "beauty": "beauty brands", "wellness": "wellness brands",
           "fashion": "fashion brands", "jewelry and accessories": "jewelry and accessory brands", "tech": "tech brands",
           "pet": "pet brands", "home": "home brands", "kids": "kids' brands", "restaurant": "restaurants", "real estate": "property listings",
           "fitness": "coaches and gyms", "app": "apps", "software": "software launches", "music": "artists",
           "book": "authors", "course": "course creators", "event": "events", "product launch": "product launches",
           "holiday shop": "brands", "local business": "local businesses", "channel": "YouTube channels"}


# What we offer and ask, per kind of business (products get UGC ads and spots; authors get trailers, and so on)
AIV_OFFER = {   # plain, personal wording: no ad-speak ("stop the scroll", "UGC", "cinematic"), which pushes email into Promotions
    "book": ("My team and I make short video trailers for books, using AI, for authors to share on social and their book page.",
             "Is a trailer something you've thought about for your next release? You can see some of our recent work in the link below."),
    "music": ("My team and I make music videos and visualizers for independent artists, using AI, without a video shoot.",
              "Is a video planned for your next single? You can see some of our recent work in the link below."),
    "restaurant": ("My team and I make short videos for restaurants with AI: dishes, specials and the feel of the place.",
                   "Would short videos be useful for your page? Our recent work is in the portfolio link below."),
    "real estate": ("My team and I turn listing photos into short tour-style videos, using AI.",
                    "Would listing videos be useful for you? You can see some of our recent work in the link below."),
    "app": ("My team and I make short promo videos for apps, using AI.",
            "Is a promo video on your list for the app? Our recent work is in the portfolio link below."),
    "software": ("My team and I make short launch and explainer videos for software, using AI.",
                 "Is a launch video planned? You can see some of our recent work in the link below."),
    "event": ("My team and I make short teaser and announcement videos for events, using AI.",
              "Would a teaser be useful for the next one? Our recent work is in the portfolio link below."),
    "course": ("My team and I make short promo videos for courses and coaching programs, using AI.",
               "Would a video help your next launch? You can see some of our recent work in the link below."),
    "fitness": ("My team and I make short videos for coaches and gyms, using AI.",
                "Would a few short videos be useful? Our recent work is in the portfolio link below."),
    "podcast": ("My team and I make short video clips and trailers for podcasts, using AI.",
                "Would short clips be useful for the show? You can see some of our recent work in the link below."),
    "channel": ("My team and I make AI visuals for faceless YouTube channels: b-roll, animated scenes and Shorts, so you can keep posting every day without filming.",
                "Would extra visuals or Shorts help your daily uploads? You can see some of our recent work in the link below."),
    "hotel": ("My team and I make short videos for hotels, using AI, from the photos you already have.",
              "Would a few short videos be useful? Our recent work is in the portfolio link below."),
}
AIV_DEFAULT = ("My team and I make short product videos for {what}, using AI, without a film shoot.",
               "Are videos for your products something you're planning? You can see some of our recent work in the link below.")

# What a business's name or address must show before the email names its line of work. The category comes from the search
# that found the page, and a search can return a page of another kind (a Christmas market for an author search).
CATEGORY_WORDS = {
    "book": r"book|author|novel|writer|publish|story|stories|poet",
    "music": r"music|band|singer|rapper|artist|records|\bdj\b|producer|sound|beats",
    "restaurant": r"restaurant|cafe|caf\u00e9|bakery|kitchen|grill|pizza|bistro|diner|eatery|catering|food|bar\b",
    "real estate": r"real ?estate|realty|realtor|homes|properties|property",
    "app": r"\bapp\b|apps|mobile",
    "software": r"software|saas|\bai\b|labs|tech|cloud|data|platform",
    "event": r"event|festival|fest\b|conference|summit|expo|market|fair|gala|party|concert",
    "course": r"course|academy|coach|coaching|school|learn|training|masterclass",
    "fitness": r"fitness|gym|coach|training|yoga|pilates|crossfit|strength|athlet",
    "podcast": r"podcast|show|radio|episode",
    "hotel": r"hotel|resort|inn\b|lodge|suites|stay|villa|b&b",
    "local business": r"spa|salon|clinic|dental|dentist|med ?spa|aesthetic|auto|car|detailing|venue|studio|boutique",
}


def category_for(name, url, category):
    """The category to pitch, checked against the business's name and address: the saved one when they agree,
    else the first one they do match, else a general pitch."""
    import re as _re
    text = f"{name} {url}".lower()
    if category not in CATEGORY_WORDS or _re.search(CATEGORY_WORDS[category], text):
        return category
    for c, w in CATEGORY_WORDS.items():
        if _re.search(w, text):
            return c
    return ""


def aiv_pitch(category):
    offer, ask = AIV_OFFER.get(category, AIV_DEFAULT)
    return offer.replace("{what}", AIV_FOR.get(category, "brands")), ask


def dm_text(lead, link):
    who = lead.get("name") or "there"
    seen_on = lead.get("where") or "online"
    if lead.get("niche") == "aivideo":
        offer, ask = aiv_pitch(lead.get("category"))
        where = "your website" if seen_on.endswith("site") else seen_on
        return f"Hi {who}, came across your {lead['niche_label']} on {where}. {offer} My work: {link}. {ask}"
    return (f"Hi {who}, came across your {lead['niche_label']} on {seen_on}. {OFFER[lead['niche']].replace('{category}', AIV_FOR.get(lead.get('category'), 'brands'))} "
            f"My work: {link}. {ASK[lead['niche']]}")


def lead_from_result(item, niche, where, category=""):
    link = item.get("link", "")
    host = urllib.parse.urlparse(link).netloc.lower().replace("www.", "")
    if not link or any(h in host for h in SKIP_HOSTS):
        return None
    title = re.sub(r"\s*[|\-–]\s*(Etsy|Patreon|Kickstarter|Cults|MyMiniFactory|Shopify).*$", "", item.get("title", ""), flags=re.I).strip()
    return {"niche": niche, "where": where, "name": title[:60], "url": link, "host": host, "snippet": item.get("snippet", "")[:240],
            "niche_label": {"minis": "miniatures", "product": "products", "vtuber": "channel", "characters": "game", "aivideo": {"music": "music", "book": "book", "restaurant": "restaurant", "real estate": "listings", "app": "app", "software": "product", "event": "event", "course": "course", "fitness": "coaching"}.get(category, "brand")}[niche],
            "category": category, "key": f"3d:{niche}:{link.split('?')[0]}"}


def enrich(lead, fetch):
    """Reads the page and, for brand sites, the contact page, for published contacts. fetch(url) -> html or raises."""
    c = {}
    try:
        c.update(contacts_from_html(fetch(lead["url"])))
    except Exception as e:
        lead["fetch_error"] = getattr(e, "code", type(e).__name__)
    platform = any(p in lead["host"] for p in ("etsy.com", "patreon.com", "kickstarter.com", "cults3d.com", "myminifactory.com"))
    if not c.get("email") and not platform:
        base = f"{urllib.parse.urlparse(lead['url']).scheme}://{urllib.parse.urlparse(lead['url']).netloc}"
        for path in CONTACT_PATHS:
            try:
                more = contacts_from_html(fetch(base + path))
            except Exception:
                continue
            for k, v in more.items():
                c.setdefault(k, v)
            if c.get("email"):
                break
    lead["contacts"] = c
    lead["email"] = c.get("email", "")
    return lead
