"""Command Deck redesign (v1.9.0): a restyle/relayout only. Every key id,
hook and behaviour anchor from v1.8.1 must still be present in
site/dashboard.html, and the new Command Deck pieces must exist.

Offline: string checks on site/dashboard.html.
"""
import pathlib

ROOT = pathlib.Path(__file__).parent
html = (ROOT / "site/dashboard.html").read_text()
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


# Version
check("VERSION is 1.9.0", (ROOT / "VERSION").read_text().strip() == "1.9.0")
check("APP_VERSION is 1.9.0", 'const APP_VERSION = "1.9.0";' in html)
check("CHANGELOG has a 1.9.0 entry", "## 1.9.0" in (ROOT / "CHANGELOG.md").read_text())

# Login / keep-signed-in / Lock (v1.6.10, v1.6.11)
for i in ["form", "pw", "remember", "unlock", "lock", "gate"]:
    check(f"login element #{i} present", f'id="{i}"' in html)
check("login version stamp present", "data-ui-build" in html)

# GitHub connect form + auto-reconnect (v1.8.1)
for i in ["tok-form", "tok-forget", "ctl", "ctl-auth"]:
    check(f"GitHub element #{i} present", f'id="{i}"' in html)
check("ensureGH helper present", "async function ensureGH" in html)
check("probeProxy present", "async function probeProxy()" in html)
check("saved key is never auto-cleared outside Disconnect",
      html.count('session.set("scout-dash-gh", "")') == 1)

# The 5 tabs and every panel behind them
for tab in ["overview", "inbox", "leads", "sending"]:
    check(f"tab {tab} present", f'data-tab="{tab}"' in html)
    check(f"panel {tab} present", f'data-panel="{tab}"' in html)
check("More button present", 'id="tab-more"' in html)
for panel in ["market", "portfolio", "upload", "health", "controls"]:
    check(f"panel {panel} present", f'data-panel="{panel}"' in html)

# Inbox reply setup: quick replies, AI draft, tones, buyer panel anchors
for i in ["tpl-list", "tpl-add", "tpl-save"]:
    check(f"quick replies #{i} present", f'id="{i}"' in html)
check("AI draft button hook present", 'data-ai="1"' in html)
check("Short/Detailed tone hooks present", 'data-tone="short"' in html and 'data-tone="detailed"' in html)
check("Send reply hook present", 'data-sendreply="1"' in html)
check("buyerAsk checklist present", "function buyerAsk" in html)

# Leads: find-a-lead, send selected, send-from picker
for i in ["lq", "lq-chips", "send-picked", "send-picked-2", "seed-card", "niche-card"]:
    check(f"leads element #{i} present", f'id="{i}"' in html)
check("send-from picker present", "function pickFrom" in html and 'aria-label="Send from"' in html)
check("lead origin chip present", "originChip" in html)

# Sending: batches + test email card (From per mailbox)
for i in ["sending-batches", "sending-clear", "t-from", "t-kind", "t-to", "t-send"]:
    check(f"sending/test-mail element #{i} present", f'id="{i}"' in html)
check("Run now send button present", 'data-run="roblox_outreach.yml"' in html)

# Command Deck additions
for i in ["cd-pill-send", "cd-pill-gh", "cd-pill-bounce", "cd-pill-samuel", "cd-bar-fill", "cd-bar-label"]:
    check(f"Command Deck element #{i} present", f'id="{i}"' in html)
check("cdPills filler present and called from render()", "function cdPills()" in html and "cdPills();" in html)
check("Mailbox health now sits in the Sending panel",
      html.find('data-panel="sending"') < html.find('id="boxes"') < html.find('data-panel="portfolio"'))

print("FAILURES:", fails if fails else "none")
raise SystemExit(1 if fails else 0)
