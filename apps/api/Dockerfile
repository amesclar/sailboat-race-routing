# Gate-friendly image: uv installs the locked environment, then runs uvicorn.
#
# Every version is pinned: the interpreter tag, the uv binary (the same one CI installs,
# `pip install uv==0.13.13`) and the dependencies in uv.lock. `uv sync --frozen` refuses
# to resolve anything new, so a rebuild at a release produces the tree the audits ran on.
#
# Two shapes come from this one file, and the context is the repository root so the deploy stage
# can see apps/web and the lockfiles:
#
#   api     the composed stack's API container; nginx fronts it (`--target api`)
#   deploy  adds the built page and Litestream, because a Cloud Run service is one container on
#           one port (SCRUM-606). It is the last stage, so it is what a bare `docker build` makes.
FROM node:24.22.1-alpine AS web

WORKDIR /build

# The same install the web image does: the lockfile, no audit inside the build.
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY apps/web ./

# The stamp and the public feedback address, from the same two build arguments compose and CI pass
# to the web image. `apps/web` alone has no VERSION beside it, so neither half is read from a file.
ARG APP_VERSION=0.0.0
ARG APP_BUILD_SHA=unknown
ARG VITE_FEEDBACK_EMAIL=
ENV APP_VERSION=$APP_VERSION \
    APP_BUILD_SHA=$APP_BUILD_SHA \
    VITE_FEEDBACK_EMAIL=$VITE_FEEDBACK_EMAIL

RUN npm run build

FROM python:3.12.16-slim AS api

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

COPY apps/api/pyproject.toml apps/api/uv.lock ./
# uv resolves the locked weather-core git dependency with the git CLI, which the slim base image
# does not carry; ca-certificates is what lets it reach GitHub over TLS.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN uv sync --frozen --no-dev --no-cache

COPY apps/api/app ./app

# The vendored feedback tool (SCRUM-650) is a package at the API's root, imported as `feedback.api`
# exactly as repo-tools ships it, so it rides in beside `app` rather than inside it.
COPY apps/api/feedback ./feedback

# Not root: the process reads /app and writes only the mounted data volume. The
# directory is created here so the named volume inherits a writable owner on first use.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# The deployable shape: the API, the page it serves itself, and Litestream beside it.
FROM api AS deploy

# Litestream keeps the SQLite file in a bucket and restores it before the API opens it. The tag is
# pinned and the published tarball is checked against its sha256; the 0.5 line ships a VFS library
# rather than a CLI, so 0.3 — the line with `replicate -exec` — is the one this image carries.
ARG LITESTREAM_VERSION=0.3.14
USER root
RUN python -c "import urllib.request; urllib.request.urlretrieve('https://github.com/benbjohnson/litestream/releases/download/v${LITESTREAM_VERSION}/litestream-v${LITESTREAM_VERSION}-linux-amd64.tar.gz', '/tmp/litestream.tgz')" \
    && echo "880ccafc9514650c4a2a0cc78eb1e61aaad95dd3e86e877c8694f955c9095436  /tmp/litestream.tgz" | sha256sum -c - \
    && tar -C /usr/local/bin -xzf /tmp/litestream.tgz litestream \
    && rm /tmp/litestream.tgz \
    && litestream version

COPY --from=web /build/dist /app/web
COPY --chown=appuser:appuser deploy/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh

# `WEB_DIST` makes this process answer `/` and `/api`; the database lives in the container's
# filesystem and is restored from the bucket at start-up, so the path is the same as Compose's.
ENV WEB_DIST=/app/web \
    DATABASE_URL=sqlite:////data/app.db \
    APP_ENV=production

EXPOSE 8080

USER appuser

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
