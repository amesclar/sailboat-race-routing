# Gate-friendly image: uv installs the locked environment, then runs uvicorn.
#
# Every version is pinned: the interpreter tag, the uv binary (the same one CI installs,
# `pip install uv==0.13.13`) and the dependencies in uv.lock. `uv sync --frozen` refuses
# to resolve anything new, so a rebuild at a release produces the tree the audits ran on.
FROM python:3.12.16-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

WORKDIR /app

# The build stamp Compose and CI pass in, so the image carries the commit it was built from even
# before the runtime environment overrides it.
ARG APP_VERSION=0.0.0
ARG APP_BUILD_SHA=unknown
ENV APP_VERSION=$APP_VERSION \
    APP_BUILD_SHA=$APP_BUILD_SHA

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache

COPY app ./app

# Not root: the process reads /app and writes only the mounted data volume. The
# directory is created here so the named volume inherits a writable owner on first use.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
