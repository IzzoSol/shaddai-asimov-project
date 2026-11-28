#!/usr/bin/env bash
# GPU-GATED. NOT RUN by us. Isaac Lab (BSD-3-Clause) on a Linux + NVIDIA GPU host.
# Isaac Sim pieces carry extra NVIDIA terms: https://www.nvidia.com/en-us/agreements/enterprise-software/isaac-sim-additional-software-and-materials-license/
# Usage: gated/setup_isaac_lab.sh [--install]    (default: clone + checks + print next steps)
set -euo pipefail
source "$(dirname "$0")/_guard.sh"; require_linux_gpu
DEST="$VENDOR/IsaacLab"
[[ -d "$DEST/.git" ]] || git clone --depth 1 https://github.com/isaac-sim/IsaacLab.git "$DEST"
echo "cloned to $DEST. Next (read the version table in its README: main targets Isaac Sim 6.2):"
echo "  docs: https://isaac-sim.github.io/IsaacLab/main/source/setup/installation/index.html"
if [[ "${1:-}" == "--install" ]]; then
  cd "$DEST"
  # Upstream entry point; flags can change between releases, so confirm with ./isaaclab.sh --help first.
  ./isaaclab.sh --help | head -20
  ./isaaclab.sh --install
else
  echo "re-run with --install after you have read the docs and accepted the Omniverse/Isaac Sim terms."
fi
