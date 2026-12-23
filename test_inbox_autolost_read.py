import pathlib, re
html = (pathlib.Path(__file__).parent / "site/dashboard.html").read_text()
# auto lost + suppression
assert "function autoLost()" in html
assert 'stage: "lost"' in html and 'setBlock(h, "emails", m.email, true)' in html
assert "isStopReply" in html and 'asksOf(m.their_reply).includes("stop")' in html
assert 'dealOf(m.lid).stage !== "paid"' in html  # never auto-lose a paid deal
# unread until click, click marks read immediately
assert "function markRead(m, card)" in html and "HQ.read[readKey(m)]" in html
assert "markRead(INBOX.find" in html  # wired to card open/toggle
assert 'class="mail${isDone ? " done" : ""}${unread ? " unread" : ""}' in html
assert "unread-dot" in html and "unread-pill" in html
assert "updateInboxBadge" in html
# lost replies still unread until clicked (lost not in isRead stages)
assert '["quoted","paid"]' in html
# single version stamp on login, no old Version 14
login = html.split('id="app"')[0]
assert login.count("data-ui-build") == 1, login.count("data-ui-build")
assert "Version 14" not in html and "UI_BUILD" not in html
print("test_inbox_autolost_read: ALL PASS")
