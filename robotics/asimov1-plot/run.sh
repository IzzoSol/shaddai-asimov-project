#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
"$DIR/../scripts/fetch-asimov1-sim.sh"
VENV="$DIR/../mujoco-starter/.venv"
if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv "$VENV"; "$VENV/bin/pip" install -U pip; "$VENV/bin/pip" install -r "$DIR/../mujoco-starter/requirements.txt"
fi
export MUJOCO_GL="${MUJOCO_GL:-egl}"
exec "$VENV/bin/python" "$DIR/run.py" "$@"
