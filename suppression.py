"""Shared cross-track suppression: an opt-out anywhere blocks every send path.

Sources merged by load_sets(): dashboard HQ blocked emails/domains (the shared
store every track reads), the general track's DB blacklist when present, and a
local suppression.json written by whichever track first hears the opt-out.
dashboard_stats surfaces recorded opt-outs so the dashboard can fold them into
HQ blocked on load, making them permanent across tracks and caches.
"""
import json
import os
import re

FREE_MAIL_HOSTS = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com",
                   "live.com", "yahoo.com", "icloud.com", "proton.me", "protonmail.com"}

OPT_OUT = re.compile(
    r"(?<![-\w])(unsubscribe|remove (me|us)|take (me|us) off|not interested|no thanks|no thank you|not relevant|"
    r"do not (email|contact|message)|don'?t (email|contact|message)|"
    r"(please )?stop (emailing|contacting|sending|messaging|writing|spamming)|not for us|spam|"
    r"darme de baja|dar de baja|de baja|no me interesa|no nos interesa|no (me|nos) escriba|no gracias|"
    r"descadastr\w*|n[ãa]o (tenho|temos) interesse|n[ãa]o me interessa|sair da lista|n[ãa]?o,? obrigad[oa])\b"
    r"|إلغاء|الغاء|غير مهتم|لا شكرا|لا أرغب|لا نرغب|أزيلوني", re.I)
JUST_NO = {"no", "nope", "no thanks", "no thank you", "not interested", "stop", "please stop", "stop please",
           "stop it", "unsubscribe", "baja", "baja gracias", "sair", "sair obrigado", "sair obrigada",
           "pare", "não", "nao", "不要", "不要"}
QUOTE_START = re.compile(r"^\s*(on .{3,200}wrote:?\s*$|-{2,}\s*original message\s*-{2,}|from:\s.+|sent from my )", re.I)


def reply_text(raw):
    keep = []
    for line in (raw or "").replace("\r\n", "\n").split("\n"):
        if QUOTE_START.match(line) or line.strip() in ("--", "-- "):
            break
        if line.lstrip().startswith(">"):
            continue
        keep.append(line)
    return "\n".join(keep).strip()


def is_optout(raw):
    """True when the new part of a reply asks us to stop / says no."""
    text = reply_text(raw)
    if not text:
        return False
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    first = re.sub(r"[^\w ]", "", lines[0].lower()).strip() if lines else ""
    return bool(OPT_OUT.search(text)) or first in JUST_NO


def _norm_email(e):
    return (e or "").strip().lower()


def _norm_domain(d):
    return (d or "").strip().lower().lstrip("@").removeprefix("www.")


def _file():
    return os.getenv("SUPPRESSION_FILE", "suppression.json")


def _read_file():
    try:
        d = json.load(open(_file()))
        return ({_norm_email(e) for e in d.get("emails", []) if e},
                {_norm_domain(x) for x in d.get("domains", []) if x})
    except Exception:
        return set(), set()


def _db_sets():
    """General-track DB blacklist (emails + '@domain' rows), when the DB is in reach."""
    try:
        import sqlite3
        path = os.getenv("SCOUT_DB", "")
        if not path:
            import db as _db
            path = getattr(_db, "DB_PATH", "") or ""
        if not path or not os.path.exists(path):
            return set(), set()
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = [r[0] for r in conn.execute("SELECT email FROM blacklist")]
        conn.close()
        emails = {_norm_email(r) for r in rows if r and not r.startswith("@")}
        domains = {_norm_domain(r) for r in rows if r and r.startswith("@")}
        return emails, domains
    except Exception:
        return set(), set()


def load_sets():
    """(emails, domains) suppressed across ALL tracks. Never raises."""
    emails, domains = set(), set()
    try:
        import hq_state
        e, d = hq_state.blocked_sets(hq_state.load())
        emails |= e
        domains |= {_norm_domain(x) for x in d}
    except Exception:
        pass
    for src in (_read_file, _db_sets):
        e, d = src()
        emails |= e
        domains |= d
    return emails, domains


def is_suppressed(email, sets=None):
    e = _norm_email(email)
    if not e or "@" not in e:
        return False
    emails, domains = sets if sets is not None else load_sets()
    return e in emails or _norm_domain(e.split("@")[-1]) in domains


def record(email, domain=None, reason="opted out by reply", email_only=False):
    """Remember an opt-out locally (email + non-free-mail domain). Returns (emails, domains) added."""
    e = _norm_email(email)
    emails, domains = _read_file()
    added_e, added_d = set(), set()
    if e and "@" in e and e not in emails:
        emails.add(e)
        added_e.add(e)
    doms = set() if email_only else {_norm_domain(domain), _norm_domain(e.split("@")[-1]) if "@" in e else ""}
    for d in doms:
        if d and d not in FREE_MAIL_HOSTS and d not in domains:
            domains.add(d)
            added_d.add(d)
    if added_e or added_d:
        try:
            json.dump({"emails": sorted(emails), "domains": sorted(domains),
                       "reason": reason}, open(_file(), "w"))
        except Exception:
            pass
    return added_e, added_d


HARD_BOUNCE = re.compile(
    r"(user unknown|no such user|mailbox (not found|unavailable|does ?n[o']t exist)|"
    r"address (not found|rejected|does ?n[o']t exist|invalid)|recipient (address )?rejected|"
    r"invalid (recipient|address|mailbox)|does ?n[o']t exist|no longer (exists|available)|"
    r"account (has been )?(disabled|deleted|closed)|domain (not found|does ?n[o']t exist)|"
    r"host (not found|unknown)|name service error|5\.1\.[12]|5\.4\.4|5\.0\.0.*(user|recipient|address)|"
    r"550[ -].*(user|recipient|mailbox|address|unknown|not found|invalid))", re.I)
SOFT_BOUNCE = re.compile(
    r"(mailbox (is )?full|quota|over quota|try again later|temporar|greylist|rate limit|"
    r"too many|4\.[0-9]\.[0-9]|421|450|451|452)", re.I)
DOMAIN_GONE = re.compile(r"(domain (not found|does ?n[o']t exist)|host (not found|unknown)|name service error|5\.4\.4)", re.I)


def bounce_kind(text):
    """'hard' (mailbox/address does not exist: never mail again), 'soft' (temporary), or '' unknown.
    Unknown mailer-daemon notices count as hard: a delivery failure with no temporary
    signal is not worth another send or a follow-up."""
    t = text or ""
    if HARD_BOUNCE.search(t):
        return "hard"
    if SOFT_BOUNCE.search(t):
        return "soft"
    return "hard"


def record_bounce(email, text=""):
    """Hard bounce: suppress the ADDRESS everywhere (email-only, so one dead mailbox
    does not block a whole company; the domain too only when the domain itself is gone).
    Soft bounce: record nothing permanent. Returns the kind."""
    kind = bounce_kind(text)
    if kind == "hard":
        record(email, reason="invalid mailbox (hard bounce)",
               email_only=not DOMAIN_GONE.search(text or ""))
    return kind
