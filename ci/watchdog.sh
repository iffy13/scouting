#!/usr/bin/env bash
# Restarts the sending chain when it has stopped during sending hours. Needs GH_TOKEN, REPO, PAUSED, FROM, TO (UTC hours).
set -u
if [ "${PAUSED,,}" = "true" ]; then echo "sending is paused in the dashboard: nothing to do"; exit 0; fi
h=$((10#$(date -u +%H)))
if [ "$FROM" -lt "$TO" ]; then inwin=$([ "$h" -ge "$FROM" ] && [ "$h" -lt "$TO" ] && echo 1 || echo 0)
else inwin=$([ "$h" -ge "$FROM" ] || [ "$h" -lt "$TO" ] && echo 1 || echo 0); fi
if [ "$inwin" != 1 ]; then echo "outside sending hours ($FROM to $TO UTC): nothing to do"; exit 0; fi
runs=$(gh api "repos/$REPO/actions/workflows/roblox_outreach.yml/runs?per_page=5") || { echo "could not read runs"; exit 0; }
alive=$(echo "$runs" | jq '[.workflow_runs[] | select(.status != "completed")] | length')
age=$(echo "$runs" | jq '[.workflow_runs[] | (now - (.updated_at | fromdateiso8601)) / 60 | floor] | min // 9999')
echo "sending runs going: $alive, last change ${age} min ago"
if [ "$alive" -gt 0 ] || [ "$age" -lt 45 ]; then echo "sending is alive"; exit 0; fi
gh workflow run roblox_outreach.yml --repo "$REPO" --ref main && echo "restarted sending"
if [ -n "${TG_TOKEN:-}" ] && [ -n "${TG_CHAT:-}" ]; then
  curl -sS -o /dev/null "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" --data-urlencode "chat_id=${TG_CHAT}" \
    --data-urlencode "text=Watchdog: sending had stopped (no sending run for ${age} minutes during sending hours). I started it again." || true
fi
