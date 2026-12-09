#!/usr/bin/env bash
# Decides whether a scheduled or chain-started run should do its work. It stands down only when an OLDER run of the
# same workflow is still working, or did real work in the last WINDOW minutes. Comparing with older runs only means two
# runs starting together can never both stand down (the older one always goes ahead), so the chain never breaks.
# usage: guard.sh <workflow file> <window minutes>    needs GH_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID, optional PARENT
set -u
wf="$1"; window="$2"
ids=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/$wf/runs?per_page=15" --jq \
  "[.workflow_runs[] | select(.id < $GITHUB_RUN_ID and (.id|tostring) != \"${PARENT:-0}\" and .conclusion != \"cancelled\")
    | select(.status != \"completed\" or ((.updated_at|fromdateiso8601) > (now - $window*60)))] | .[].id" 2>/dev/null) || ids=""
for id in $ids; do
  busy=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$id/jobs" --jq \
    '[.jobs[] | select(.name != "guard" and .name != "next") | select(.status != "completed" or .conclusion == "success")] | length' 2>/dev/null || echo 0)
  if [ "${busy:-0}" -gt 0 ]; then echo "true"; exit 0; fi
done
echo "false"
