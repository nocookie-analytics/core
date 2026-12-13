#!/bin/sh
# Production entrypoint: migrations etc. (prestart.sh), then uvicorn with worker processes.
set -e
cd /app
sh /app/prestart.sh
exec uvicorn app.main:app --host 0.0.0.0 --port 80 --workers "${WEB_CONCURRENCY:-2}" --proxy-headers
