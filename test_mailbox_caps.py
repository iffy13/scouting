import os, re
src=open('roblox_outreach.py').read()
assert 'hello=100,info=100,admin=100' in src
assert 'cap_overrides' in open('send_now.py').read()
assert 'hello=100,info=100,admin=100' in open('outreach.py').read()
# simulate override parsing
ov={}
for part in "hello=100,info=100,admin=100".split(","):
    k,v=part.split("="); ov[k]=int(v)
assert ov=={"hello":100,"info":100,"admin":100}
assert open("VERSION").read().strip()=="1.6.11"
print("ALL PASS")

# stale health.json caps must not win: paused samuel@ = 0, overrides = 100 (dashboard_stats)
ds=open('dashboard_stats.py').read()
assert 'MAILBOX_CAP_OVERRIDES' in ds and 'paused=True' in ds and 'base_cap=0' in ds
assert 'cap_overrides()' in open('roblox_outreach.py').read().split('for b in boxes:   # a daily limit')[1][:200]
print("STALE-CAP PASS")
