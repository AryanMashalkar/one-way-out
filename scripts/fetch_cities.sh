#!/usr/bin/env bash
# Fetch each city one at a time (Overpass rate-limits), log to /tmp/cities.log.
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8
for c in "Sausalito" "Tiburon" "Orinda" "Lafayette" "Piedmont" "Los Gatos"; do
  echo "=== $c" >> /tmp/cities.log
  .venv/Scripts/onewayout.exe fetch "$c" >> /tmp/cities.log 2>&1 || echo "FAILED $c" >> /tmp/cities.log
  sleep 20
done
echo "ALL DONE" >> /tmp/cities.log
