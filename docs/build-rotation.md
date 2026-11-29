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

### 2026-11-28 10:05 PM ET — asimov1-plot (Asimov-1 in the plot)
- **Built:** `asimov-1-tech/tools/14_plot_choreography.py` (stdlib only, CPU, SIM ONLY). Plans the plot show as data before rendering: a gaze solver that turns a tree/point target into waist yaw + neck yaw/pitch (neck first with a 5° margin, waist covers the rest, targets past neck+waist reach are rejected, never clamped), a keyframe show (look at each reachable tree, right-arm wave), minimum-jerk 50 Hz blending, an optional per-joint speed cap that stretches segments using the min-jerk peak-speed formula, fail-closed checks of every sample against `data/joints.json`, a JSON timeline export, and a top-down plot + joint-trace PNG.
- **Files:** `asimov-1-tech/tools/14_plot_choreography.py`, `asimov-1-tech/previews/plot_choreography.png`, `asimov-1-tech/README.md`, `site/src/data/projects.json` (asimov1-plot real[]/limits, asimov1-tech tool/test counts), this log.
- **Runs:** yes. `--self-test` → 14/14. Default show with `--max-speed 90`: 3 of 4 trees reachable (tree behind-right at −149° yaw rejected), 13 keyframes, 6 segments retimed, 17.6 s / 882 ticks, peak joint speed 90.0 deg/s (cap held). `python3 tests/run_all.py` → 27/27.
- **Limits:** eye height and joint ranges are PROPOSAL; joints.json names/signs are not mapped to the upstream MJCF yet, so `robotics/asimov1-plot/run.py` (on another branch) does not read the timeline yet; kinematic only, no balance or dynamics.
- **Next step:** add a name/sign map to the MJCF joints and let the plot runner replay the exported timeline instead of its hard-coded sine wave.
- Status unchanged: tested.
