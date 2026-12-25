#!/usr/bin/env python3
"""no_capacity must carry the real reason, and send-now must rest + reroute."""
import pathlib, sys
R = pathlib.Path(__file__).parent
fails = []
def chk(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

g = (R/"sender/gmail_client.py").read_text()
s = (R/"sender/smtp_mailbox.py").read_text()
sn = (R/"send_now.py").read_text()
mt = (R/"mailbox_test.py").read_text()

chk("detail attr", "last_failure_detail" in g and "def failure_text" in g)
chk("not-connected distinct", "sender mailbox is not connected" in g)
chk("smtp code+text kept", "server said {e.smtp_code}" in s and "smtp_error" in s)
chk("sendlimited detail surfaced", "self.last_failure_detail = str(e)[:200]" in g)
chk("throttled rested", "already hit a sending limit in this run" in g)
chk("send_now rests dead box", "dead[box]" in sn and "room[box] = 0" in sn)
chk("send_now reroutes automatic", "rerouting" in sn and "if chosen or follow" in sn)
chk("send_now reports detail", "svc.failure_text()" in sn)
chk("test mail reports detail+others", "svc.failure_text()" in mt and "test from another mailbox" in mt)

# pick_box: dead primary must not be re-picked
sys.path.insert(0, str(R))
import importlib.util
spec = importlib.util.spec_from_file_location("sn", R/"send_now.py")
# send_now imports digest/hq_state at top; only test pick_box source logic via exec of function
src = sn[sn.index("def pick_box"):sn.index("def wait_turn")]
ns = {}; exec(src, ns)
room = {"samuel@x.site": 0, "hello@x.site": 5}
chk("pick_box skips rested", ns["pick_box"](["samuel@x.site","hello@x.site"], "samuel@x.site", room, lambda b: "resting" if b.startswith("samuel") else None) == "hello@x.site")
chk("pick_box none when all dead", ns["pick_box"](["samuel@x.site"], "samuel@x.site", {"samuel@x.site":0}, lambda b: "resting") is None)

print("ALL PASS" if not fails else f"FAILURES {fails}")
sys.exit(1 if fails else 0)
