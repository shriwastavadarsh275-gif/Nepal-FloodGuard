#!/bin/sh
# Mac/Linux: ./run_demo.sh   (opens the offline demo; works from any folder)
cd "$(dirname "$0")" || exit 1
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1; then exec "$py" -m nepal_quake demo "$@"; fi
done
echo "Python 3.10+ was not found. Install it from https://www.python.org/downloads/ and try again."; exit 1
