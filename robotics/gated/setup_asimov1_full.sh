#!/usr/bin/env bash
# HEAVY, NOT RUN by us. Full Asimov 1 (CAD + electrical + sim + software), no Git LFS blobs.
# Licenses: CERN-OHL-S-2.0 (hardware), GPL-2.0 (software). Stays in gitignored vendor/.
# Not GPU-bound, but a real build needs the DIY kit or self-sourced BOM (https://manual.asimov.inc).
# For the CPU sim showcase use scripts/fetch-asimov1-sim.sh + asimov1-plot/ instead (that one IS tested).
set -euo pipefail
source "$(dirname "$0")/_guard.sh"   # sets VENDOR and skips LFS; GPU not required here
DEST="$VENDOR/asimov-1-full"
if [[ ! -d "$DEST/.git" ]]; then git clone --depth 1 https://github.com/menloresearch/asimov-1.git "$DEST"; fi
cd "$DEST"
python3 scripts/generate_fabrication_manifest.py --check || echo "manifest check failed (needs STEP/STL files that LFS skipped?)"
echo "Next: read README.md, mechanical/README.md, FABRICATION_MANIFEST.csv, then the assembly manual."
echo "Sim viewer (needs mujoco): python3 -m mujoco.viewer --mjcf=sim-model/asimov_1_27dof/xml/asimov_1_27dof.xml"
