#!/usr/bin/env bash
# GPU-GATED. NOT RUN by us. NVIDIA Isaac GR00T N1.7 (code Apache-2.0; weights under the NVIDIA Open Model License).
# Inference needs 1 GPU with 16GB+ VRAM; fine-tuning 40GB+ recommended (upstream README).
# Steps mirror the upstream README "Installation" section for dGPU (CUDA 12.8, Python 3.12).
# Usage: gated/setup_gr00t.sh [--install]
set -euo pipefail
source "$(dirname "$0")/_guard.sh"; require_linux_gpu
DEST="$VENDOR/Isaac-GR00T"
[[ -d "$DEST/.git" ]] || git clone --depth 1 --recurse-submodules https://github.com/NVIDIA/Isaac-GR00T "$DEST"
echo "cloned to $DEST (code only, no weights)."
if [[ "${1:-}" == "--install" ]]; then
  command -v uv >/dev/null || { echo "install uv first: https://github.com/astral-sh/uv"; exit 4; }
  cd "$DEST"
  bash scripts/deployment/dgpu/install_deps.sh   # CUDA paths etc. (see scripts/deployment/README.md for Jetson/Spark variants)
  uv sync --python 3.12
  uv run python -c "import gr00t; print('GR00T installed successfully')"
  echo "weights: accept the NVIDIA Open Model License, then 'uv run huggingface-cli login' and download per the README. Never commit weights."
else
  echo "re-run with --install on a dGPU host. Jetson/Spark: follow scripts/deployment/ in the checkout."
fi
