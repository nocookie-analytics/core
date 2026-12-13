#!/usr/bin/env bash
# Restore test: reads a DECRYPTED pg_dump (custom format) on stdin, restores it into a
# throwaway TimescaleDB container with no network, and compares row counts with live.
# Run from a machine that holds the age key, e.g.:
#   ssh SERVER nca/deploy/backup-fetch.sh | age -d -i ~/.config/age/nca-backup.key \
#     | ssh SERVER nca/deploy/restore-test.sh
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."   # repo root: .env, .backup.env live here
image=$(docker compose config --images | grep -m1 timescaledb)
name=nca-restore-test
user=$(grep '^POSTGRES_USER=' .env | cut -d= -f2-)
db=$(grep '^POSTGRES_DB=' .env | cut -d= -f2-)
docker rm -f "$name" >/dev/null 2>&1 || true
trap 'docker rm -f -v "$name" >/dev/null 2>&1 || true' EXIT

docker run -d --name "$name" --network none -e POSTGRES_PASSWORD=restore-test "$image" >/dev/null </dev/null
# The image runs a socket-only temporary server during init, then restarts; TCP means "really up".
until docker exec "$name" pg_isready -h 127.0.0.1 -U postgres -q </dev/null 2>/dev/null; do sleep 1; done

psql_t() { docker exec -i "$name" psql -U postgres -v ON_ERROR_STOP=1 -Atq "$@"; }
# TimescaleDB's job catalog stores the owning role, so it must exist (login disabled)
psql_t -c "create role \"$user\" nologin" -c 'create database nca' </dev/null
psql_t -d nca -c 'set client_min_messages=warning; create extension if not exists timescaledb; select timescaledb_pre_restore();' </dev/null >/dev/null

start=$(date +%s)
# stdin = the decrypted dump
log=$(mktemp)
if ! docker exec -i "$name" pg_restore -U postgres -d nca --no-owner --no-privileges --exit-on-error 2>"$log"; then
    cat "$log" >&2; rm -f "$log"; echo "RESTORE FAILED" >&2; exit 1
fi
# TimescaleDB catalog tables always produce harmless circular-FK warnings
grep -vE 'circular foreign-key|Consider using a full dump|or use --disable-triggers|^pg_restore: detail:' "$log" || true
rm -f "$log"
psql_t -d nca -c 'select timescaledb_post_restore();' </dev/null >/dev/null
echo "restored in $(( $(date +%s) - start ))s"

q="select 'country', count(*) from country union all select 'user', count(*) from \"user\"
   union all select 'domain', count(*) from domain union all select 'event', count(*) from event
   union all select 'max_event', extract(epoch from max(timestamp))::bigint from event"
restored=$(psql_t -d nca -F' ' -c "$q" </dev/null)
live=$(docker compose exec -T db psql -U "$user" -d "$db" -Atq -F' ' -c "$q" </dev/null)
chunks=$(psql_t -d nca -c "select count(*) filter (where is_compressed) || '/' || count(*) from timescaledb_information.chunks where hypertable_name='event'" </dev/null)

echo "table      restored     live"
join <(sort <<<"$restored") <(sort <<<"$live") | while read -r t r l; do
    if [ "$t" = max_event ]; then
        printf '%-10s %s  %s  (backup is %ss behind live)\n' "$t" "$(date -ud @"$r" +%FT%TZ)" "$(date -ud @"$l" +%FT%TZ)" $((l - r))
    else
        printf '%-10s %-12s %s\n' "$t" "$r" "$l"
    fi
done
echo "compressed chunks in restore: $chunks"
