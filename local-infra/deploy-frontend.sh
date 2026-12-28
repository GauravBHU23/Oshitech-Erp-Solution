#!/usr/bin/env bash
# Frontend deploy with almost no downtime: build into the folder that is NOT being served
# (.next / .next-b alternate), then restart Next.js on the new build (a few seconds).
# If the build fails, the running site is left untouched.
# Usage: bash local-infra/deploy-frontend.sh
set -e
cd /e/Oshitech-Erp-Solution-main/frontend
STATE=".active-dist"
LOG="/e/Oshitech-Erp-Solution-main/runtime-logs/frontend-server.log"
ACTIVE=$(cat "$STATE" 2>/dev/null || echo ".next")
if [ "$ACTIVE" = ".next-b" ]; then NEXT_DIR=".next"; else NEXT_DIR=".next-b"; fi
echo "serving from $ACTIVE, building into $NEXT_DIR"

rm -f "$NEXT_DIR/BUILD_ID"
NEXT_DIST_DIR="$NEXT_DIR" npm run build 2>&1 | grep -E "Compiled|Failed|Error" | head -5
[ -f "$NEXT_DIR/BUILD_ID" ] || { echo "BUILD FAILED - site left untouched"; exit 1; }
rm -rf "$NEXT_DIR/server/route-cache"

PID=$(netstat -ano | grep "127.0.0.1:3000 .*LISTENING" | awk '{print $5}' | head -1)
[ -n "$PID" ] && taskkill //PID "$PID" //F >/dev/null
NEXT_DIST_DIR="$NEXT_DIR" nohup npx next start --hostname 127.0.0.1 --port 3000 > "$LOG" 2>&1 &
disown
echo "$NEXT_DIR" > "$STATE"
for i in $(seq 1 30); do
  c=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:3000/ || true)
  [ "$c" = "200" ] && break
  sleep 1
done
echo "local $c (now serving $NEXT_DIR)"
for u in / /contact /register/student; do echo "$u $(curl -s -o /dev/null -w '%{http_code}' https://oshitech.in$u)"; done
