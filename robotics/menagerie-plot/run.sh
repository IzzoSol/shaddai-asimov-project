#!/usr/bin/env bash
# Usage: ./run.sh [go2|g1|berkeley_humanoid] [extra run.py flags]
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
ROBOT="${1:-go2}"; shift || true
case "$ROBOT" in go2) M=unitree_go2;; g1) M=unitree_g1;; berkeley_humanoid) M=berkeley_humanoid;; *) echo "robot: go2|g1|berkeley_humanoid"; exit 2;; esac
"$DIR/../scripts/fetch-menagerie.sh" "$M"
VENV="$DIR/../mujoco-starter/.venv"   # share the starter's venv
if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv "$VENV"; "$VENV/bin/pip" install -U pip; "$VENV/bin/pip" install -r "$DIR/../mujoco-starter/requirements.txt"
fi
export MUJOCO_GL="${MUJOCO_GL:-egl}"
exec "$VENV/bin/python" "$DIR/run.py" --robot "$ROBOT" "$@"
