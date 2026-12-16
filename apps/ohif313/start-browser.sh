#!/usr/bin/env bash
# OHIF only (mounted by apps/ohif313/workspace.browser.yml): workspace/browser/start-browser.sh
# plus software WebGL (SwiftShader). The container has no GPU, Chromium's GPU process fails to
# start, and OHIF cannot draw images without WebGL. The viewer's origin is also treated
# as secure: cross-origin isolation, which its image decoders need, requires a secure context.
# Start Xvfb and a single Chromium window filling the screen at START_URL.
# Chromium's own sandbox is off: it needs privileges this container drops, and the
# container (no capabilities, app_net only) is the sandbox.
set -euo pipefail
: "${START_URL:?START_URL unset}"

Xvfb :0 -screen 0 "${WIDTH}x${HEIGHT}x24" -nolisten tcp &
for _ in $(seq 1 50); do xdotool getdisplaygeometry >/dev/null 2>&1 && break; sleep 0.1; done

exec chromium \
  --no-sandbox --test-type --disable-dev-shm-usage \
  --no-first-run --no-default-browser-check --disable-default-apps \
  --disable-features=Translate,MediaRouter,OptimizationHints \
  --disable-background-networking --disable-component-update \
  --password-store=basic --use-mock-keychain \
  --user-data-dir=/tmp/chromium-profile \
  --window-position=0,0 --window-size="${WIDTH},${HEIGHT}" \
  --force-device-scale-factor=1 \
  --use-angle=swiftshader --enable-unsafe-swiftshader \
  --unsafely-treat-insecure-origin-as-secure=http://ohif:8080 \
  "$START_URL"
