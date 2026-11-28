#!/usr/bin/env bash
# Shallow-fetch selected open-source robotics repos into robotics/vendor/.
# No LFS smudge, no weights, no huge CAD unless you opt in.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VENDOR="$ROOT/vendor"
mkdir -p "$VENDOR"

# GIT_LFS_SKIP_SMUDGE prevents CAD / mesh / weight pointers from downloading blobs.
export GIT_LFS_SKIP_SMUDGE=1

usage() {
  cat <<'TXT'
Usage: fetch.sh <target> [<target> ...]
       fetch.sh list
       fetch.sh small

Clones into robotics/vendor/<name> with --depth 1 and no Git LFS blobs.

  list    Print available targets
  small   Permissive, modest-size code repos useful as a first working set
          (opendog-v3, mini-pupper, so-arm100, stanford-quadruped)

Special:
  asimov-1        software/docs sparse checkout (CAD skipped)
  asimov-1 --full  full clone, still no LFS blobs; can be large
  isaac-lab, isaac-sim, isaac-gr00t, cosmos, genesis, lerobot, newton, openpi
                  not in "small"; clone only when you mean to work on them
TXT
}

# name|url|note
TARGETS_TEXT='
opendog-v3|https://github.com/XRobots/openDogV3.git|MIT
mini-pupper|https://github.com/mangdangroboticsclub/mini_pupper.git|Apache-2.0
stanford-quadruped|https://github.com/stanfordroboticsclub/StanfordQuadruped.git|MIT
cheetah-software|https://github.com/mit-biomimetics/Cheetah-Software.git|MIT
pupper-v3|https://github.com/Nate711/pupperv3-monorepo.git|GPL-3.0
kangaroo|https://github.com/pal-robotics/kangaroo_robot.git|Apache-2.0
open-duck-mini|https://github.com/apirrone/Open_Duck_Mini.git|Apache-2.0
so-arm100|https://github.com/TheRobotStudio/SO-ARM100.git|Apache-2.0
openarm|https://github.com/enactic/openarm.git|Apache-2.0
berkeley-humanoid-lite|https://github.com/HybridRobotics/berkeley-humanoid-lite.git|MIT
opensourceleg|https://github.com/neurobionics/opensourceleg.git|LGPL-2.1
osl-hardware|https://github.com/AIROB-Lab/The-AIROB-Open-Source-Leg-Prosthesis-OSL-2.0-Hardware-Design.git|CERN-OHL-P-2.0
otto-diy|https://github.com/OttoDIY/OttoDIYLib.git|GPL-3.0
lerobot|https://github.com/huggingface/lerobot.git|Apache-2.0
mujoco|https://github.com/google-deepmind/mujoco.git|Apache-2.0
mujoco-menagerie|https://github.com/google-deepmind/mujoco_menagerie.git|per-model
genesis|https://github.com/Genesis-Embodied-AI/genesis-world.git|Apache-2.0
robosuite|https://github.com/ARISE-Initiative/robosuite.git|MIT
newton|https://github.com/newton-physics/newton.git|Apache-2.0
isaac-lab|https://github.com/isaac-sim/IsaacLab.git|BSD-3-Clause
isaac-sim|https://github.com/isaac-sim/IsaacSim.git|Apache-2.0 plus NVIDIA extra terms
isaac-gr00t|https://github.com/NVIDIA/Isaac-GR00T.git|Apache-2.0 code, NVIDIA Open Model weights
cosmos|https://github.com/NVIDIA/cosmos.git|OpenMDW-1.1
openpi|https://github.com/Physical-Intelligence/openpi.git|Apache-2.0
nvidia-skills|https://github.com/NVIDIA/skills.git|Apache-2.0
unitree-ros|https://github.com/unitreerobotics/unitree_ros.git|BSD-3-Clause
jetson-inference|https://github.com/dusty-nv/jetson-inference.git|MIT
gazebo|https://github.com/gazebosim/gz-sim.git|Apache-2.0
freecad|https://github.com/FreeCAD/FreeCAD.git|LGPL-2.1
asimov-1|https://github.com/menloresearch/asimov-1.git|CERN-OHL-S-2.0 + GPL-2.0
'

list_targets() {
  echo "Available targets:"
  printf '%s\n' "$TARGETS_TEXT" | awk -F'|' 'NF==3 {printf "  %-24s %-12s %s\n", $1, $3, $2}'
}

url_for() {
  local name="$1"
  printf '%s\n' "$TARGETS_TEXT" | awk -F'|' -v n="$name" '$1==n {print $2; exit}'
}

license_for() {
  local name="$1"
  printf '%s\n' "$TARGETS_TEXT" | awk -F'|' -v n="$name" '$1==n {print $3; exit}'
}

clone_plain() {
  local name="$1"
  local url="$2"
  local dest="$VENDOR/$name"
  if [[ -d "$dest/.git" ]]; then
    echo "already present: $dest"
    return 0
  fi
  echo "cloning $name ($url)"
  git clone --depth 1 "$url" "$dest"
}

clone_asimov() {
  local full="${1:-}"
  local dest="$VENDOR/asimov-1"
  local url
  url="$(url_for asimov-1)"
  if [[ -d "$dest/.git" ]]; then
    echo "already present: $dest"
    return 0
  fi
  if [[ "$full" == "--full" ]]; then
    echo "cloning asimov-1 FULL (no LFS blobs). This can still be large."
    git clone --depth 1 "$url" "$dest"
  else
    echo "cloning asimov-1 software/docs only (skip CAD). Pass --full for the rest."
    git clone --depth 1 --filter=blob:none --sparse "$url" "$dest"
    git -C "$dest" sparse-checkout set --cone \
      README.md HARDWARE-LICENSE.txt SOFTWARE-LICENSE.txt \
      software firmware sim simulation docs documentation || true
    # Best-effort sparse set; if paths differ, the checkout still has the LICENSE files.
  fi
}

SMALL_TARGETS=(opendog-v3 mini-pupper so-arm100 stanford-quadruped)

if [[ $# -lt 1 ]]; then
  usage
  exit 2
fi

if [[ "$1" == "list" ]]; then
  list_targets
  exit 0
fi

if [[ "$1" == "-h" || "$1" == "--help" ]]; then
  usage
  exit 0
fi

if [[ "$1" == "small" ]]; then
  set -- "${SMALL_TARGETS[@]}"
fi

while [[ $# -gt 0 ]]; do
  target="$1"
  shift
  extra=""
  if [[ "$target" == "asimov-1" && "${1:-}" == "--full" ]]; then
    extra="--full"
    shift
  fi
  url="$(url_for "$target")"
  if [[ -z "$url" ]]; then
    echo "unknown target: $target" >&2
    echo "Run: $0 list" >&2
    exit 1
  fi
  echo "== $target  license: $(license_for "$target") =="
  if [[ "$target" == "asimov-1" ]]; then
    clone_asimov "$extra"
  else
    clone_plain "$target" "$url"
  fi
done

echo "done. checkouts are in $VENDOR (gitignored)."
