"""Spam + tone checker for outbound variants and AI first-message templates.

Every compose variant (subject, body) and every AI first-message template
rendered with fixture leads must score below FAIL_THRESHOLD, otherwise the
build fails (see test_spam_score.py). Protecting the mailboxes is the
priority: a spammy or pushy variant must never reach a send path.

Tone rule (Samuel, 2026-12-24): offer, don't tell them they need it. No
pressure, nothing pressed against their neck. Ask if it would help.
Presumptive need claims ("you are looking for...", "you need...") fail,
unless the buyer said it themselves (reply drafts mirror their words and
are not scored here; this gate is for first outreach).

Length rule: first messages stay short, 25-75 words.

Score: 0 = clean. Weighted penalties:
  spam trigger word +40 each (cap 80), presumptive need claim +40,
  AI word +15, shortener +50, each link beyond 1 +30,
  ALL-CAPS word +10 (cap 30), caps ratio >0.3 +25,
  excess punctuation +15, em dash/double space +10, subject >60 +10,
  body words outside 25-75 +15, missing opt-out +40, HTML +30,
  money/price claim +20, exclamation in subject +10.
FAIL_THRESHOLD = 10 (any single violation fails; clean variants score 0).
"""
import re

FAIL_THRESHOLD = 10
MAX_FIRST_WORDS = 75
MIN_FIRST_WORDS = 25

# Bare "offer" is fine ("I offer 3D models... would that help?"); only
# salesy compounds count. Same for "deal" on its own.
SPAM_TRIGGERS = re.compile(
    r"\b(free|guarantee[d]?|discount|limited time|act now|click here|buy now|cheap|"
    r"risk[- ]free|winner|urgent|100%|cash|earn money|make money|no cost|special offer|"
    r"best price|lowest price|order now|subscribe now|congratulations|prize|bonus|"
    r"gratis|gratuit|garantizado|descuento|desconto|urgente)\b", re.I)
# Offer, don't presume: never tell a cold lead what they need or are looking for.
PRESUMPTIVE = re.compile(
    r"\byou (are|'re) looking for\b|\byou need\b|\byou'll need\b|"
    r"\byour (channel|page|store|site|business|game|stream) needs\b|"
    r"\bstill need\b|\benhance your\b|\btake (it|your \w+) to the next level\b|"
    r"\bholding (it|that|you) back\b|\bslowing down your\b|\byou (are|'re) missing out\b", re.I)
AI_WORDS = re.compile(r"\b(delve|leverage|landscape|tapestry|furthermore|moreover|"
                      r"game[- ]changer|cutting[- ]edge|seamless|robust|elevate|unlock)\b", re.I)
SHORTENERS = re.compile(r"\b(bit\.ly|tinyurl\.com|t\.co|goo\.gl|ow\.ly|is\.gd|buff\.ly|rebrand\.ly|shorturl\.at)\b", re.I)
URL_RE = re.compile(r"https?://\S+|www\.\S+|\b[\w-]+\.(?:site|com|io|co|net|org)(?:/\S*)?", re.I)
OPT_OUT_RE = re.compile(
    r"won'?t (email|write|follow|message)|reply (no|stop)|not (relevant|for you)|let me know and i|"
    r"no te escribo|não escrevo|non ti scriverò|je ne vous écrirai|ご不要|以後ご連絡はいたしません", re.I)
MONEY_RE = re.compile(r"\$\s?\d|\b\d+\s?(usd|dollars|euros)\b", re.I)
CAPS_OK = {"VTUBER", "UEFN", "ROBLOX", "MINECRAFT", "STEAM", "DISCORD", "YOUTUBE", "TIKTOK", "R6", "R15", "STL", "UGC", "AI", "3D", "2D"}


def word_count(body):
    words = len(re.findall(r"\w+", body or ""))
    cjk = len(re.findall(r"[぀-ヿ一-鿿가-힯]", body or ""))
    if cjk > 40:
        words = 25 + cjk // 4   # Japanese has no spaces: about 3 to 4 characters make one word
    return words


def spam_score(subject, body):
    """Return (score:int, reasons:list[str])."""
    subject, body = subject or "", body or ""
    text = f"{subject}\n{body}"
    score, reasons = 0, []

    triggers = SPAM_TRIGGERS.findall(text)
    if triggers:
        score += min(80, 40 * len(triggers)); reasons.append(f"spam trigger: {sorted(set(t.lower() for t in triggers))}")
    presume = PRESUMPTIVE.findall(text)
    if presume:
        score += 40; reasons.append("presumptive need claim (offer, don't tell them they need it)")
    ai = AI_WORDS.findall(text)
    if ai:
        score += 15 * len(ai); reasons.append(f"AI word: {sorted(set(a.lower() for a in ai))}")
    if SHORTENERS.search(text):
        score += 50; reasons.append("link shortener")
    urls = URL_RE.findall(body)
    if len(urls) > 1:
        score += 30 * (len(urls) - 1); reasons.append(f"{len(urls)} links, max 1")
    caps_words = [w for w in re.findall(r"\b[A-Z]{4,}\b", text) if w not in CAPS_OK]
    if caps_words:
        score += min(30, 10 * len(caps_words)); reasons.append(f"ALL CAPS: {caps_words[:5]}")
    letters = [c for c in text if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.3:
        score += 25; reasons.append("caps ratio > 0.3")
    if re.search(r"[!?]{2,}|\.{4,}", text):
        score += 15; reasons.append("excess punctuation")
    if "!" in subject:
        score += 10; reasons.append("exclamation in subject")
    if "—" in text or "  " in text:
        score += 10; reasons.append("em dash or double space")
    if len(subject) > 60:
        score += 10; reasons.append("subject > 60 chars")
    words = word_count(body)
    if not MIN_FIRST_WORDS <= words <= MAX_FIRST_WORDS:
        score += 15; reasons.append(f"{words} words, want {MIN_FIRST_WORDS}-{MAX_FIRST_WORDS}")
    if not OPT_OUT_RE.search(body):
        score += 40; reasons.append("missing opt-out")
    if "<" in body and ">" in body:
        score += 30; reasons.append("HTML markup")
    if MONEY_RE.search(text):
        score += 20; reasons.append("money/price claim")
    return score, reasons


def check_variants(variants, threshold=FAIL_THRESHOLD):
    """variants: iterable of (name, subject, body). Returns list of failures."""
    failures = []
    for name, subject, body in variants:
        score, reasons = spam_score(subject, body)
        if score >= threshold:
            failures.append((name, score, reasons))
    return failures


def assert_all_clean(variants, threshold=FAIL_THRESHOLD):
    """Build gate: raise AssertionError listing every spammy variant."""
    variants = list(variants)
    failures = check_variants(variants, threshold)
    if failures:
        lines = [f"{name}: score {score} ({'; '.join(reasons)})" for name, score, reasons in failures]
        raise AssertionError("Spammy/pushy outbound variants, build failed:\n" + "\n".join(lines))
    return len(variants)
