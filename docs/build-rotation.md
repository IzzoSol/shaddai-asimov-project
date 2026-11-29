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

### 2026-11-28 9:00 PM ET — asimov1-tech (Asimov-1 Tech)
- **Built:** `asimov-1-tech/tools/13_leg_kinematics.py` (stdlib only, CPU, SIM ONLY). Closed-form sagittal leg kinematics (hip pitch / knee / ankle pitch): FK, IK with flat-foot ankle solve, fail-closed checks against `data/joints.json` (unreachable or out-of-range targets are rejected, never clamped), a 50 Hz cycloid swing-foot trajectory with FK round-trip verification and peak joint speeds, a squat sweep, and a stick-figure + joint-trace PNG preview.
- **Files:** `asimov-1-tech/tools/13_leg_kinematics.py`, `asimov-1-tech/previews/leg_swing_kinematics.png`, `asimov-1-tech/README.md`, `site/src/data/projects.json` (tool/test counts, removed stale README-count limit), this log.
- **Runs:** yes. `--self-test` → 8/8; swing (0.15 m step, 0.05 m clearance, 0.6 s) → 31 ticks, FK round-trip err 8e-17 m, knee 36.8–72.3°, peak knee 184 deg/s. Squat sweep: proposed ankle limit (±45°) is the binding constraint below ~0.43 m hip height. `python3 tests/run_all.py` → 26/26.
- **Limits:** thigh/shank/ankle lengths are PROPOSAL (scaled from 1.2 m height), sagittal plane only; Menlo publishes no joint-speed limits so speeds are reported, not judged.
- **Next step:** expose as `asimov1 legik` in the CLI/MCP, and feed tool 04 step plans through the IK to flag infeasible gaits.
- Status unchanged: live.
