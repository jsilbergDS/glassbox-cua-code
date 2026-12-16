# Health check shared by episode.sh and each app's restart.sh. Source it after
# defining compose() and loading app.conf (HEALTH_URL, HEALTH_MATCH, HEALTH_TIMEOUT).
#
# Healthy = HTTP 200 *and* the body contains HEALTH_MATCH. The status alone isn't
# enough: PHP's built-in server answers 200 with a page that is only a parse error.
# Once the app answers but stays unhealthy for UNHEALTHY_GRACE_S, give up early
# rather than waiting out HEALTH_TIMEOUT, so a broken edit fails in seconds.
# On failure, prints the response text and the app log tail (restart_app passes
# this back to the agent).

UNHEALTHY_GRACE_S="${UNHEALTHY_GRACE_S:-5}"

wait_healthy() {
  local deadline=$((SECONDS + HEALTH_TIMEOUT)) first_answer="" resp code="" body=""
  while [ "$SECONDS" -lt "$deadline" ]; do
    resp="$(compose exec -T app curl -s --max-time 10 -w $'\n%{http_code}' \
      "$HEALTH_URL" 2>/dev/null || true)"
    code="${resp##*$'\n'}"
    body="${resp%$'\n'*}"
    if [ "$code" = 200 ] && grep -qF -- "$HEALTH_MATCH" <<<"$body"; then
      return 0
    fi
    if [ -n "$code" ] && [ "$code" != 000 ]; then
      first_answer="${first_answer:-$SECONDS}"
      [ $((SECONDS - first_answer)) -ge "$UNHEALTHY_GRACE_S" ] && break
    fi
    sleep 0.25
  done
  echo "app is not healthy: $HEALTH_URL returned HTTP ${code:-no response}" >&2
  if [ -n "$body" ]; then
    echo "--- response (tags stripped, first 1500 chars)" >&2
    sed -e 's/<[^>]*>//g' -e 's/&quot;/"/g' <<<"$body" | grep -v '^[[:space:]]*$' \
      | head -c 1500 >&2
    echo >&2
  fi
  echo "--- app log (last 30 lines)" >&2
  compose logs --no-color --tail 30 app >&2 || true
  return 1
}
