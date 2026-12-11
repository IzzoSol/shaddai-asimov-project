# Robotics build rotation log

Hourly rotation: each run works on the NEXT project in `site/src/data/projects.json` order, cycling back to the first after the last.

Order: asimov1-parts, asimov1-tech, asimov1-plot, unitree-g1, berkeley-humanoid, unitree-go2, open-duck-mini, opendog-v3, mini-pupper, seedling-arm, lerobot, openarm, mujoco-plot-starter, menagerie-plot, genesis, isaac-lab, gr00t, cosmos, jetson, asimov1-cad, printable-designs, open-source-leg, forest-twin, sap-tech

## Entries

### 2026-11-28 8:03 PM ET — asimov1-parts (Asimov-1 parts explorer)
- **Built:** `asimov-1-tech/tools/12_print_bed_planner.py` (stdlib only, CPU). Tries all 6 axis-aligned orientations per printable part (flattest first), skips hardware-flagged parts, shelf-packs bounding-box footprints into plates per assembly, verifies no overlap/out-of-bed, and writes a PNG plate preview with a stdlib zlib PNG writer.
- **Files:** `asimov-1-tech/tools/12_print_bed_planner.py`, `asimov-1-tech/previews/print_plates_left_leg_256.png`, `asimov-1-tech/README.md`, `site/src/data/projects.json` (added to real[]), this log.
- **Runs:** yes. `python3 tools/12_print_bed_planner.py --self-test` → 7/7; 256 mm bed: 246 parts fit on 29 plates, 5 too big. Left leg: 51 fit on 5 plates, 1 too big. `python3 tests/run_all.py` → 25/25 (auto-picks up the new tool).
- **Limits:** sizes are sim-mesh bounding boxes, not real print geometry; plate count is an estimate.
- **Next step:** split too-big parts suggestion (cut planes per axis) and expose the planner via the CLI (`asimov1 plates`) and the parts explorer page.
- Status unchanged: live.
