# All in one (monolith) Dockerfile, FastAPI serves static assets
# NOTE: Keep steps in this Dockerfile synced with the individual frontend and backend Dockerfiles

FROM ghcr.io/nocookie-analytics/nca-tracker:main AS tracker-build-stage

FROM node:22-bookworm-slim AS frontend-build-stage

WORKDIR /app

COPY frontend/package.json frontend/yarn.lock /app/

RUN yarn install --frozen-lockfile

COPY ./frontend /app/

ARG FRONTEND_ENV=production

ENV VUE_APP_ENV=${FRONTEND_ENV}

RUN NODE_ENV=production yarn build


FROM python:3.14-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1

WORKDIR /app/

COPY ./backend/app/pyproject.toml ./backend/app/uv.lock /app/

RUN uv sync --locked --no-install-project --no-dev

COPY ./backend/start.sh ./backend/start-reload.sh /
COPY ./backend/app /app

COPY --from=frontend-build-stage /app/dist /app/assets

COPY --from=tracker-build-stage /usr/share/nginx/html/latest.js /app/assets

ENV PYTHONPATH=/app

EXPOSE 80
CMD ["/start.sh"]
