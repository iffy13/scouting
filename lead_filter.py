"""
Keeps articles, directories, marketplaces, giant brands and government sites out of your leads.
Only real, individual businesses should be shortlisted.

  python lead_filter.py clean     re-checks leads already in your database that were not emailed yet,
                                  marks the junk ones as skipped and removes junk emails, putting the
                                  business's own address first
"""
import json
import re
import sys
import unicodedata
from typing import Dict, Iterable, List, Optional
from urllib.parse import urlparse

GIANTS = (
    "amazon.", "noon.com", "ubereats", "glovo", "deliveroo", "talabat", "careem", "jumia", "alibaba", "aliexpress",
    "ebay.", "shopify.com", "wix.com", "etsy.com", "walmart.", "temu.", "shein.", "zalando", "booking.com",
    "airbnb", "expedia", "justeat", "foodpanda", "doordash", "grubhub", "menuintegrado", "olx.", "dubizzle",
    "wikipedia", "forbes.", "medium.com", "pinterest", "f6s.com", "crunchbase", "apple.com", "google.",
    "lazada.", "shopee.", "zalora.", "ubuy.", "statista.", "mordorintelligence", "centrepointstores", "extra.com",
    "xcite.com", "rotorooter", "mrrooter", "mdec.my", "houzz.", "archdaily", "dezeen", "behance.", "dribbble",
    "propertyfinder", "bayut", "zillow", "realtor.com", "realestate.com.au", "domain.com.au", "99acres", "magicbricks",
    "property24", "privateproperty", "propertypro", "archello", "homify", "carrefour", "ikea.", "jarir.com", "sharafdg", "luluhypermarket",
)
# Businesses that sell websites or shop software. They show up for "ecommerce store" but they are vendors, not buyers.
VENDOR_PATTERNS = [
    r"\bwebsite (development|design|builder)\b", r"\bweb (design|development)\b", r"\becommerce (solutions?|platform|website)\b",
    r"\bdigital (marketing )?agency\b", r"\bhosting\b", r"\bshopping cart software\b",
]
PUBLISHER_WORDS = (
    "tips", "diary", "planner", "handbook", "tools", "guide", "blog", "news", "magazine", "leads", "wmtips",
    "review", "ranking", "directory", "compare", "listing", "yellowpages", "business-list",
)
TITLE_PATTERNS = [
    r"^\d+\+?\s.*\b(apps|websites|companies|sites|platforms|stores|shops|agencies|ways|things|tips|services|restaurants|clinics|brands|tools|places|delivery|market)\b",
    r"\b(top|best)\s+\d*\s*\w*",                    # "Top 10", "Best ..."
    r"\blist of\b", r"\bguide\b", r"\bhow to\b", r"\bvs\.?\b", r"\breviews?\b", r"\branking",
    r"\b(apps|websites|companies|sites|platforms|stores|shops|agencies)\s+(in|for|near)\b",
    r"\bmarket share\b", r"\bdirectory\b",
    # trade bodies and lists of members, not a business that buys
    r"\bassociations?\b", r"\bfederation\b", r"\bcouncil\b", r"\bchamber of commerce\b", r"\bguild\b",
    r"\bby (province|state|city|region|territory)\b", r"\bnear me\b", r"\bonline shopping\b", r"\bin (the )?(uae|dubai|italy|portugal|spain|germany|uk)\s*(&|and|\(|for|\d{4})",
]
GOV_EDU = (".gov", ".gob.", ".edu", ".ac.", "u.ae", ".mil")
# Page titles that are not a business name (offers/cleaner.py swaps them for the domain name)
BAD_NAMES = {"home", "homepage", "home page", "welcome", "index", "contact", "contact us", "about", "about us", "untitled", "page not found", "official website", "official site"}
PLACES = (
    "australia", "oman", "bahrain", "uae", "united arab emirates", "dubai", "abu dhabi", "saudi arabia", "riyadh", "jeddah",
    "qatar", "doha", "kuwait", "singapore", "malaysia", "kuala lumpur", "united states", "usa", "canada", "new zealand",
    "ireland", "united kingdom", "uk", "london", "italy", "spain", "portugal", "germany", "netherlands",
    "mexico", "méxico", "cdmx", "brasil", "brazil", "colombia", "bogotá", "argentina", "chile", "são paulo",
)
LIST_NAME_PATTERNS = [
    r"^\d+\+?\s+\w+",                                                  # "10 Electricians ...", "25 best ..."
    r"\b(companies|dealerships|electricians|plumbers|clinics|salons|agencies|contractors)\b.*\bin\s+(the\s+)?(" + "|".join(PLACES) + r")\b",
    # Spanish and Portuguese lists and directories: "Las 10 mejores clínicas...", "Melhores imobiliárias em..."
    r"\b(mejores|melhores|directorio|diretório|guía de|guia de|ranking)\b",
    r"^(las|los|as|os)\s+\d+\b",
]
# URL paths that belong to lists, directories and location landing pages, not a business home page
LIST_URL_PATTERNS = [
    r"/listicles?/", r"/top-\d*", r"/best-", r"/top-agencies/", r"/directory/", r"/companies/", r"/list-of-",
    r"-in-(" + "|".join(p.replace(" ", "-") for p in PLACES) + r")(/|$|-)", r"/\d+-[a-z]+-in-",
    r"/mejores-", r"/melhores-", r"/directorio/", r"/diretorio/",
]
FREE_MAIL = ("gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com")
# Font and theme credits that sit in page code, not real contacts
CREDIT_EMAILS = ("impallari", "rfuenzalida", "sorkin", "typemade", "huertatipografica", "cyreal", "example.com", "domain.com", "sentry")
EMAIL_SHAPE = re.compile(r"^[a-z0-9][a-z0-9._%+-]*@(?:[a-z0-9-]+\.)+[a-z]{2,24}$")

# ---------------------------------------------------------------- wrong-country and platform leads
# A Maps search for "restaurante en León" can return León, Spain while the lead is saved as Mexico.
# The stored country is only what we asked for, so the domain itself has to agree with it: a country-code
# domain (.es, .com.mx, .co.uk) belonging to another country means the lead is not where we think it is,
# and it must be dropped at scrape time and refused again at send time (for leads saved before this check).
# Generic endings (.com, .net, .org, ...) say nothing about country and are always kept.

# Every ISO country-code TLD, plus .uk (Britain's other ending), .eu and the legacy .su.
CC_TLDS = set((
    "ad ae af ag ai al am ao aq ar as at au aw ax az ba bb bd be bf bg bh bi bj bl bm bn bo bq br bs bt bv bw by bz "
    "ca cc cd cf cg ch ci ck cl cm cn co cr cu cv cw cx cy cz de dj dk dm do dz ec ee eg eh er es et eu fi fj fk fm "
    "fo fr ga gb gd ge gf gg gh gi gl gm gn gp gq gr gs gt gu gw gy hk hm hn hr ht hu id ie il im in io iq ir is it "
    "je jm jo jp ke kg kh ki km kn kp kr kw ky kz la lb lc li lk lr ls lt lu lv ly ma mc md me mf mg mh mk ml mm mn "
    "mo mp mq mr ms mt mu mv mw mx my mz na nc ne nf ng ni nl no np nr nu nz om pa pe pf pg ph pk pl pm pn pr ps pt "
    "pw py qa re ro rs ru rw sa sb sc sd se sg sh si sj sk sl sm sn so sr ss st su sv sx sy sz tc td tf tg th tj tk "
    "tl tm tn to tr tt tv tw tz ua ug uk um us uy uz va vc ve vg vi vn vu wf ws ye yt za zm zw"
).split())
# Country codes sold worldwide as generic endings (tech .io/.ai, .me, .tv, .cc). A .io site saved as Spain is
# far more likely a Spanish startup than an Anguilla business, so these never prove a wrong country.
GENERIC_CC_TLDS = {"io", "ai", "me", "tv", "cc"}
# .co is Colombia, but also sold as a generic "company" ending. Outside Latin America and Iberia a .co lead is
# usually that generic use, so it is kept; saved as Mexico/Argentina/Chile/Spain/... it is exactly the
# wrong-country pattern this check exists for (a Colombian business in a Spanish-language search), so it blocks.
CO_AMBIGUOUS_FOR = {
    "MX", "AR", "CL", "PE", "BR", "UY", "PY", "BO", "EC", "VE", "GT", "CR", "PA", "DO", "HN", "NI", "SV", "CU",
    "ES", "PT",
}
EU_COUNTRIES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU",
    "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}
SECOND_LEVEL = {"com", "co", "org", "net", "gov", "gob", "edu", "ac", "or", "ne", "go", "mil"}

COUNTRY_NAMES: Dict[str, str] = {
    "US": "United States", "GB": "United Kingdom", "CA": "Canada", "AU": "Australia", "NZ": "New Zealand",
    "IE": "Ireland", "NO": "Norway", "SE": "Sweden", "DK": "Denmark", "FI": "Finland", "IS": "Iceland",
    "CH": "Switzerland", "DE": "Germany", "NL": "Netherlands", "AT": "Austria", "BE": "Belgium",
    "LU": "Luxembourg", "FR": "France", "MC": "Monaco", "LI": "Liechtenstein", "ES": "Spain", "IT": "Italy",
    "PT": "Portugal", "GR": "Greece", "CY": "Cyprus", "MT": "Malta", "EE": "Estonia", "PL": "Poland",
    "CZ": "Czech Republic", "LT": "Lithuania", "LV": "Latvia", "SK": "Slovakia", "SI": "Slovenia",
    "HU": "Hungary", "HR": "Croatia", "RO": "Romania", "BG": "Bulgaria",
    "AE": "United Arab Emirates", "SA": "Saudi Arabia", "QA": "Qatar", "KW": "Kuwait", "BH": "Bahrain",
    "OM": "Oman", "SG": "Singapore", "HK": "Hong Kong", "JP": "Japan", "KR": "South Korea", "TW": "Taiwan",
    "MY": "Malaysia", "TH": "Thailand", "PH": "Philippines", "IN": "India", "NG": "Nigeria", "GH": "Ghana",
    "KE": "Kenya", "ZA": "South Africa", "MX": "Mexico", "BR": "Brazil", "CO": "Colombia", "AR": "Argentina",
    "CL": "Chile", "PE": "Peru", "UY": "Uruguay", "PY": "Paraguay", "BO": "Bolivia", "EC": "Ecuador",
    "VE": "Venezuela", "GT": "Guatemala", "CR": "Costa Rica", "PA": "Panama", "DO": "Dominican Republic",
}
_COUNTRY_ALIASES = {
    "usa": "US", "united states of america": "US", "america": "US", "uk": "GB", "great britain": "GB",
    "britain": "GB", "england": "GB", "scotland": "GB", "wales": "GB", "uae": "AE", "emirates": "AE",
    "espana": "ES", "mexico": "MX", "brasil": "BR", "czechia": "CZ", "holland": "NL", "korea": "KR",
    "republic of korea": "KR", "viet nam": "VN", "vietnam": "VN", "russia": "RU", "iran": "IR",
    "syria": "SY", "laos": "LA", "moldova": "MD", "tanzania": "TZ", "venezuela": "VE",
}


def _fold(text: str) -> str:
    """Lowercase without accents, so México/España match mexico/espana."""
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().strip().lower()


def normalize_country(value: Optional[str]) -> Optional[str]:
    """'MX', 'Mexico', 'México', 'Mexico (MX)' -> 'MX'; 'UK' -> 'GB'. None when it cannot be told."""
    raw = str(value or "").strip()
    if not raw:
        return None
    paren = re.search(r"\(([A-Za-z]{2})\)", raw)
    candidates = [paren.group(1)] if paren else []
    candidates += re.split(r"[\s\-_/|,]+", raw)
    for cand in candidates:
        code = cand.strip().upper()
        if len(code) == 2 and code.isalpha():
            code = "GB" if code == "UK" else code
            if code.lower() in CC_TLDS or code == "EU":
                return code
    folded = _fold(raw)
    if folded in _COUNTRY_ALIASES:
        return _COUNTRY_ALIASES[folded]
    for code, name in COUNTRY_NAMES.items():
        if folded == _fold(name):
            return code
    return None


def normalize_host(value: Optional[str]) -> str:
    """The bare host of a domain, website URL or email address: no scheme, www, port, path or trailing dot.
    '' when there is no recognisable host. This is what stops example.es:8080 or example.es/ slipping past."""
    v = str(value or "").strip().strip(".,;:<>\"'()[]").lower()
    if not v:
        return ""
    if "://" in v:
        host = urlparse(v).hostname or ""
    else:
        host = v.split("/")[0].split("?")[0].split("#")[0].rsplit("@", 1)[-1]
        if host.startswith("["):  # an IP literal is never a business domain we can place
            return ""
        host = host.split(":")[0]
    host = host.strip().strip(".")
    if host.startswith("www."):
        host = host[4:]
    labels = [part for part in host.split(".") if part]
    if len(labels) < 2 or any(not all(ch.isalnum() or ch == "-" for ch in part) for part in labels):
        return ""
    return ".".join(labels)


def _core_label(host: str) -> str:
    """The label that names the business: 'rappi' in rappi.cl, www.rappi.com.mx and shop.rappi.com alike."""
    labels = host.split(".")
    if len(labels) >= 3 and labels[-2] in SECOND_LEVEL and labels[-1] in CC_TLDS:
        return labels[-3]
    return labels[-2] if len(labels) >= 2 else ""


# Delivery platforms, marketplaces and link-in-bio pages that show up as a business's "website" on Maps.
# Matched on the core label, so rappi.cl and rappi.com.mx are caught but a real business called
# "Rappioli" (rappioli.com) or "notrappi.com" is not.
PLATFORM_LABELS = {
    "rappi", "pedidosya", "ifood", "mercadolibre", "mercadolivre", "didiglobal", "linktr", "taplink",
    "glovo", "deliveroo", "foodpanda", "talabat", "careem", "ubereats", "doordash", "grubhub", "justeat",
    "zomato", "swiggy", "wolt", "menulog", "lieferando", "menuintegrado", "seamless", "caviar",
}
PLATFORM_HOSTS = {
    "linktr.ee", "linktree.com", "beacons.ai", "bio.link", "taplink.cc", "linkin.bio", "campsite.bio",
    "allmylinks.com", "solo.to", "didiglobal.com", "didifood.com", "glovoapp.com", "justeattakeaway.com",
    "takeaway.com", "bolt.eu", "foodora.com", "hungerstation.com", "mrsool.co", "jahez.net",
}


def platform_reason(value: Optional[str]) -> Optional[str]:
    """Reason when this domain/website/email sits on a delivery platform or link-in-bio page, else None."""
    host = normalize_host(value)
    if not host:
        return None
    if host in PLATFORM_HOSTS or any(host.endswith("." + p) for p in PLATFORM_HOSTS):
        return "delivery platform or link-in-bio page, not the business's own website"
    if _core_label(host) in PLATFORM_LABELS:
        return "delivery platform or link-in-bio page, not the business's own website"
    return None


def host_country_code(value: Optional[str]) -> Optional[str]:
    """'ES' for example.es and example.com.es, 'GB' for example.co.uk and example.uk, None for .com/.io-style
    endings that carry no country. (.io/.ai/.me/.tv/.cc do return their code; wrong_country_reason treats
    them as generic.)"""
    host = normalize_host(value)
    if not host:
        return None
    tld = host.rsplit(".", 1)[-1]
    if tld not in CC_TLDS:
        return None
    return "GB" if tld == "uk" else tld.upper()


def wrong_country_reason(country: Optional[str], *values: Optional[str]) -> Optional[str]:
    """Reason when any domain/website/email carries another country's code ending than `country`, else None.

    Fails closed: an unknown stored country with a country-code domain blocks, because we cannot tell the
    lead is not in a careful region. Scrapers always pass the country they searched, so this only bites
    stored leads whose country was never recorded. A value with no recognisable host also blocks."""
    code = normalize_country(country)
    for value in values:
        if not str(value or "").strip():
            continue
        host = normalize_host(value)
        if not host:
            return "no recognisable domain, so the country cannot be checked"
        cc = host_country_code(host)
        if not cc or cc == code:
            continue
        if cc == "EU" and code in EU_COUNTRIES:
            continue
        if cc.lower() in GENERIC_CC_TLDS:
            continue
        if cc == "CO" and code is not None and code not in CO_AMBIGUOUS_FOR:
            continue  # generic ".co = company" use outside Latin America/Iberia, see CO_AMBIGUOUS_FOR
        if code is None:
            return f"country unknown but the domain is .{cc.lower()}, so it cannot be emailed safely"
        return f"wrong country: .{cc.lower()} domain saved as {code}"
    return None


def lead_blocker_reason(lead: Dict, emails: Optional[Iterable[str]] = None) -> Optional[str]:
    """Send-time gate for one stored lead: platform website, wrong-country domain/website, or junk verdict.
    Email addresses are checked separately by the caller, because one bad address should not kill a lead
    that has a good one; pass `emails` only to also require at least one address that passes."""
    for value in (lead.get("domain"), lead.get("website")):
        why = platform_reason(value)
        if why:
            return why
    why = wrong_country_reason(lead.get("country"), lead.get("domain"), lead.get("website"))
    if why:
        return why
    service_id = lead.get("service_id")
    junk = (service_junk_reason(service_id, lead.get("name"), lead.get("domain"), lead.get("website"))
            if service_id else junk_reason(lead.get("name"), lead.get("domain"), lead.get("website")))
    if junk:
        return f"junk lead: {junk}"
    if emails is not None:
        usable = [e for e in emails if not email_blocker_reason(lead.get("country"), e)]
        if emails and not usable:
            return email_blocker_reason(lead.get("country"), list(emails)[0])
    return None


def email_blocker_reason(country: Optional[str], email: Optional[str]) -> Optional[str]:
    """Reason when this one address must not be emailed for a lead saved as `country`, else None."""
    return platform_reason(email) or wrong_country_reason(country, email)


def junk_reason(name: Optional[str], domain: Optional[str], website: Optional[str] = None) -> Optional[str]:
    """Returns a short reason when this is not an individual business, otherwise None."""
    d = normalize_host(domain) or normalize_host(website)
    n = (name or "").strip().lower()
    why = platform_reason(domain) or platform_reason(website)
    if why:
        return why
    if any(g in d for g in GIANTS):
        return "big brand or marketplace"
    if any(d.endswith(g) or g in d for g in GOV_EDU):
        return "government or school site"
    host_first = d.split(".")[0] if d else ""
    if any(w in host_first or w in d for w in PUBLISHER_WORDS):
        return "article, blog or directory site"
    for pat in TITLE_PATTERNS + LIST_NAME_PATTERNS:
        if re.search(pat, n):
            return "looks like a list or article"
    for pat in VENDOR_PATTERNS:
        if re.search(pat, n):
            return "sells websites or software, not a buyer"
    path = (website or "").lower().split("://", 1)[-1]
    path = path[path.find("/"):] if "/" in path else ""
    for pat in LIST_URL_PATTERNS:
        if re.search(pat, path):
            return "list, directory or location page, not a business home page"
    if len(n) < 3:
        return "no clear business name"
    return None


def service_junk_reason(service_id: str, name: Optional[str], domain: Optional[str], website: Optional[str] = None) -> Optional[str]:
    """junk_reason plus the extra rules of one service (render_3d also skips render studios and software)."""
    why = junk_reason(name, domain, website)
    if service_id == "lead_gen":
        # agencies and web designers are BUYERS of lead lists, so the "sells websites" rule does not apply here
        if why and why != "sells websites or software, not a buyer":
            return why
        import leadgen
        return leadgen.leadgen_junk_reason(name, domain)
    if why or service_id != "render_3d":
        return why
    import render3d
    return render3d.render3d_junk_reason(name, domain)


def _root(domain: str) -> str:
    d = normalize_host(domain)
    parts = d.split(".")
    # keep the last 3 labels for two-part country suffixes like .com.au, .co.uk, .com.om
    if len(parts) >= 3 and parts[-2] in ("com", "co", "org", "net", "gov", "edu", "ac"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def clean_emails(emails: Iterable[str], domain: Optional[str]) -> List[str]:
    """Drops parse junk (leaflet@1.9.4, wght@, bootstrap@5.3.2), government addresses and font credits.
    Orders what is left: same domain as the website first, then free mail found on the site, then the rest,
    because the send step uses the first email."""
    site = _root(domain or "")
    ranked = []
    for e in emails or []:
        e = (e or "").strip().lower().strip(".,;:")
        if not EMAIL_SHAPE.match(e) or any(c in e for c in CREDIT_EMAILS):
            continue
        host = e.split("@", 1)[1]
        if any(g in host for g in GOV_EDU):
            continue
        rank = 0 if site and _root(host) == site else 1 if host in FREE_MAIL else 2
        if e not in [x for _, x in ranked]:
            ranked.append((rank, e))
    return [e for _, e in sorted(ranked, key=lambda t: t[0])]


def clean_existing():
    from db import get_connection
    from scout import init_scout_tables

    init_scout_tables()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, service_id, name, domain, website, country, status, emails_json FROM scout_leads WHERE status IN ('new','shortlisted','approved')"
        ).fetchall()
        removed = fixed = 0
        for r in rows:
            # Wrong-country and platform leads saved before those checks existed are skipped here too,
            # not only refused at send time.
            why = (service_junk_reason(r["service_id"], r["name"], r["domain"], r["website"])
                   or wrong_country_reason(r["country"], r["domain"], r["website"]))
            if why:
                conn.execute("UPDATE scout_leads SET status='skipped' WHERE id=?", (r["id"],))
                print(f"skipped #{r['id']} {r['name']} ({r['domain']}): {why}")
                removed += 1
                continue
            old = json.loads(r["emails_json"] or "[]")
            new = clean_emails([e for e in old if not email_blocker_reason(r["country"], e)], r["domain"])
            if new != old:
                conn.execute("UPDATE scout_leads SET emails_json=? WHERE id=?", (json.dumps(new), r["id"]))
                print(f"emails #{r['id']} {r['name']}: {', '.join(old)} -> {', '.join(new) or '(none left)'}")
                fixed += 1
        conn.commit()
    print(f"\nChecked {len(rows)} leads, marked {removed} as skipped, cleaned emails on {fixed}, {len(rows) - removed} kept.")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "clean":
        clean_existing()
    else:
        print(__doc__)
