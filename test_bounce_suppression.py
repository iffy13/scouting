"""Hard bounce -> invalid + suppressed everywhere, no follow-up. Soft -> no permanent block."""
import os, tempfile
os.environ["SUPPRESSION_FILE"] = os.path.join(tempfile.mkdtemp(), "suppression.json")
import suppression as s

assert s.bounce_kind("550 5.1.1 User unknown") == "hard"
assert s.bounce_kind("The email account does not exist") == "hard"
assert s.bounce_kind("Mailbox full, try again later") == "soft"
assert s.bounce_kind("Delivery Status Notification (Failure)") == "hard"

assert s.record_bounce("Dead@Example.com", "550 User unknown") == "hard"
emails, domains = s._read_file()
assert "dead@example.com" in emails
assert "example.com" not in domains, "one dead mailbox must not block the whole company"
assert s.is_suppressed("dead@example.com", (emails, domains))
assert not s.is_suppressed("alive@example.com", (emails, domains))

assert s.record_bounce("gone@nope-domain.example", "Domain not found") == "hard"
emails, domains = s._read_file()
assert "nope-domain.example" in domains

assert s.record_bounce("full@example.com", "452 Mailbox full") == "soft"
emails, domains = s._read_file()
assert "full@example.com" not in emails, "soft bounce must not permanently block"

# opt-out still blocks email + domain (not free mail)
s.record("person@company.example")
emails, domains = s._read_file()
assert "person@company.example" in emails and "company.example" in domains
s.record("someone@gmail.com")
emails, domains = s._read_file()
assert "gmail.com" not in domains

# wiring: every track records bounces and refuses bounced leads
import pathlib
root = pathlib.Path(__file__).parent
for f in ("roblox_outreach.py", "marketers.py", "outreach.py"):
    assert "record_bounce" in (root / f).read_text(), f
for f in ("send_now.py", "send_reply.py", "roblox_outreach.py"):
    assert '"bounced"' in (root / f).read_text(), f
assert '("opted_out", "bounced")' in (root / "dashboard_stats.py").read_text()
print("test_bounce_suppression: ALL PASS")
