#!/bin/sh
# Seed the Delvara history with demo scans so the demo starts with content (plan 03, P10).
#
#   scripts/seed_demo.sh            add the demo scans to whatever history exists
#   scripts/seed_demo.sh --reset    delete the history (and inbox files) first
#
# Talks to the running API over HTTP, so it works the same against `docker compose up`
# and a host `uv run delvara-api`. Needs only sh and curl.
#   DELVARA_API_URL   API base URL (default http://localhost:${API_PORT:-8000})
#   DELVARA_WEB_URL   UI base URL for the links printed at the end
#                     (default http://localhost:${WEB_PORT:-5173})
#
# Order matters:
#   - validation files V1, V2, V4, V5, V6a, V6b (V7 is left out: uploading it live is
#     live check 5);
#   - the lab before/after pair (tests/fixtures/lab/lab_*.xml) when present;
#   - V3 last, so the dashboard opens on it for live check 2 ("most dangerous device:
#     192.168.1.30, Windows PC").
# At the end it prints direct links, including the History compare view of the before/after
# pair (live check 6).
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
API=${DELVARA_API_URL:-http://localhost:${API_PORT:-8000}}
WEB=${DELVARA_WEB_URL:-http://localhost:${WEB_PORT:-5173}}
VALIDATION="$ROOT/tests/fixtures/validation/public_validation_set"
LAB="$ROOT/tests/fixtures/lab"

RESET=0
for arg in "$@"; do
  case "$arg" in
    --reset) RESET=1 ;;
    -h | --help)
      sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg (use --reset or --help)" >&2
      exit 2
      ;;
  esac
done

command -v curl >/dev/null 2>&1 || { echo "curl is required" >&2; exit 1; }

# Wait up to 60 s for the API (compose may still be starting).
printf 'Waiting for the API at %s ' "$API"
i=0
until curl -fsS "$API/api/health" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -ge 60 ]; then
    echo
    echo "The API did not answer at $API/api/health. Start it with: docker compose up" >&2
    exit 1
  fi
  printf '.'
  sleep 1
done
echo ' ok'

if [ "$RESET" -eq 1 ]; then
  printf 'Deleting the existing history: '
  curl -fsS -X DELETE "$API/api/history"
  echo
fi

# upload FILE LABEL -> prints the new scan id
upload() {
  file=$1
  label=$2
  if [ ! -f "$file" ]; then
    echo "missing: $file" >&2
    return 1
  fi
  # Upload from the file's folder with a relative name: curl on Windows (Git Bash) cannot
  # open MSYS paths such as /c/Users/... inside -F file=@...
  body=$(cd "$(dirname -- "$file")" &&
    curl -fsS -F "file=@$(basename -- "$file");type=application/xml" -F "label=$label" \
      "$API/api/scans") || {
    echo "upload failed: $file" >&2
    return 1
  }
  # The response is a ScanRecord: {"id":N,"file":...}. Pull the id without needing jq.
  # POSIX sed only (macOS has BSD sed: no \| alternation).
  id=$(printf '%s' "$body" | sed -n 's/^{"id":\([0-9]*\),.*/\1/p')
  case "$body" in
    *'"ok":true'*) ok=true ;;
    *'"ok":false'*) ok=false ;;
    *) ok='?' ;;
  esac
  score=$(printf '%s' "$body" | tr ',' '\n' | sed -n 's/^"score":\(.*\)$/\1/p' | head -n 1)
  if [ -z "$id" ]; then
    echo "unexpected API answer for $file" >&2
    return 1
  fi
  printf '  #%-3s %-28s score %-4s ok=%s  (%s)\n' "$id" "$(basename "$file")" "${score:-?}" "${ok:-?}" "$label" >&2
  printf '%s' "$id"
}

echo 'Importing demo scans:'
for name in V1_home_basic V2_smart_home V4_legacy V5_nonstandard_ports; do
  upload "$VALIDATION/$name.xml" "Validation ${name%%_*}" >/dev/null
done
before=$(upload "$VALIDATION/V6a_before.xml" "Validation V6a (before)")
after=$(upload "$VALIDATION/V6b_after.xml" "Validation V6b (after)")

lab_files=$(ls "$LAB"/lab_*.xml 2>/dev/null | sort || true)
if [ -n "$lab_files" ]; then
  lab_ids=""
  for f in $lab_files; do
    lab_ids="$lab_ids $(upload "$f" "Lab $(basename "$f" .xml | sed 's/^lab_[0-9]*_//')")"
  done
  set -- $lab_ids
  if [ "$#" -ge 2 ]; then
    before=$1
    eval "after=\${$#}"
  fi
else
  echo '  (no tests/fixtures/lab/lab_*.xml yet: using V6a -> V6b as the before/after pair)' >&2
fi

dashboard_id=$(upload "$VALIDATION/V3_small_office.xml" "Validation V3 (demo dashboard)")

cat <<EOF

Done. Open:
  Dashboard (V3, live check 2):   $WEB/
  Before/after (live check 6):    $WEB/history?before=$before&after=$after
  V3 scan detail:                 $WEB/scans/$dashboard_id
  Guardrail check (live check 4): $WEB/settings
For live check 5, upload tests/fixtures/validation/public_validation_set/V7_broken.xml on $WEB/scans
EOF
