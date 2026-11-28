#!/usr/bin/env bash
# Sparse fetch of only the Open Duck Mini v2 MuJoCo model (Apache-2.0, ~28 MB with meshes).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; DEST="$ROOT/vendor/Open_Duck_Mini"
export GIT_LFS_SKIP_SMUDGE=1
if [[ ! -d "$DEST/.git" ]]; then
  mkdir -p "$ROOT/vendor"
  git clone --depth 1 --filter=blob:none --sparse https://github.com/apirrone/Open_Duck_Mini.git "$DEST"
fi
git -C "$DEST" sparse-checkout set mini_bdx/robots/open_duck_mini_v2
echo "ok: Open Duck Mini v2 model in $DEST (Apache-2.0, see LICENSE there)"
