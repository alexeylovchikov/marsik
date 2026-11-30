#!/bin/sh
# Starts Marsik from source. The first start creates .venv next to this script
# and installs PySide6 into it.
set -e
root=$(cd "$(dirname "$0")" && pwd)
if ! "$root/.venv/bin/python" -c "import PySide6" 2>/dev/null; then
  echo "marsik: setting up .venv, once" >&2
  python3 -m venv "$root/.venv"
  "$root/.venv/bin/pip" install -q -r "$root/requirements.txt"
fi
cd "$root"
exec .venv/bin/python -m marsik "$@"
