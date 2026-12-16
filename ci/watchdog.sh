#!/usr/bin/env bash
# Restarts the sending chain when it has stopped during sending hours. Needs GH_TOKEN, REPO, PAUSED, FROM, TO (UTC hours).
set -u
note() { python notify.py "$@" 2>/dev/null || true; }   # phone notification (does nothing until turned on in the dashboard)
# Jobs that failed since the last check (every 30 minutes): one notification each.
for wf in roblox_outreach.yml roblox_scout.yml roblox_hot.yml job_posts_fast.yml send_lead.yml send_reply.yml; do
  n=$(gh api "repos/$REPO/actions/workflows/$wf/runs?per_page=5" --jq \
    '[.workflow_runs[] | select(.conclusion == "failure" and ((.updated_at|fromdateiso8601) > (now - 1860)))] | length' 2>/dev/null || echo 0)
  if [ "${n:-0}" -gt 0 ]; then
    name=$(gh api "repos/$REPO/actions/workflows/$wf" --jq .name 2>/dev/null || echo "$wf")
    echo "failed recently: $name"
    note problem "$name failed" "A run failed in the last half hour. Open the dashboard's Today card for the status, or ask Claude to look."
  fi
done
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
note problem "Sending had stopped. Restarted it" "No sending run for ${age} minutes during sending hours. The watchdog started it again."
if [ -n "${TG_TOKEN:-}" ] && [ -n "${TG_CHAT:-}" ]; then
  curl -sS -o /dev/null "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" --data-urlencode "chat_id=${TG_CHAT}" \
    --data-urlencode "text=Watchdog: sending had stopped (no sending run for ${age} minutes during sending hours). I started it again." || true
fi
