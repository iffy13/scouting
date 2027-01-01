"""New Year greeting in dashboard drafts (v1.7.1): AI drafts (functions/api/ai.js) and the
deterministic fallback draft (site/dashboard.html realisticDraft) both carry the wish on
1 January (UTC) only, riding on the greeting line, and drop it on 2 January."""
import pathlib

ai = pathlib.Path("functions/api/ai.js").read_text()
dash = pathlib.Path("site/dashboard.html").read_text()

# AI drafts: date gate, prompt instruction, and the deterministic post-draft injection.
assert "getUTCMonth() === 0 && d.getUTCDate() === 1" in ai
assert "Today is New Year's Day: open the message with the greeting plus the wish" in ai
assert '" Happy New Year."' in ai and "/happy new year/i" in ai

# Fallback draft: same gate, wish on the greeting line.
i = dash.find("function realisticDraft")
seg = dash[i:i + 3500]
assert "nyWish" in seg and "Happy New Year." in seg and "getUTCMonth() === 0" in seg
assert "Hi ${first},${nyWish}" in seg

print("ALL PASS")
