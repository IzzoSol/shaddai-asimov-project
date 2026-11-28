#!/usr/bin/env bash
# CPU-only starter. Creates a local venv and runs the plot quadruped.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-python3}"
if [[ ! -x "$DIR/.venv/bin/python" ]]; then
  "$PY" -m venv "$DIR/.venv"
  "$DIR/.venv/bin/pip" install -U pip
  "$DIR/.venv/bin/pip" install -r "$DIR/requirements.txt"
fi
# Prefer EGL for headless Linux; fall back to whatever MuJoCo finds.
export MUJOCO_GL="${MUJOCO_GL:-egl}"
exec "$DIR/.venv/bin/python" "$DIR/run.py" "$@"
