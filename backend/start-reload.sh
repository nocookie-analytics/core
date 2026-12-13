#!/bin/sh
# Development entrypoint: like start.sh, but a single process that reloads on code changes.
set -e
cd /app
sh /app/prestart.sh
exec uvicorn app.main:app --host 0.0.0.0 --port 80 --reload
