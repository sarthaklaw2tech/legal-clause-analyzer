#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo "Python is missing. Install it from https://www.python.org/downloads/ and try again."
  exit 1
fi
exec python3 start.py
