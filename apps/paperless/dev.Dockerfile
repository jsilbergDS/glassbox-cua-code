# Paperless-ngx 3.3.3 with Node + preinstalled Angular dependencies so restart_app
# can rebuild src-ui/ offline whenever an agent edits the frontend.
FROM ghcr.io/paperless-ngx/paperless-ngx:3.3.3

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && curl -fsSL https://deb.nodesource.com/setup_24.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && npm install -g pnpm@11.15.1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/paperless-ui
COPY src-ui/package.json src-ui/pnpm-lock.yaml src-ui/pnpm-workspace.yaml src-ui/.npmrc ./
RUN pnpm install --frozen-lockfile --ignore-scripts

# Store a baseline hash of the unmodified src-ui so restart_app skips Angular rebuilds
# when only Python/Django files changed.
COPY src-ui /tmp/base-src-ui
RUN (cd /tmp/base-src-ui && find src angular.json package.json tsconfig*.json -type f 2>/dev/null | sort | xargs sha256sum | sha256sum | awk '{print $1}') \
      > /opt/paperless-ui/base-src-ui.sha256 \
    && rm -rf /tmp/base-src-ui

WORKDIR /usr/src/paperless/src
