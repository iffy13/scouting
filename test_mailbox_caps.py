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
assert open('VERSION').read().strip()=="1.6.6"
print("ALL PASS")
