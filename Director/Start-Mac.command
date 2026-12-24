#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
if ! python3 -c 'import sys;sys.exit(sys.version_info<(3,10))'; then
  echo "Install Python 3.10 or newer from python.org."
  read -r -p "Enter to exit"
  exit 1
fi
exec python3 app.py "$@"
