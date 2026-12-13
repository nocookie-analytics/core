#!/usr/bin/env bash
# Writes a backup (still encrypted) to stdout: the newest one, or the name given as $1.
# Decrypt on a machine that has the key:  ... | age -d -i ~/.config/age/nca-backup.key > nca.dump
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."   # repo root: .env, .backup.env live here
. deploy/r2env.sh
name=${1:-$(rclone lsf "r2:$R2_BUCKET_NAME/backups/" | grep '\.dump\.age$' | sort | tail -1)}
[ -n "$name" ] || { echo "no backups found" >&2; exit 1; }
echo "fetching $name" >&2
rclone cat "r2:$R2_BUCKET_NAME/backups/${name#backups/}"
