#!/usr/bin/env bash
# Creates a local virtual environment (.venv in the skill folder) and installs
# the Python dependencies into it - no global Python changes.
# Note: installing packages requires internet access to PyPI.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
VENV="$ROOT/.venv"

python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet -r "$SCRIPT_DIR/requirements.txt"

echo "Done. Run the CLI with:"
echo "  $VENV/bin/python $SCRIPT_DIR/mqtt_control.py --help"
