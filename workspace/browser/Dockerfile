# Agent browser: Chromium under Xvfb at 1280x800, on app_net only.
# The harness drives it from the host with `docker exec` (xdotool, ImageMagick);
# nothing here listens on a port.
FROM debian:bookworm-slim@sha256:7c7b2c966bc9ee8cedfeef67e0e279108992c77681fa595db4a9d65c06ccc587

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      chromium xvfb xdotool imagemagick procps \
      fonts-dejavu-core fonts-liberation fonts-noto-color-emoji \
 && rm -rf /var/lib/apt/lists/*

# Managed policy: no devtools, no javascript: or browser-internal URLs.
COPY policy.json /etc/chromium/policies/managed/glassbox.json
COPY start-browser.sh /usr/local/bin/start-browser.sh

RUN useradd --create-home --uid 1001 browser
USER browser
ENV DISPLAY=:0 WIDTH=1280 HEIGHT=800
ENTRYPOINT ["bash", "/usr/local/bin/start-browser.sh"]
