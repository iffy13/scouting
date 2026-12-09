"""Daily inbox placement test: does your outreach email land in Inbox, Promotions or Spam?

Once a day the sending run sends a copy of your most recent real outreach email (same subject and text) from your main
mailbox to a test inbox you own, then a later run looks it up there. Results go to roblox_scout_state/spamtest.json
for the dashboard, and to Telegram the first time a test lands in spam or goes missing.

The test inbox is the SPAM_TEST_INBOX_JSON secret, one object or a list of them:
  {"email": "my.test.inbox@gmail.com", "password": "16-letter app password"}
  [{"email": "...@gmail.com", "password": "..."}, {"email": "...@yahoo.com", "provider": "yahoo", "password": "..."}]
Use a mailbox that never opened, replied to or filtered your outreach, so it judges your mail like a stranger's inbox.
"""
import imaplib
import json
import os
from datetime import datetime, timedelta, timezone

STATE_DIR = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
PATH = os.path.join(STATE_DIR, "spamtest.json")
IMAP = {"google": ("imap.gmail.com", 993), "gmail": ("imap.gmail.com", 993), "yahoo": ("imap.mail.yahoo.com", 993),
        "zoho": ("imap.zoho.com", 993), "zoho_eu": ("imap.zoho.eu", 993)}
GIVE_UP_AFTER = timedelta(hours=6)   # not found anywhere by then: counted as missing (blocked or deleted by the provider)
WAIT_BEFORE_CHECK = timedelta(minutes=20)


def seeds():
    raw = os.getenv("SPAM_TEST_INBOX_JSON", "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        print("SPAM_TEST_INBOX_JSON could not be read (not valid JSON)")
        return []
    out = []
    for s in data if isinstance(data, list) else [data]:
        if not isinstance(s, dict) or not s.get("email") or not s.get("password"):
            continue
        email = s["email"].strip().lower()
        prov = str(s.get("provider") or ("yahoo" if "@yahoo." in email else "google")).lower()
        host, port = (s.get("imap_host"), int(s.get("imap_port", 993))) if s.get("imap_host") else IMAP.get(prov, IMAP["google"])
        out.append({"email": email, "password": s["password"], "provider": prov, "host": host, "port": port})
    return out


def mask(e):
    u, _, d = (e or "").partition("@")
    return (u[:2] + "***@" + d) if d else "***"


def _load():
    try:
        return json.load(open(PATH))
    except Exception:
        return {"pending": [], "history": []}


def _save(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    st["history"] = st.get("history", [])[-60:]
    json.dump(st, open(PATH, "w"))


def _folders(m):
    """(inbox, spam) folder names. Spam is found by its special-use flag, so it works in any language."""
    spam = None
    typ, data = m.list()
    for line in data or []:
        s = line.decode("utf-8", "replace") if isinstance(line, bytes) else str(line)
        if "\\Junk" in s or "\\Spam" in s:
            spam = s.rsplit(' "/" ', 1)[-1].strip() if ' "/" ' in s else s.split()[-1]
            break
    if spam is None:
        for name in ('"[Gmail]/Spam"', '"Bulk"', '"Spam"', '"Junk"'):
            if m.select(name, readonly=True)[0] == "OK":
                spam = name
                break
    return "INBOX", spam


def _find(m, folder, msgid, gmail):
    if not folder or m.select(folder, readonly=True)[0] != "OK":
        return False
    if gmail:
        typ, data = m.uid("SEARCH", "X-GM-RAW", f'"rfc822msgid:{msgid.strip("<>")}"')
    else:
        typ, data = m.uid("SEARCH", None, f'HEADER Message-ID "{msgid}"')
    return typ == "OK" and bool(data and data[0])


def look_up(seed, msgid):
    """'inbox', 'promotions', 'updates', 'social', 'spam' or '' (not there yet)."""
    m = imaplib.IMAP4_SSL(seed["host"], seed["port"], timeout=30)
    try:
        m.login(seed["email"], seed["password"])
        gmail = seed["host"] == "imap.gmail.com"
        inbox, spam = _folders(m)
        if _find(m, inbox, msgid, gmail):
            if gmail:
                for tab in ("promotions", "updates", "social"):
                    typ, data = m.uid("SEARCH", "X-GM-RAW", f'"rfc822msgid:{msgid.strip("<>")} category:{tab}"')
                    if typ == "OK" and data and data[0]:
                        return tab
            return "inbox"
        if _find(m, spam, msgid, gmail):
            return "spam"
        return ""
    finally:
        try:
            m.logout()
        except Exception:
            pass


def step(svc, mailbox, leads, now, in_hours, alert, dry=False):
    """Called once per sending run: checks earlier tests, and sends today's test if none went out yet today."""
    st = _load()
    st["configured"] = bool(seeds())
    by_mail = {s["email"]: s for s in seeds()}
    still = []
    for p in st.get("pending", []):
        seed = by_mail.get(p["seed"])
        sent = datetime.fromisoformat(p["sent_at"])
        if not seed:
            continue   # that test inbox was removed
        if now - sent < WAIT_BEFORE_CHECK:
            still.append(p)
            continue
        try:
            where = look_up(seed, p["msgid"])
        except Exception as e:
            print(f"spam test: could not open {mask(seed['email'])} ({type(e).__name__})")
            st["error"] = f"Could not log in to the test inbox {mask(seed['email'])}. Check its app password."
            still.append(p)
            continue
        st.pop("error", None)
        if not where and now - sent < GIVE_UP_AFTER:
            still.append(p)
            continue
        result = where or "missing"
        st["history"].append({"day": p["sent_at"][:10], "sent_at": p["sent_at"], "checked_at": now.isoformat(),
                              "seed": mask(seed["email"]), "provider": seed["provider"], "result": result, "subject": p.get("subject", "")})
        print(f"spam test ({seed['provider']}): {result}")
        if result in ("spam", "missing"):
            alert(f"SPAM TEST: today's test email to your {seed['provider'].title()} test inbox "
                  f"{'landed in SPAM' if result == 'spam' else 'never arrived (blocked or deleted by the provider)'}.\n"
                  f"Subject: {p.get('subject', '')}\n"
                  "Consider lowering the daily cap in the dashboard (Controls) until it lands in the inbox again, "
                  "and tell Claude so the email text and links can be checked.")
    st["pending"] = still

    today = now.date().isoformat()
    sent_today = any(p["sent_at"][:10] == today for p in still) or any(h["day"] == today for h in st["history"])
    last = max((l for l in leads if l.get("sent_at") and l.get("sent_body") and l.get("sender") == mailbox),
               key=lambda l: l["sent_at"], default=None)
    if seeds() and in_hours and not sent_today and last and not dry:
        for seed in seeds():
            res = svc.send_email(seed["email"], last.get("sent_subject") or "Hello", last["sent_body"], from_account_email=mailbox)
            if res and res.get("message_id"):
                st["pending"].append({"seed": seed["email"], "msgid": res["message_id"], "sent_at": now.isoformat(),
                                      "subject": last.get("sent_subject", "")})
                print(f"spam test sent to {mask(seed['email'])}")
            else:
                print(f"spam test to {mask(seed['email'])} was not sent")
    if not dry:
        _save(st)
    return st
