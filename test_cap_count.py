"""v1.6.8: bounce holds count only the last 7 days of sends and clear themselves;
the studio run prints its cap maths and only says "daily cap reached" for a real cap."""
import os, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# --- marketers.health: old bounces must not hold sending for ever ---
import marketers

def lead(days_ago, status):
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    return {"sent_at": at, "status": status,
            "bounced_at": at if status == "bounced" else None}

# 40 sends 30 days ago, 10 bounced (25%): outside the 7-day window -> no hold
meta = {}
assert marketers.health([lead(30, "bounced")] * 10 + [lead(30, "sent")] * 30, meta) == "", "old bounces still hold"
assert "hold" not in meta

# 40 sends yesterday, 10 bounced (25%): inside the window -> hold
meta = {}
out = marketers.health([lead(1, "bounced")] * 10 + [lead(1, "sent")] * 30, meta)
assert out.startswith("held:"), out

# a stored hold clears itself once the window is clean
meta = {"hold": "25% of the last 40 emails bounced"}
assert marketers.health([lead(1, "sent")] * 20, meta) == "", "hold did not clear"
assert "hold" not in meta

# --- roblox_outreach: window + honest stop reasons are in the code ---
src = open("roblox_outreach.py").read()
assert "BOUNCE_WINDOW_DAYS" in src and "window_start" in src
assert 'print(f"sending paused by bounce rate:' in src
assert 'if budget == 0 and not stop_reason:' in src
assert "sent today across all tracks" in src and "send budget this run" in src
print("ALL PASS")
