#!/bin/sh
# Starts the tool that sets the scales of the cat sprites (for developers).
#   ./sprite-sizer.sh [scales.json]
# The first start creates .venv next to this script and installs PySide6 into it.
set -e
root=$(cd "$(dirname "$0")" && pwd)
if ! "$root/.venv/bin/python" -c "import PySide6" 2>/dev/null; then
  echo "sprite-sizer: setting up .venv, once" >&2
  python3 -m venv "$root/.venv"
  "$root/.venv/bin/pip" install -q -r "$root/requirements.txt"
fi
exec "$root/.venv/bin/python" "$root/tools/sprite_sizer.py" "$@"
