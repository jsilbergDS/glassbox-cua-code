# Agent workspace

Up to two containers per episode, merged into the app's Compose project by `apps/lib/episode.sh`:

| Container | Network | What it has |
|---|---|---|
| `browser` | `app_net` only | Chromium under Xvfb, 1280×800, opened at the app's `START_URL`. Managed policy (`browser/policy.json`): no devtools; `javascript:`, `chrome://`, `view-source:`, `file://`, `data:` and `blob:` URLs blocked; no downloads or extensions. |
| `shell` (gui_rw) | none (`network_mode: none`) | Source at `/src` (read-write), user `agent` (uid 1000), read-only root filesystem, no capabilities. Tools: git, ripgrep, python3, php-cli, nodejs, editors. |

The harness (`harness/docker_env.py`) drives the containers with `docker exec` from the host:
xdotool for input, ImageMagick `import` for screenshots, `bash -lc` in `shell` with a
120 s timeout. `restart_app` runs `apps/lib/episode.sh <app> <episode> restart` on the
host. Nothing in the workspace listens on a port.

Per-app overrides for the case-study apps, added by `apps/lib/episode.sh`: `apps/qupath/workspace.browser.yml` runs
QuPath in the display container instead of Chromium and `apps/qupath/workspace.shell.yml` adds a Gradle build
container; `apps/ohif313/workspace.browser.yml` gives the browser the software WebGL and secure origin the OHIF viewer needs;
`apps/healthadmin/workspace.browser.yml` and `apps/healthadmin/browser-policy.json` allow downloads and an eval-side
DevTools port in place of the default browser policy; `apps/healthadmin/scope-clinic.shell.yml` makes all but the EMR
read-only in the shell for the EMR-only practice session.

`solver/` is the image for the scripted GUI solutions (`tasks/gui_runner/runner.py`, Playwright),
which task validation runs on the episode's `app_net`; agents never use it.

```bash
bash workspace/build.sh                                   # build the images
bash apps/lib/episode.sh leantime ep1 create gui_rw       # gui | gui_rw
bash apps/lib/episode.sh leantime ep1 up
```

## Notes

- **Focus at startup:** with no window manager, Chromium starts without keyboard focus, so
  the first typed text would be lost. `episode.sh` focuses the page window when the
  episode starts.
- **Health checks look at content:** PHP's built-in server answers HTTP 200 for a page
  that is only a parse error, so health requires `HEALTH_MATCH` (app.conf) in the body.
