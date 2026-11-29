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

### 2026-11-28 11:02 PM ET — unitree-g1 (Unitree G1 in the plot)
- **Built:** `robotics/unitree-g1-walk/g1_walk_pattern.py` (stdlib only, CPU, SIM ONLY, original code). A G1-scale walking pattern generator: fail-closed footstep plan (stride/width/timing limits), ZMP reference with double-support hand-over, cart-table preview control with integral action (Riccati by iteration, 1.6 s preview, 100 Hz rollout on x and y), cycloid swing-foot height, and checks that the planned ZMP stays inside the stance foot (single support) and the two-foot convex hull (double support). Writes a top-down + lateral-trace PNG and an optional JSON timeline.
- **Files:** `robotics/unitree-g1-walk/g1_walk_pattern.py`, `robotics/unitree-g1-walk/tests/test_g1_walk.py`, `robotics/unitree-g1-walk/README.md`, `robotics/unitree-g1-walk/previews/g1_walk_pattern.png`, `site/src/data/projects.json` (unitree-g1 real[]/limits/link), this log.
- **Runs:** yes. `--self-test` → 12/12; `python3 tests/test_g1_walk.py` → 4/4. Default 8-step walk (0.20 m stride, 0.6 s single / 0.15 s double support): 9.35 s / 935 ticks, max ZMP tracking error 8 mm, min single-support slack 24 mm, min double-support slack 41 mm, 0 violations, CoM ends within 0.3 mm of the mid-feet target. A too-short preview horizon on a fast gait is caught and reported as violations.
- **Limits:** CoM height (0.66 m), foot size and stride limits are approximate G1-scale guesses, not measured values; constant CoM height, flat ground, straight line only; no joint-level IK or dynamics; not wired into the MuJoCo model (`robotics/menagerie-plot/` lives on another branch).
- **Next step:** add turning footsteps and a leg IK pass that turns the CoM + swing-foot timeline into joint targets, then replay it on the Menagerie G1 in the plot runner.
- Status unchanged: tested.

### 2026-11-29 12:20 AM ET — berkeley-humanoid (Berkeley Humanoid in the plot)
- **Built:** `robotics/berkeley-humanoid-gains/stance_gain_study.py` (stdlib only, CPU, SIM ONLY, original code). A stance PD gain study for a ~16 kg humanoid: analytic minimum joint gain from the gravity stiffness (Hessian of potential energy, Jacobi eigenvalues) plus linearised sag prediction, checked against a nonlinear 3-link sagittal sim (ankle/knee/hip, mass matrix from COM Jacobians, Coriolis by differencing M, 1 kHz) with ZOH joint PD, sensing delay, torque limits, pushes, fall detection and a foot-tipping check. Sweeps gains, finds the largest tolerable delay, writes a PNG and optional JSON.
- **Files:** `robotics/berkeley-humanoid-gains/stance_gain_study.py`, `robotics/berkeley-humanoid-gains/tests/test_stance_gains.py`, `robotics/berkeley-humanoid-gains/README.md`, `robotics/berkeley-humanoid-gains/previews/stance_gain_study.png`, `site/src/data/projects.json` (berkeley-humanoid real[]/limits/link/tag), this log.
- **Runs:** yes. `--self-test` → 13/13 (energy drift 0.001 J passive, sim sag matches linear prediction within 0.16°); `python3 tests/test_stance_gains.py` → 5/5. Default sweep (5 ms delay): kp_min 133 N m/rad; kp 80/120 fall, 150 tips the foot at 1.0 s, 200/300/500 hold (worst sag 4.1/2.0/1.1°), 800 chatters at the torque limit and tips. kp 200 survives a 0.3 rad/s push with up to 8 ms delay. Finding: damping sized from the mass-matrix diagonal falls at kp 300 / 5 ms; sizing it from each joint's apparent inertia holds.
- **Limits:** link lengths, masses, torque limits and foot size are approximate guesses for a robot of this class; both legs lumped into one sagittal chain; rigid joints, no motor dynamics or friction; numbers are not the MuJoCo model's gains; not wired into `robotics/menagerie-plot/` (another branch).
- **Next step:** read the Menagerie model's link masses/inertias into the same study so its kp_min can be compared with the gain the plot script uses, and add a lateral (hip roll) chain.
- Status unchanged: tested.

### 2026-11-29 2:05 AM ET — unitree-go2 (Unitree Go2 in the plot)
- **Built:** `robotics/unitree-go2-gait/go2_trot_gait.py` (stdlib only, CPU, SIM ONLY, original code). A Go2-scale quadruped gait generator: per-leg 3-DoF analytic IK (hip abduction, thigh, calf, knee-back branch) with an FK round trip on every sample, trot / lateral-sequence walk phase scheduler with duty factor, Raibert-style foot placement (hip velocity incl. yaw rate x stance/2, so turning works), cycloid swing paths with raised-cosine lift, walk body sway + static stability margin check, trot CoM-to-diagonal check, and fail-closed reach / joint-limit / joint-speed checks (reported, never clamped). Writes a top-down footfall + gait diagram + FL joint-trace PNG and an optional JSON timeline.
- **Files:** `robotics/unitree-go2-gait/go2_trot_gait.py`, `robotics/unitree-go2-gait/tests/test_go2_gait.py`, `robotics/unitree-go2-gait/README.md`, `robotics/unitree-go2-gait/previews/go2_trot_gait.png`, `site/src/data/projects.json` (unitree-go2 real[]/limits/link), this log.
- **Runs:** yes. `--self-test` → 13/13 (IK∘FK round trip < 1e-9 rad over a joint grid, both sides); `python3 tests/test_go2_gait.py` → 6/6. Default 0.4 m/s trot (2 Hz, duty 0.5, 4 cycles): 401 ticks at 200 Hz, 16 footfalls, 0 failures, FK round-trip error 1.2e-16 m, peak joint speed 6.6 rad/s, FL thigh 37–68°, calf −121 to −96°; steady-state touchdown/lift-off at ±50 mm in the hip frame as predicted, CoM up to 29.6 mm off the diagonal (matches geometry). 0.15 m/s walk (0.8 Hz, duty 0.8): min static margin 32 mm; without sway it drops to −3.5 mm and the plan fails. Turning trot (0.3 m/s, 0.6 rad/s) passes. A 1.2 m/s command at 0.6 Hz is caught (3212 joint-limit/workspace failures, exit 1).
- **Limits:** link lengths, hip offsets, joint ranges and the 30 rad/s speed limit are approximate Go2-scale guesses, not measured values; kinematics only (no dynamics, torques or balance control — trot stability on a real robot is not shown); flat ground, fixed body height, no roll/pitch; not wired into `robotics/menagerie-plot/` (another branch).
- **Next step:** export the joint timeline in the Menagerie Go2 joint order and replay it as PD targets in the plot runner, then add body pitch/roll and stairs-height swing.
- Status unchanged: tested.
