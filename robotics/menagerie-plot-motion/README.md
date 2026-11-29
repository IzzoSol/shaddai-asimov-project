# Menagerie plot motion: Go2 trots the tree lane (our PD + trot, CEM-tuned)

SIM ONLY. Original code, MIT. Python 3 + numpy + MuJoCo (`pip install mujoco`, Apache-2.0), CPU only
(default run ~3.5 min, self-test ~3 s, unit tests ~2 s). Tested with mujoco 4.0.1 / numpy 2.5.

The original `robotics/menagerie-plot/` (PR #1) drops Menagerie robots into the plot and holds a pose.
This folder moves the Go2 past that: it walks a 6 m lane between two rows of trees.

**Third-party model, not committed.** On first run the script fetches `unitree_go2/go2.xml`, its
`LICENSE` (BSD-3-Clause) and the 16 OBJ meshes it references from MuJoCo Menagerie (`MENAGERIE_REF`,
default `main`) into `./.cache/unitree_go2/` (gitignored, ~28 MB). The run log records the go2.xml
sha256. Offline with no cache: the script exits 3 and simulates nothing; the model-dependent tests skip.
`GO2_CACHE=/path/to/unitree_go2` points at an existing copy.

Ours (everything except the model):
- **Scene:** ground plane, lane marker, two rows of 7 trees (visual only, no collision), `<include>` of go2.xml.
- **Kinematics:** analytic 3-DoF leg FK/IK for the Go2 leg geometry plus 2 Newton steps (exact to 1e-10 m),
  checked against MuJoCo's own foot positions.
- **Controller:** trot (diagonal pairs half a cycle apart), stance sweep / lift-then-reach swing in a level
  heading frame rotated into the body by measured roll/pitch, attitude leg-length compensation, foot-placement
  speed feedback, lane steering (yaw-rate from lane offset + heading, turned into per-leg stride), joint PD
  torque clipped to the Menagerie motor ctrlrange (23.7 / 23.7 / 45.43 N m). Uses the model's torque motors only.
- **Tuning:** CEM, 8 iters × 16 samples over 9 parameters, 2 conditions × 4 s, objective = speed error, lane,
  tilt, saturation, CoT; falls cost heavily.
- **Comparison:** pose hold (home keyframe under PD), untuned first-guess trot, CEM trot, on the lane and over
  8 trials with friction 0.5–1.0, mass ×0.85–1.2, start yaw ±0.2 rad.

```
pip install mujoco numpy
python3 go2_plot_trot.py --self-test
python3 tests/test_go2_plot_trot.py
python3 go2_plot_trot.py                  # fetch once, tune, compare, write previews/
python3 go2_plot_trot.py --offline        # cache only, never the network
```

Result of the default run (seed 0, `previews/go2_plot_trot_run.txt`):

| controller | falls | lane done | speed | lane rms | tilt rms | peak τ abd/hip/knee (limit 23.7/23.7/45.4) |
|---|---|---|---|---|---|---|
| pose hold | 0 | – (stands) | 0.00 m/s | 0 | 3.1° | 2.1 / 3.0 / 8.7 N m |
| untuned trot | 0 | 0/8 | −0.07 m/s (drifts backwards) | 2 mm | 6.8° | 5.0 / 13.7 / 13.3 N m |
| CEM trot | 0/8 | 8/8 | 0.31 m/s | 4 mm | 2.9° | 9.9 / 16.7 / 27.2 N m, 0% saturated |

Limits: commanded 0.6 m/s but achieves ~0.31 m/s (stride slip / PD lag; the CEM even picked a slightly
negative foot-placement gain, which is not textbook Raibert and is probably compensating that lag); mechanical
CoT 2.8 is high; flat ground, straight lane, trees are visual only; no gravity/feed-forward torque, no state
estimator (uses simulator state), one optimizer seed; G1 and Berkeley Humanoid still only hold poses. Not
validated on hardware; no claim of matching the real robot or its official controller.
