#!/bin/sh
set -eu

REPO=nxtcloud-edu/2026-kusj-proj-team05
BRANCH=main

cd "$(dirname "$0")/.."
git fetch --quiet origin "$BRANCH"
target=$(git rev-parse FETCH_HEAD)
current=$(cat .deployed 2>/dev/null || true)
[ "$target" = "$current" ] && exit 0

checks=$(curl -fsS -H "Accept: application/vnd.github+json" "https://api.github.com/repos/$REPO/commits/$target/check-runs")
if ! printf '%s' "$checks" | python3 -c '
import json, sys
runs = json.load(sys.stdin)["check_runs"]
sys.exit(0 if runs and all(r["status"] == "completed" and r["conclusion"] in ("success", "skipped") for r in runs) else 1)
'; then
  echo "waiting for green checks on $target"
  exit 0
fi

echo "deploying $target"
git checkout --quiet --force "$target"
docker compose up -d --build --remove-orphans
echo "$target" > .deployed
docker image prune -f >/dev/null
