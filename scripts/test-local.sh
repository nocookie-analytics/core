#! /usr/bin/env bash
# Run the backend tests against your running local dev stack (keeps its data).
set -e

if [ "$(uname -s)" = "Linux" ]; then
    echo "Remove __pycache__ files"
    find ./backend -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || sudo find ./backend -type d -name __pycache__ -prune -exec rm -rf {} +
fi

docker compose build backend
docker compose up -d --wait db backend
docker compose exec -T backend bash /app/tests-start.sh "$@"
