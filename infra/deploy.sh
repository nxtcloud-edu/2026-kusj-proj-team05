#!/bin/sh
set -eu

REPO=nxtcloud-edu/2026-kusj-proj-team05
BRANCH=main
HEALTH_TIMEOUT=900

cd "$(dirname "$0")/.."
git fetch --quiet origin "$BRANCH"
target=$(git rev-parse FETCH_HEAD)
current=$(cat .deployed 2>/dev/null || true)
[ "$target" = "$current" ] && exit 0
[ "$target" = "$(cat .failed 2>/dev/null || true)" ] && exit 0

checks=$(curl -fsS -H "Accept: application/vnd.github+json" "https://api.github.com/repos/$REPO/commits/$target/check-runs")
if ! printf '%s' "$checks" | python3 -c '
import json, sys
runs = json.load(sys.stdin)["check_runs"]
sys.exit(0 if runs and all(r["status"] == "completed" and r["conclusion"] in ("success", "skipped") for r in runs) else 1)
'; then
  echo "waiting for green checks on $target"
  exit 0
fi

active=$(cat .active 2>/dev/null || true)
if [ -n "$active" ]; then
  training=$(docker compose -p "face-$active" exec -T worker curl -fsS http://localhost:8000/train 2>/dev/null || true)
  if printf '%s' "$training" | python3 -c 'import json, sys; sys.exit(0 if json.load(sys.stdin)["running"] else 1)' 2>/dev/null; then
    echo "training in progress on $active, deploying $target later"
    exit 0
  fi
fi

if [ "$active" = blue ]; then next=green; port=8102; else next=blue; port=8101; fi

healthy() {
  for id in $(docker compose -p "face-$next" ps -q); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' "$id")" = healthy ] || return 1
  done
  [ -n "$(docker compose -p "face-$next" ps -q)" ]
}

echo "deploying $target to $next"
git checkout --quiet --force "$target"
API_BIND="127.0.0.1:$port" docker compose -p "face-$next" up -d --build --remove-orphans

waited=0
until healthy; do
  if [ "$waited" -ge "$HEALTH_TIMEOUT" ]; then
    echo "$next did not become healthy, keeping ${active:-the current app}"
    docker compose -p "face-$next" down
    echo "$target" > .failed
    exit 1
  fi
  sleep 10
  waited=$((waited + 10))
done

mkdir -p .proxy
printf 'upstream app {\n    server 127.0.0.1:%s;\n    keepalive 16;\n}\n' "$port" > .proxy/active.conf

if [ -z "$active" ] && [ -n "$(docker compose -p face ps -q 2>/dev/null)" ]; then
  docker compose -p face down
fi
if docker inspect face-proxy >/dev/null 2>&1; then
  docker exec face-proxy nginx -s reload
else
  docker compose -f infra/proxy/compose.yaml -p face-proxy up -d
fi
echo "$next" > .active
echo "$target" > .deployed

if [ -n "$active" ]; then
  sleep 15
  docker compose -p "face-$active" down
fi
docker image prune -f >/dev/null
echo "switched to $next"
