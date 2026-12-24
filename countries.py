"""Unified excluded-country rule (user rule: markets not ready to pay).

One list for every track: game/VTuber scout, Muse seed batches, general
local-business, marketers, manual send-now and replies. Intake rejects and
send paths refuse. DE/AT/KR consent rules stay separate in their tracks.
"""
import re

EXCLUDED = frozenset("IN PK BD NP LK PH ID EG VN MM KH AF NG GH KE ET UG TZ DZ MA TN ZA".split())
NAMES = {
    "india": "IN", "pakistan": "PK", "bangladesh": "BD", "nepal": "NP",
    "sri lanka": "LK", "philippines": "PH", "indonesia": "ID", "egypt": "EG",
    "vietnam": "VN", "viet nam": "VN", "myanmar": "MM", "burma": "MM",
    "cambodia": "KH", "afghanistan": "AF", "nigeria": "NG", "ghana": "GH",
    "kenya": "KE", "ethiopia": "ET", "uganda": "UG", "tanzania": "TZ",
    "algeria": "DZ", "morocco": "MA", "tunisia": "TN", "south africa": "ZA",
}
TLDS = tuple("." + c.lower() for c in sorted(EXCLUDED)) + (".co.in", ".com.ng", ".co.za", ".com.pk", ".com.ph", ".com.bd", ".com.eg", ".com.vn")
HINTS = re.compile(r"\b(" + "|".join(re.escape(n) for n in NAMES) +
                   r"|lagos|abuja|karachi|lahore|dhaka|manila|jakarta|cairo|accra|nairobi|"
                   r"naija|pinoy|tagalog|filipino|urdu|bangla|bahasa)\b", re.I)


def normalize(country):
    c = str(country or "").strip().lower()
    if c in NAMES:
        return NAMES[c]
    return c.upper()[:2] if len(c) == 2 else ""


def excluded(country="", text="", email="", url=""):
    """True when country/TLD/place hints say excluded market.

    Explicit allowed country wins over weak text hints (a US lead mentioning
    Nigeria is fine); an excluded TLD on email/url always blocks.
    """
    code = normalize(country)
    if code in EXCLUDED:
        return True
    for value in (email, url):
        host = str(value or "").lower().rsplit("@", 1)[-1].split("/")[0]
        if host.endswith(TLDS):
            return True
    if not code and HINTS.search(str(text or "")):
        return True
    return False


def lead_excluded(lead):
    if not isinstance(lead, dict):
        return False
    text = " ".join(str(lead.get(k) or "") for k in
                    ("channel", "name", "game", "latest_title", "angle", "post_title",
                     "snippet", "where", "category", "evidence"))
    return excluded(lead.get("country"), text, lead.get("email"),
                    lead.get("url") or lead.get("website") or lead.get("domain"))
