#!/usr/bin/env python3
"""Sends a test email from one of your sending mailboxes, started from the dashboard (Controls, Send a test email) through the Test email workflow.

The recipients, the mailbox and the kind of email are read from the encrypted dashboard state (HQ_STATE, key "test"),
so no address appears in this public repository or its run logs. Logs and Telegram show masked addresses only.

  "test": {"from": "hello@iffystudio.site", "to": ["a@b.com"], "kind": "plain" | "sample", "at": "..."}

plain:  a short note saying it's a test of the sending setup.
sample: a copy of your most recent real outreach email (same subject and text), to see exactly what leads receive.
"""
import json
import re
import os
import sys

import digest
import hq_state

STATE_DIR = os.getenv("ROBLOX_SCOUT_STATE", "roblox_scout_state")
MAX_TO = 10
MAX_BATCH = 30
BATCH_GAP = (int(os.getenv("TEST_GAP_MIN", "240")), int(os.getenv("TEST_GAP_MAX", "420")))   # seconds between test emails


def mask(e):
    u, _, d = (e or "").partition("@")
    return (u[:2] + "***@" + d) if d else "***"


def check():
    """Logs in to every own-domain mailbox (SMTP and IMAP) without sending anything, and says what it found."""
    for i in range(2, 7):
        raw = os.getenv(f"MAILBOX_{i}_JSON", "").strip()
        if raw:
            try:
                cfg = json.loads(raw)
                keys = sorted(k for k in cfg if k != "password")
                print(f"MAILBOX_{i}_JSON: found, readable, fields {keys}, password {'present' if cfg.get('password') else 'MISSING'}")
            except Exception as e:
                print(f"MAILBOX_{i}_JSON: found but NOT valid JSON ({type(e).__name__}). Re-paste it exactly like the example.")
        elif i == 2:
            print("MAILBOX_2_JSON: not found. It must be a Repository secret (Settings, Secrets and variables, Actions, Secrets tab), named exactly MAILBOX_2_JSON.")
    from sender import smtp_mailbox
    lines, seen = [], {}
    for addr, cfg in smtp_mailbox.load_accounts().items():
        err = smtp_mailbox.test_login(cfg, addr)
        who = f"{mask(addr)} (login {mask(cfg.get('user', addr))}, {cfg.get('host')})"
        print(f"{who}: {'logs in OK' if not err else err}")
        lines.append(f"{addr}: {'connected, login OK' if not err else 'NOT connected: ' + err}")
        seen[addr] = {"login": cfg.get("user", addr), "host": cfg.get("host", ""), "ok": not err}
    try:   # the dashboard lists newly connected mailboxes straight away
        import roster
        roster.save(seen)
    except Exception as e:
        print(f"mailbox list not saved ({type(e).__name__})")
    bad = [l for l in lines if "NOT connected" in l]
    digest.urgent("Mailbox check:\n" + ("\n".join(lines) or "No own-domain mailboxes found."), kind="none")
    try:
        import notify
        notify.push("problem" if bad else "other", f"Mailbox check: {len(lines) - len(bad)} of {len(lines)} log in",
                    " ".join(bad)[:300] if bad else "Every sending mailbox logs in.", urgent=True)
    except Exception as e:
        print(f"notification skipped ({type(e).__name__})")
    return 1 if bad or not lines else 0   # the dashboard reads a failed run as "a mailbox doesn't log in"


# Inbox placement test: each address gets a different email, changing one thing at a time, so you can see what
# moves mail into Promotions. Addresses come from the TEST_VARIANTS_TO secret (comma separated, never logged).
PORT = "https://portfolio.iffystudio.site/ai-video.html"
VARIANTS = [
    ("A: plain note, no pitch, no link", "samuel@iffystudio.site", "hey",
     "Hey,\n\nHope your week is going well. Are you around later today? Wanted to ask you something quick.\n\nSamuel"),
    ("B: pitch, no link", "samuel@iffystudio.site", "quick question",
     "Hi there,\n\nCame across Christmas Markets in Nevada earlier today. My team and I make short teaser and announcement videos "
     "for events. Would a teaser be useful for the next one? Happy to send some of our recent work if you'd like to see it.\n\nCheers,\nSamuel"),
    ("C: pitch with portfolio link (the email leads get now)", "samuel@iffystudio.site", "about Christmas Markets in Nevada",
     "Hi there,\n\nCame across Christmas Markets in Nevada earlier today. My team and I make short teaser and announcement videos "
     "for events, using AI. Would a teaser be useful for the next one? Our recent work is in the portfolio link below.\n\n"
     f"Cheers,\nSamuel\nMy work: {PORT}"),
    ("D: same as C, from hello@", "hello@iffystudio.site", "about Christmas Markets in Nevada",
     "Hi there,\n\nCame across Christmas Markets in Nevada earlier today. My team and I make short teaser and announcement videos "
     "for events, using AI. Would a teaser be useful for the next one? Our recent work is in the portfolio link below.\n\n"
     f"Cheers,\nSamuel\nMy work: {PORT}"),
]


def variants():
    to = [e.strip().lower() for e in os.getenv("TEST_VARIANTS_TO", "").split(",") if "@" in e][:len(VARIANTS)]
    if not to:
        print("TEST_VARIANTS_TO secret is empty")
        return 1
    from sender.gmail_client import MultiGmailService
    svc = MultiGmailService(mode="all")
    lines = ["Inbox placement test. Check which tab each one landed in:"]
    for addr, (label, frm, subject, body) in zip(to, VARIANTS):
        if frm not in svc.accounts:
            frm = "samuel@iffystudio.site"
            label += " (hello@ not connected: sent from samuel@)"
        res = svc.send_email(addr, subject, body, from_account_email=frm)
        print(f"{label[:1]}: {'sent' if res else 'NOT sent'} {mask(frm)} -> {mask(addr)}")
        lines.append(f"{label}\n   to {addr}, subject \"{subject}\"{'' if res else '  NOT SENT'}")
    digest.urgent("\n".join(lines))   # Telegram is private
    return 0


KIND_LABEL = {"aivideo": "AI video", "characters": "3D characters", "vtuber": "VTuber", "product": "3D product", "minis": "miniatures",
              "unreal": "game dev (Steam/Kickstarter)", "roblox": "Roblox", "minecraft": "Minecraft", "fivem": "FiveM", "uefn": "UEFN"}


def sample_picks(to, n):
    """A different real email for each address and each press: waiting leads taken in turn from each kind of lead
    (AI video, 3D, game dev, Roblox studios, job posts...), written fresh with the current wording."""
    import roblox_outreach as o
    leads = json.load(open(os.path.join(STATE_DIR, "email_leads.json")))
    waiting = [l for l in leads if l.get("status", "new") == "new" and l.get("email")
               and not (l.get("source") == "3d_aivideo" and o.unclear_business(l))]
    waiting.sort(key=lambda l: l.get("found", ""), reverse=True)
    groups = {}
    for l in waiting:
        groups.setdefault((o.kind_of(l), o.niche_of(l), l.get("category", "")), []).append(l)
    order = sorted(groups, key=lambda k: (0 if k[0] == "THREED" else 1 if k[0] in ("GAMEDEV", "FORUM") else 2, k))
    rot = []
    for i in range(max((len(v) for v in groups.values()), default=0)):
        rot += [groups[k][i] for k in order if i < len(groups[k])]
    out = {}
    for j, e in enumerate(to):
        if not rot:
            break
        l = dict(rot[(n * len(to) + j) % len(rot)])
        sub, bod = o.compose(l)
        k = o.kind_of(l)
        nolink = os.getenv("TEST_NO_LINK") == "1"   # the 11 Dec test: with link 7 of 7 reached the inbox or promotions, no link 4 of 7 went to spam
        if nolink:
            bod = re.sub(r"(You can see some of (?:our|my) recent \w+|Our recent work is) here: \S+", "Happy to send some of our recent work if you'd like to see it.", bod)
            bod = re.sub(r"\n\nSome of my recent work: \S+", "", bod)
        what = KIND_LABEL.get(o.niche_of(l), o.niche_of(l)) + (f" ({l['category']})" if l.get("category") else "") \
            + {"FORUM": " job post", "STUDIO": " studio", "AGENCY": " agency", "YT": " YouTuber", "SERVER": " server"}.get(k, "")
        what += ", no link" if nolink else ", with link"
        out[e] = (sub, bod, what)
    print(f"samples: {len(out)} different emails from {len(rot)} waiting leads in {len(groups)} kinds")
    return out


def save_log(entries):  # appends
    """Kept in manual_sends/tests.json (cache), so the dashboard lists each test for you to mark Primary, Promotions or Spam."""
    if not entries:
        return
    path = os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "tests.json")
    try:
        old = json.load(open(path))
    except Exception:
        old = []
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump((old + entries)[-100:], open(path, "w"), indent=1)


def report():
    """Where each marked test email landed, by kind and link (no addresses: the run log is public)."""
    res = hq_state.load().get("test_results") or {}
    try:
        tests = json.load(open(os.path.join(os.getenv("MANUAL_SENDS_DIR", "manual_sends"), "tests.json")))
    except Exception:
        tests = []
    print(f"{len(res)} marked of {len(tests)} test emails on record")
    for t in tests:
        if t.get("id") in res:
            print(f"RESULT {res[t['id']]:<10} | {t.get('what', '')} | subject: {t.get('subject', '')} | box: {t.get('from', '').split('@')[0]}@ | to: {mask(t.get('to', ''))}")
    return 0


def main():
    if "--report" in sys.argv:
        return report()
    if "--check" in sys.argv:
        return check()
    if "--variants" in sys.argv:
        return variants()
    t = hq_state.load().get("test") or {}
    to = [e.strip().lower() for e in t.get("to", []) if "@" in str(e)][:MAX_BATCH if t.get("kind") == "batch" else MAX_TO]
    frm = str(t.get("from") or "").strip().lower()
    kind = t.get("kind") or "plain"
    if not to:
        print("No test recipients saved. Add them in the dashboard (Controls, Send a test email) and press Send.")
        return 1
    from sender.gmail_client import MultiGmailService
    svc = MultiGmailService(mode="all")
    connected = sorted(svc.accounts)
    if frm not in svc.accounts:
        msg = (f"Test email NOT sent: {mask(frm)} is not connected. Connected mailboxes: "
               f"{', '.join(mask(a) for a in connected) or 'none'}. For an extra mailbox, check its MAILBOX_2_JSON secret "
               "(email, provider, user, password).")
        print(msg)
        digest.urgent(msg)
        return 1
    subject = "Test email from Iffy Studio"
    body = (f"Hi,\n\nThis is a test email from {frm}, sent by the Iffy Studio outreach system to check that sending works.\n\n"
            "No need to reply.\n\nSamuel")
    picks = {}
    if kind in ("sample", "batch"):
        picks = sample_picks(to, int(t.get("n") or os.getenv("GITHUB_RUN_NUMBER", "0") or 0))
    ok, bad = [], []
    log = []
    import random, time
    for i, e in enumerate(to):
        if kind == "batch" and i:
            w = random.randint(*BATCH_GAP)
            print(f"next test email in {w // 60} min {w % 60} s")
            time.sleep(w)
        sub, bod, what = picks.get(e, (subject, body, "plain test note"))
        res = svc.send_email(e, sub, bod, from_account_email=frm)
        (ok if res else bad).append(e)
        print(f"{'sent' if res else 'NOT sent'}: {mask(frm)} -> {mask(e)} ({what})")
        if res:
            log.append({"id": f"{os.getenv('GITHUB_RUN_ID', 'local')}-{len(log)}", "at": __import__("datetime").datetime.utcnow().isoformat(timespec="minutes"),
                        "from": frm, "to": e, "what": what, "subject": sub, "body": bod})
            save_log(log[-1:])   # saved as it goes, so a cut-short batch still shows what went out
    if kind == "batch":
        print(f"test batch done: {len(ok)} sent")
    if picks:
        lines_extra = [f"  {e}: {picks[e][2]}, subject \"{picks[e][0]}\"" for e in ok if e in picks]
    else:
        lines_extra = []
    lines = [f"Test email ({'test batch, one every few minutes' if kind == 'batch' else 'copy of a real outreach email' if kind == 'sample' else 'plain test'}) from {frm}:",
             f"Sent to {len(ok)}: " + ", ".join(ok)] + lines_extra + (["Mark where each landed in the dashboard: Settings, Send a test email, Test results."] if lines_extra else [])
    if bad:
        others = [a for a in connected if a != frm]
        lines.append(f"NOT sent to {len(bad)}: " + ", ".join(bad) +
                     f" (the mail server refused from {frm}; {svc.failure_text()}). "
                     + (f"That mailbox is resting/limited right now -- test from another mailbox ({', '.join(others)}) "
                        "to check if it is only this one." if svc.last_failure == "no_capacity" and others else ""))
    digest.urgent("\n".join(lines))   # Telegram is private, so full addresses are fine there
    return 0 if ok and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
