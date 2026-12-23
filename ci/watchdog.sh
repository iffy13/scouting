#!/usr/bin/env bash
# Restarts a sending chain when it has stopped during its sending hours: the studio (Roblox) line and the
# digital-marketer line. Needs GH_TOKEN, REPO, PAUSED, FROM, TO (UTC hours); MK_FROM/MK_TO default to the
# marketers window (13-22 UTC, as in marketers.py; dashboard-set hours aren't read here, and a restart is
# harmless anyway because marketers.py itself re-checks pause/cap/window before sending).
set -u
note() { python notify.py "$@" 2>/dev/null || true; }   # phone notification (does nothing until turned on in the dashboard)
# Jobs that failed since the last check (every 30 minutes): one notification each.
for wf in roblox_outreach.yml roblox_scout.yml roblox_hot.yml job_posts_fast.yml send_lead.yml send_reply.yml marketers.yml; do
  n=$(gh api "repos/$REPO/actions/workflows/$wf/runs?per_page=5" --jq \
    '[.workflow_runs[] | select(.conclusion == "failure" and ((.updated_at|fromdateiso8601) > (now - 1860)))] | length' 2>/dev/null || echo 0)
  if [ "${n:-0}" -gt 0 ]; then
    name=$(gh api "repos/$REPO/actions/workflows/$wf" --jq .name 2>/dev/null || echo "$wf")
    echo "failed recently: $name"
    note problem "$name failed" "A run failed in the last half hour. Open the dashboard's Today card for the status, or ask Claude to look."
  fi
done
h=$((10#$(date -u +%H)))
in_window() {  # $1=from hour $2=to hour (UTC, may wrap past midnight)
  if [ "$1" -lt "$2" ]; then [ "$h" -ge "$1" ] && [ "$h" -lt "$2" ]
  else [ "$h" -ge "$1" ] || [ "$h" -lt "$2" ]; fi
}
# $1=workflow $2=label $3=max age in minutes before it counts as stopped; extra args go to the dispatch.
# Echoes the age and returns 0 when it restarted the chain, 1 when alive/skipped.
check_chain() {
  local wf="$1" label="$2" max_age="$3"; shift 3
  local runs alive age
  runs=$(gh api "repos/$REPO/actions/workflows/$wf/runs?per_page=5") || { echo "could not read $label runs"; return 1; }
  alive=$(echo "$runs" | jq '[.workflow_runs[] | select(.status != "completed")] | length')
  age=$(echo "$runs" | jq '[.workflow_runs[] | (now - (.updated_at | fromdateiso8601)) / 60 | floor] | min // 9999')
  echo "$label runs going: $alive, last change ${age} min ago"
  if [ "$alive" -gt 0 ] || [ "$age" -lt "$max_age" ]; then echo "$label is alive"; return 1; fi
  gh workflow run "$wf" --repo "$REPO" --ref main "$@" && echo "restarted $label"
  echo "$age"
  return 0
}
if [ "${PAUSED,,}" = "true" ]; then
  echo "studio sending is paused in the dashboard: skipping it (marketers still checked)"
elif ! in_window "$FROM" "$TO"; then
  echo "outside studio sending hours ($FROM to $TO UTC): skipping it (marketers still checked)"
else
  out=$(check_chain roblox_outreach.yml sending 45); rc=$?
  if [ "$rc" = 0 ]; then echo "$out" | head -n -1; else echo "$out"; fi
  if [ "$rc" = 0 ]; then
    age=$(echo "$out" | tail -1)
    note problem "Sending had stopped. Restarted it" "No sending run for ${age} minutes during sending hours. The watchdog started it again."
    if [ -n "${TG_TOKEN:-}" ] && [ -n "${TG_CHAT:-}" ]; then
      curl -sS -o /dev/null "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" --data-urlencode "chat_id=${TG_CHAT}" \
        --data-urlencode "text=Watchdog: sending had stopped (no sending run for ${age} minutes during sending hours). I started it again." || true
    fi
  fi
fi
# Marketers run hourly (plus their own ~40-minute chain), so 130 minutes with no run at all in-window
# means the schedule/chain died. Restarting is safe: send_share stamps its outcome and sends nothing
# when paused, capped, held or outside the dashboard-set hours.
MK_FROM="${MK_FROM:-13}"; MK_TO="${MK_TO:-22}"
if ! in_window "$MK_FROM" "$MK_TO"; then
  echo "outside marketers hours ($MK_FROM to $MK_TO UTC): nothing to do"
else
  out=$(check_chain marketers.yml marketers 130 -f mode=all); rc=$?
  if [ "$rc" = 0 ]; then echo "$out" | head -n -1; else echo "$out"; fi
  if [ "$rc" = 0 ]; then
    age=$(echo "$out" | tail -1)
    note problem "Marketer emails had stopped. Restarted them" "No marketers run for ${age} minutes during sending hours. The watchdog started it again; check the Market tab for the last run's status."
  fi
fi
