# Agent notes

Privacy-friendly web analytics: FastAPI backend (`backend/app`), Vue 2 frontend (`frontend/`),
PostgreSQL with optional TimescaleDB. Setup and workflows: `DEVELOPMENT.md`. Production: `DEPLOYMENT.md`.

## This is a public repository

Never commit deployment-specific data: hostnames, IP addresses, email addresses, API keys or
tokens, storage bucket names, monitoring URLs, or the backup recipients file. These live in
untracked files on the server (`.env`, `.backup.env`, `.backup-recipients.txt`). Use
placeholders such as `example.com` in docs and tests.

## Layout and commands

- `docker-compose.yml` is the production stack. `docker-compose.override.yml` adds
  development settings and is applied automatically on a local `docker compose up`.
- Backend: Python 3.14, managed with uv from `backend/app/` (`uv sync`, `uv add <pkg>`).
  Lint and format with ruff: `uv run ruff check --fix app && uv run ruff format app`.
- Backend tests need a database, so they run in Docker: `scripts/test.sh` (throwaway stack)
  or `scripts/test-local.sh` (running dev stack). Extra arguments go to pytest.
- Frontend: Node 22 and yarn, from `frontend/` (`yarn lint`, `yarn test:unit`, `yarn build`).
- Run `pre-commit run --all-files` before committing. CI runs it, plus the backend tests
  with and without TimescaleDB.

## Rules that are easy to break

- **API operation IDs are function names** (`generate_unique_id_function` in `app/main.py`).
  The frontend client in `frontend/src/generated/` depends on them, so do not rename
  endpoint functions without updating the frontend.
- **Keep the API response format stable.** Datetimes serialise as `+00:00` (use
  `IsoDatetime` from `app/schemas/types.py`), and `bounce_rate` is an integer.
- **Code must work with and without TimescaleDB** (`USE_TIMESCALEDB`). Check both paths in
  `app/schemas/analytics.py`.
- **Raw SQL uses psycopg 3 with server-side binding.** Wrap it in `text()`, cast parameters
  explicitly where the type is ambiguous (for example `INTERVAL`), and use `= any(:ids)` with
  a list instead of `IN :ids`.
- **Schema changes need an Alembic migration** in `backend/app/alembic/versions/`.
- Keep `Dockerfile` (single-image build) in sync with `backend/Dockerfile` and
  `frontend/Dockerfile`.
