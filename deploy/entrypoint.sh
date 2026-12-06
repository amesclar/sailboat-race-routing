#!/bin/sh
# Start the one container: restore the SQLite file, then replicate it while uvicorn serves.
#
# A Cloud Run instance has no disk of its own, so the database is a file rebuilt from the bucket on
# every cold start and kept there while the instance lives. `replicate -exec` is the process tree:
# Litestream exits when uvicorn does, and Cloud Run sees one pid to signal.
set -eu

database="${DATABASE_PATH:-/data/app.db}"
bucket="${LITESTREAM_BUCKET:-route-planner-516903-planner-data}"
port="${PORT:-8080}"
config=/tmp/litestream.yml

mkdir -p "$(dirname "$database")"

# Written here rather than checked in so the bucket is one environment variable. Litestream also
# reads its own environment expansion, which is exactly the kind of second rule this avoids.
cat > "$config" <<EOF
dbs:
  - path: $database
    replicas:
      - type: gs
        bucket: $bucket
        path: sqlite/app.db
        sync-interval: 10s
EOF

# The first deploy has no replica yet, and that is not a failure: `-if-replica-exists` restores when
# there is one and leaves the empty directory alone when there is not.
if [ ! -s "$database" ]; then
  litestream restore -if-replica-exists -config "$config" "$database"
fi

exec litestream replicate -config "$config" -exec "uvicorn app.main:app --host 0.0.0.0 --port $port"
