#!/usr/bin/env bash
# Nightly backup: pg_dump (custom format) -> age (post-quantum key) -> R2.
# Pings healthchecks.io on start/success/failure. Run by nca-backup.timer.
# The R2 bucket has a lifecycle rule that deletes backups/ objects after 30 days.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."   # repo root: .env, .backup.env live here
. deploy/r2env.sh

MIN_BYTES=$((10 * 1024 * 1024))   # anything smaller is surely a broken dump
name="backups/nca-$(date -u +%Y%m%dT%H%M%SZ).dump.age"
dest="r2:$R2_BUCKET_NAME/$name"

ping_hc() { curl -fsS -m 10 --retry 3 -o /dev/null --data-raw "${2:-}" "$HEALTHCHECKS_URL$1" || true; }
fail() {
    rclone deletefile "$dest" 2>/dev/null || true   # don't leave a partial object behind
    ping_hc /fail "backup failed at line $1"
}
trap 'fail $LINENO' ERR

ping_hc /start
start=$(date +%s)

user=$(grep '^POSTGRES_USER=' .env | cut -d= -f2-)
db=$(grep '^POSTGRES_DB=' .env | cut -d= -f2-)

# Stage the (already encrypted) dump on disk and upload it in one PUT: Ubuntu's rclone 1.60
# HEADs multipart uploads with ?versionId=, which R2 rejects (501). Single PUTs go up to 5 GB.
tmp=$(mktemp --tmpdir nca-backup.XXXXXX)
trap 'rm -f "$tmp"' EXIT
docker compose exec -T db pg_dump -U "$user" -d "$db" --format=custom --compress=zstd </dev/null \
    | age --encrypt --recipients-file deploy/backup-recipients.txt > "$tmp"

bytes=$(stat -c %s "$tmp")
if [ "$bytes" -lt "$MIN_BYTES" ]; then
    echo "dump too small: $bytes bytes" >&2
    false
fi
rclone copyto --s3-upload-cutoff 4G "$tmp" "$dest"
remote=$(rclone lsjson "$dest" | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["Size"])')
if [ "$remote" != "$bytes" ]; then
    echo "size mismatch: local $bytes, R2 $remote" >&2
    false
fi

msg="$name $((bytes / 1024 / 1024)) MiB in $(( $(date +%s) - start ))s"
echo "$msg"
ping_hc "" "$msg"
