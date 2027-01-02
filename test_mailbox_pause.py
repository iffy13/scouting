import os,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent))
os.environ.pop("DISABLED_MAILBOXES",None)
import mailbox_pause as m
# v1.9.1: nothing is paused by default (samuel@ re-enabled, its login moved to the new Gmail)
assert not m.is_disabled("samuel@iffystudio.site") and not m.is_disabled("hello@iffystudio.site")
os.environ["DISABLED_MAILBOXES"]="samuel"
assert m.is_disabled("samuel@iffystudio.site") and not m.is_disabled("hello@iffystudio.site")
assert m.replacement("samuel@iffystudio.site",["info@iffystudio.site","admin@iffystudio.site"])=="info@iffystudio.site"
assert m.replacement("samuel@iffystudio.site")=="hello@iffystudio.site"
os.environ.pop("DISABLED_MAILBOXES",None)
for f,need in [("sender/gmail_client.py","mailbox_disabled"),("sender/smtp_mailbox.py","is_disabled(from_email)"),("roblox_outreach.py","mailbox_pause"),("send_now.py","paused for sending"),("services.py","mailbox_pause.replacement"),("site/dashboard.html",'cd-pill-samuel')]:
    assert need in (pathlib.Path(__file__).parent/f).read_text(),f
print("ALL PASS")
