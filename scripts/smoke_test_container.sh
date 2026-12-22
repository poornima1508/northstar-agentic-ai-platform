#!/usr/bin/env bash
# Start the backend image with a temporary database and check that it works.
#
#   scripts/smoke_test_container.sh IMAGE
#   CONTAINER_TOOL=podman scripts/smoke_test_container.sh IMAGE
set -euo pipefail

image="${1:?Usage: $0 IMAGE}"
tool="${CONTAINER_TOOL:-docker}"
name="northstar-smoke-$$"

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then
    "$tool" logs "$name-api" 2>&1 | tail -30 || true
  fi
  "$tool" rm -f "$name-api" "$name-db" >/dev/null 2>&1 || true
  "$tool" network rm "$name" >/dev/null 2>&1 || true
  exit "$status"
}
trap cleanup EXIT

# Print the HTTP status, or 000 when nothing answers.
status_of() {
  curl --silent --output /dev/null --max-time 10 \
    --write-out '%{http_code}' "$url$1" || true
}

expect() {
  local path="$1" wanted="$2" meaning="$3" got=""
  for _ in $(seq 30); do
    got="$(status_of "$path")"
    if [ "$got" = "$wanted" ]; then
      echo "ok: $meaning ($path returned $got)"
      return
    fi
    sleep 1
  done
  echo "FAILED: $meaning ($path returned $got, expected $wanted)"
  exit 1
}

"$tool" network create "$name" >/dev/null

# In production mode the API accepts only its own login and database name.
# Not a secret: this empty database is deleted when the script ends.
"$tool" run --detach --name "$name-db" --network "$name" \
  --env POSTGRES_DB=northstar_finance --env POSTGRES_USER=northstar_api_login \
  --env POSTGRES_PASSWORD=smoke-test-only \
  docker.io/library/postgres:18 >/dev/null

"$tool" run --detach --name "$name-api" --network "$name" \
  --publish 127.0.0.1::8000 \
  --env NORTHSTAR_ENV=production \
  --env DB_HOST="$name-db" --env DB_PORT=5432 --env DB_NAME=northstar_finance \
  --env DB_USER=northstar_api_login --env DB_PASSWORD=smoke-test-only \
  --env NORTHSTAR_OIDC_ISSUER=https://sign-in.invalid \
  --env NORTHSTAR_OIDC_AUDIENCE=northstar-finance-api \
  --env NORTHSTAR_OIDC_JWKS_URL=https://sign-in.invalid/certs \
  "$image" >/dev/null
url="http://$("$tool" port "$name-api" 8000/tcp | head -1)"

user="$("$tool" exec "$name-api" id -un)"
if [ "$user" != "northstar" ]; then
  echo "FAILED: the container runs as $user, expected northstar"
  exit 1
fi
echo "ok: runs as the restricted user $user"

expect /health 200 "the API starts"
expect /ready 200 "the API reaches the database"
expect /api/v1/invoices 401 "requests without a sign-in are refused"
"$tool" stop "$name-db" >/dev/null
expect /ready 503 "a lost database is reported"
