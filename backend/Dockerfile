# NOTE: Keep steps in this file in sync with the monolith Dockerfile in the root directory
FROM python:3.14-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv

# Allow installing dev dependencies to run tests
ARG INSTALL_DEV=false

# For development, Jupyter remote kernel:
# jupyter lab --ip=0.0.0.0 --allow-root --NotebookApp.custom_display_url=http://127.0.0.1:8888
ARG INSTALL_JUPYTER=false

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1

WORKDIR /app/

COPY ./app/pyproject.toml ./app/uv.lock /app/
RUN if [ "$INSTALL_DEV" = "true" ]; then uv sync --locked --no-install-project; \
    else uv sync --locked --no-install-project --no-dev; fi
RUN if [ "$INSTALL_JUPYTER" = "true" ]; then uv pip install jupyterlab; fi

COPY ./start.sh ./start-reload.sh /
COPY ./app /app
ENV PYTHONPATH=/app

EXPOSE 80
CMD ["/start.sh"]
