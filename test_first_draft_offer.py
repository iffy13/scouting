import pathlib, re
ai = pathlib.Path('functions/api/ai.js').read_text()
dash = pathlib.Path('site/dashboard.html').read_text()
# Root cause: scout angle must never be sent as buyer words
assert 'ask: m.their_reply || ""' in dash
assert 'first: !m.their_reply' in dash
assert 'offer that fits (buyer did NOT ask for this)' in ai
assert 'BUYER SAID: (nothing.' in ai
assert 'presumptive wording rejected' in ai
assert 'AI draft was presumptive' in dash
assert '@iffy_studio' in ai and 'I offer' in ai
pat = re.compile(r"\b(you(?:'re| are)? (?:looking|searching)|looking for|you (?:still )?need|enhance your)\b", re.I)
assert pat.search("I saw you are looking for a 3D character")
assert pat.search("You're looking for a model")
assert not pat.search("I offer 3D models and refreshes. Would any of that help?")
print("ALL PASS")
assert 'READ_BASELINE' in dash and 'replyTime(m) < READ_BASELINE' in dash
print("baseline ok")
