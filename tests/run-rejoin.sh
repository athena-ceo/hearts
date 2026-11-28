#!/bin/bash
# A Medley on the house's hub while the house stops and starts again (a deploy): can it rejoin
# with (RESTART.ETHER), without restarting Medley?  tests/courier/rejoin.lisp is the Medley's side.
#
#   tests/run-rejoin.sh
#
# Needs the hearts-medley image and .venv, as tests/run-courier.sh.  Results in out/courier-rejoin.txt.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
PORT="${HEARTS_NETHUB_PORT:-3398}"
WORK="$(mktemp -d)"
mkdir -p out; rm -rf out/rejoin; mkdir -p out/rejoin
house() {
  HEARTS_DB="$WORK/hearts.db" HEARTS_NETHUB_PORT="$PORT" BACKEND_PORT=8057 HEARTS_ADMIN_PASSWORD=test-admin \
    PYTHONPATH=backend .venv/bin/python -m uvicorn hearts.web:app --port 8057 --log-level info >>out/rejoin-house.log 2>&1 &
  HOUSE=$!
  for _ in $(seq 1 50); do curl -sf http://127.0.0.1:8057/health >/dev/null && break; sleep 0.2; done
}
: >out/rejoin-house.log
house
cleanup() { kill $HOUSE 2>/dev/null; rm -rf "$WORK"; }
trap cleanup EXIT
(  # Stop the house when the Medley says so, and start it again.
  for _ in $(seq 1 600); do [ -f out/rejoin/phase1 ] && break; sleep 1; done
  kill $HOUSE; wait $HOUSE 2>/dev/null; sleep 3
  house
  echo $HOUSE >"$WORK/house.pid"
  touch out/rejoin/phase2
) &
docker run --rm -e MEDLEY_NETHUB="host.docker.internal:$PORT:10-00-AA-00-00-02" \
  -v "$ROOT:/hearts" -v "$ROOT/docker/medley-run:/usr/local/bin/medley-run:ro" -w /hearts "${IMAGE:-hearts-medley}" \
  --out /hearts/out/courier-rejoin --timeout 900 tests/courier/rejoin.lisp >out/courier-rejoin.txt 2>&1
RC=$?
[ -f "$WORK/house.pid" ] && HOUSE=$(cat "$WORK/house.pid")
grep -a -E "^(PASS|FAIL|ERROR|==HT-SUMMARY)|WITHOUT-RESTART|AFTER-RESTART" out/courier-rejoin.txt
exit $RC
