#!/usr/bin/env bash
# Lightweight health-check for the AXIOM-W local stack.
# Verifies FastAPI is up, the replay endpoint serves all four kinds, and
# the per-section /latest endpoints return non-empty payloads.
#
# Usage: scripts/local_health.sh [--port 8000]

set -eu -o pipefail

PORT="${PORT:-8000}"
HOST="${HOST:-127.0.0.1}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --port) PORT="$2"; shift 2 ;;
        --host) HOST="$2"; shift 2 ;;
        *) echo "unknown arg: $1" >&2; exit 2 ;;
    esac
done

BASE="http://${HOST}:${PORT}"
fail=0

check() {
    local label="$1"; shift
    local url="$1"; shift
    local jq_filter="${1:-}"
    local out
    out=$(curl -fsS --max-time 5 "$url" || echo "__FAIL__")
    if [[ "$out" == "__FAIL__" ]]; then
        printf "  [FAIL] %s  %s\n" "$label" "$url"
        fail=$((fail+1)); return
    fi
    if [[ -n "$jq_filter" ]] && command -v jq >/dev/null 2>&1; then
        if ! echo "$out" | jq -e "$jq_filter" >/dev/null 2>&1; then
            printf "  [FAIL] %s  filter=%s\n" "$label" "$jq_filter"
            fail=$((fail+1)); return
        fi
    fi
    printf "  [ ok ] %s\n" "$label"
}

echo "AXIOM-W local health-check  ($BASE)"

check "/healthz                          " "$BASE/healthz" '.status == "ok"'
check "/overview/latest                  " "$BASE/overview/latest" '.kpi'
check "/tyres/latest                     " "$BASE/tyres/latest" '.corners'
check "/aero/latest                      " "$BASE/aero/latest" '.snapshot'
check "/range/latest                     " "$BASE/range/latest" '.snapshot'
check "/api/replay/tyre   (paginate)     " "$BASE/api/replay/tyre?limit=4" '.records'
check "/api/replay/aero   (paginate)     " "$BASE/api/replay/aero?limit=4" '.records'
check "/api/replay/range  (paginate)     " "$BASE/api/replay/range?limit=4" '.records'
check "/api/replay/heartbeat (paginate)  " "$BASE/api/replay/heartbeat?limit=4" '.records'

if [[ $fail -gt 0 ]]; then
    printf "\n%d check(s) failed\n" "$fail"
    exit 1
fi
echo
echo "all green"
