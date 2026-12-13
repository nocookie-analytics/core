# Deployment

Production runs on a single VM with plain Docker Compose: Traefik v3 (Let's Encrypt, post-quantum TLS),
TimescaleDB, backend, frontend, tracker and the marketing homepage. Everything is in `docker-compose.yml`.

## Server layout

The repo is cloned at `~/nca` as user `nca` (member of the `docker` group). Files that are not in git:

| File | Contents |
|---|---|
| `.env` | App settings and secrets (keys as in `.env-ci`), plus the deploy settings below |
| `.backup.env` | `R2_ENDPOINT`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `HEALTHCHECKS_URL` |
| `.backup-recipients.txt` | age public key the backups are encrypted to (`age-keygen -y <key file>`) |
| `letsencrypt/acme.json` | TLS certificates (Traefik creates it) |

Deploy settings in `.env`:

```
COMPOSE_FILE=docker-compose.yml        # never load the dev override on the server
DOMAIN=nocookieanalytics.com
TAG=<git sha>                          # backend + frontend image tag (built by CI for every push)
ACME_EMAIL=<email for Let's Encrypt>
DATABASE_URL=postgresql://<user>:<password>@db:5432/<db>
POSTGRES_USER=... POSTGRES_PASSWORD=... POSTGRES_DB=...
USE_TIMESCALEDB=1
SERVER_NAME=nocookieanalytics.com
```

Optional: `TRACKER_TAG`, `HOMEPAGE_TAG` (defaults are pinned in `docker-compose.yml`).

## Deploy or update

```
cd ~/nca
git pull
# to release new app code: set TAG=<sha of a commit whose CI build passed> in .env
docker compose pull && docker compose up -d
```

## Backups

`deploy/backup.sh` runs nightly (systemd `nca-backup.timer`, about 02:30 UTC):

1. `pg_dump` (custom format, zstd), streamed from the db container.
2. Encrypted with [age](https://age-encryption.org) to the public key in `.backup-recipients.txt`
   (post-quantum). The private key is not on the server.
3. Uploaded to the Cloudflare R2 bucket under `backups/`. A bucket lifecycle rule deletes objects after 30 days.
4. Pings healthchecks.io (`/start`, success, or `/fail`).

Install the timer once:

```
sudo install -m 644 deploy/nca-backup.service deploy/nca-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now nca-backup.timer
```

Needs `age` (≥ 1.3 for post-quantum keys) and `rclone` on the host.

### Restore test

Restores the latest backup into a throwaway container (no network) and compares row counts with the live database.
Run it from a machine that has the age private key:

```
ssh SERVER nca/deploy/backup-fetch.sh | age -d -i ~/.config/age/nca-backup.key \
  | ssh SERVER nca/deploy/restore-test.sh
```

### Restore for real

```
ssh SERVER nca/deploy/backup-fetch.sh [name] | age -d -i ~/.config/age/nca-backup.key > nca.dump
```

Then, in an empty database with the `timescaledb` extension and the owner role created:
`SELECT timescaledb_pre_restore();`, `pg_restore --no-owner -d <db> nca.dump`, `SELECT timescaledb_post_restore();`.
`deploy/restore-test.sh` shows the exact steps.
