import os,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent))
os.environ.pop("DISABLED_MAILBOXES",None)
import mailbox_pause as m
assert m.is_disabled("samuel@iffystudio.site") and not m.is_disabled("hello@iffystudio.site")
assert m.replacement("samuel@iffystudio.site",["info@iffystudio.site","admin@iffystudio.site"])=="info@iffystudio.site"
assert m.replacement("samuel@iffystudio.site")=="hello@iffystudio.site"
for f,need in [("sender/gmail_client.py","mailbox_disabled"),("sender/smtp_mailbox.py","is_disabled(from_email)"),("roblox_outreach.py","mailbox_pause"),("send_now.py","paused for sending"),("services.py","mailbox_pause.replacement"),("site/dashboard.html",'!a.startsWith("samuel@")')]:
    assert need in (pathlib.Path(__file__).parent/f).read_text(),f
print("ALL PASS")
