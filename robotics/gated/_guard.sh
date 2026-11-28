#!/usr/bin/env bash
# Shared guard for GPU-gated setup scripts. Refuses to run on machines that cannot host the stack.
# These scripts have been written from upstream docs but NOT executed by us (no GPU host available).
require_linux_gpu() {
  [[ "$(uname -s)" == "Linux" ]] || { echo "refusing: Linux required (this is $(uname -s))"; exit 3; }
  command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1 || { echo "refusing: no NVIDIA GPU visible (nvidia-smi failed). See docs/NVIDIA_STACK_VERDICT.md"; exit 3; }
}
VENDOR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/vendor"; mkdir -p "$VENDOR"
export GIT_LFS_SKIP_SMUDGE=1   # fetch code only; no weights/LFS blobs
