#!/usr/bin/env bash
# HealthAdminBench: workspace/browser/start-browser.sh plus the DevTools port on 127.0.0.1:9222
# (eval-side state reader, case_studies/healthadmin/state.py). Start Xvfb and one Chromium window at START_URL.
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
  --remote-debugging-address=127.0.0.1 --remote-debugging-port=9222 \
  "$START_URL"
