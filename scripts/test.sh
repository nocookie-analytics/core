#! /usr/bin/env sh
# Run the backend test suite in a throwaway stack (same images/versions as production).
set -e

docker compose down -v --remove-orphans  # clean up anything left over from a broken run
docker compose build backend
docker compose up -d --wait db backend
docker compose exec -T backend bash /app/tests-start.sh "$@"
docker compose down -v --remove-orphans
