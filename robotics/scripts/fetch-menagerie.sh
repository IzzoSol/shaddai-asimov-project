#!/usr/bin/env bash
# Sparse, LFS-free fetch of just the Menagerie models we use (all BSD-3-Clause).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/vendor/mujoco_menagerie"
MODELS=("$@"); [[ ${#MODELS[@]} -eq 0 ]] && MODELS=(unitree_go2 unitree_g1 berkeley_humanoid)
export GIT_LFS_SKIP_SMUDGE=1
if [[ ! -d "$DEST/.git" ]]; then
  mkdir -p "$ROOT/vendor"
  git clone --depth 1 --filter=blob:none --sparse https://github.com/google-deepmind/mujoco_menagerie.git "$DEST"
fi
git -C "$DEST" sparse-checkout add "${MODELS[@]}"
echo "ok: ${MODELS[*]} in $DEST (each model folder has its own LICENSE)"
