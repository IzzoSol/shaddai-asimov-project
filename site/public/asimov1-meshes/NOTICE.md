# Asimov 1 part meshes — CERN-OHL-S-2.0

This folder is **not** part of the MIT-licensed site code. Everything in it is licensed under the
**CERN Open Hardware Licence Version 2 – Strongly Reciprocal (CERN-OHL-S-2.0)**. The full text is in `LICENSE`.

## Origin
The geometry comes from the Asimov 1 simulation model by **Menlo Research**:
https://github.com/menloresearch/asimov-1 (`sim-model/asimov_1_25dof`), hardware licence CERN-OHL-S-2.0.

## What was changed
- The model's link meshes were split into parts, decimated to about 320k triangles in total and quantised
  (`source/asimov.json`, `source/asimov.bin`). Part numbers were matched to Menlo's CAD by the Asimov-1 teardown build in this repository
  (`asimov-1-tech/site/assets/teardown/`).
- `*.glb`: one file per robot link, one named node per part (`p<id>`), positions in the link frame, compressed with meshopt
  (`site/tools/build-asimov-meshes.py` rebuilds them from `source/`).
- No part was redesigned. Display colours are chosen by the site viewer.

## Source
`source/` holds the quantised model these GLBs are generated from. The original CAD and URDF are in Menlo Research's repository above.
Under the licence, anyone who distributes these files or a product based on them must keep this notice and make the source available under the same licence.

This is an independent project. It is not affiliated with or endorsed by Menlo Research. The Menlo mark is part of the source geometry; ask them before using the robot in advertising. This is not legal advice.
