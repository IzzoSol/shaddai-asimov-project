#!/usr/bin/env bash
# Sparse fetch of ONLY asimov-1/sim-model (URDF + MJCF + STL meshes, ~120 MB).
# Licenses: CERN-OHL-S-2.0 (hardware) / GPL-2.0 (software). Kept in gitignored vendor/.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; DEST="$ROOT/vendor/asimov-1"
export GIT_LFS_SKIP_SMUDGE=1
if [[ ! -d "$DEST/.git" ]]; then
  mkdir -p "$ROOT/vendor"
  git clone --depth 1 --filter=blob:none --sparse https://github.com/menloresearch/asimov-1.git "$DEST"
fi
git -C "$DEST" sparse-checkout set sim-model
echo "ok: Asimov 1 sim-model in $DEST (read HARDWARE-LICENSE.txt / SOFTWARE-LICENSE.txt upstream)"
