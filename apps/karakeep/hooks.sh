# Snapshot hooks for build_snapshot.sh (sourced; compose() and app.conf are defined).
# The seed runs without Meilisearch (`compose run --no-deps`): it only enqueues one
# search-index job per bookmark into queue.db. The settle step then runs the app with its
# workers and Meilisearch, so the index is built and saved in db/meili with the snapshot.

snapshot_after_seed() {
  compose up -d --wait meili
}

snapshot_settle() {
  local want got i
  want="$(sudo python3 - "$EPISODE_DIR/db/db.db" <<'PY'
import sqlite3, sys
print(sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True).execute("select count(*) from bookmarks").fetchone()[0])
PY
)"
  for i in $(seq 1 120); do
    got="$(compose exec -T app curl -s -H "Authorization: Bearer $DB_SECRET" \
      http://meili:7700/indexes/bookmarks/stats | python3 -c 'import json,sys; d=json.load(sys.stdin); print(0 if d.get("isIndexing") else d.get("numberOfDocuments",0))' 2>/dev/null || echo 0)"
    [ "$got" = "$want" ] && { echo "settle: search index has $got/$want bookmarks"; return 0; }
    sleep 1
  done
  echo "settle: search index has ${got:-0}/$want bookmarks after 120 s" >&2
  compose logs --tail 40 app >&2
  return 1
}

snapshot_after_stop() {
  compose stop --timeout 30 meili
}
