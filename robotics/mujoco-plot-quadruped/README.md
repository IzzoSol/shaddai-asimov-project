# MuJoCo plot quadruped: optimized CPG trot + tree-row inspection

SIM ONLY. Original code, MIT. Python 3 + numpy + MuJoCo (`pip install mujoco`, Apache-2.0), CPU only
(default run ~41 s, self-test ~5 s, unit tests <1 s). Tested with mujoco 4.0.1 / numpy 2.5.

An original ~6.2 kg toy quadruped (box torso, 4 legs × hip + knee pitch, position-controlled joints) on a
stylized plot with two rows of 6 trees. This moves past a hand-built gait:

- **Gait:** a 6-parameter CPG trot (frequency, hip amplitude, knee lift, lift phase, hip/knee offsets),
  diagonal legs in phase. Steering by left/right stride scaling from a lane-keeping heading error.
- **Optimizer:** cross-entropy method (24 samples × 10 iterations, elitism) on CPU. Each candidate runs
  a short episode: walk, stop at 2 trees and scan, under 2 conditions (nominal, and lower friction +
  12% heavier + 5° start yaw). Objective: walking speed (capped at 0.5 m/s), minus cost of transport,
  tilt, lane error and stop error; falls cost heavily.
- **Inspection waypoint follower:** walks the lane between the rows, starts braking with a speed-dependent
  lead, stops beside each tree pair, settles 0.4 s and logs a 1 s "scan": stop error along the row,
  lane offset, body sway (camera shake) and lean. A scan is OK if stop error < 15 cm, lane offset < 20 cm,
  sway < 1.5° and lean < 8°.
- **Comparison:** the hand-set baseline trot and the optimized trot on a 6 s straight lane and on the
  full 6-tree mission over 8 trials (trial 1 nominal; others friction 0.6–1.2, mass ×0.85–1.15,
  start yaw ±10°).

```
pip install mujoco numpy
python3 plot_quadruped.py --self-test
python3 tests/test_plot_quadruped.py
python3 plot_quadruped.py --png previews/plot_quadruped.png --save-params previews/optimized_params.json
python3 plot_quadruped.py --params previews/optimized_params.json      # skip CEM, just evaluate
python3 plot_quadruped.py --iters 20 --pop 32 --seed 3 --json out.json # bigger search
```

Exit codes: 0 ok, 1 a check failed (optimized gait fell or did not finish every mission), 2 bad input or
mujoco missing.

Default run (seed 0, see `previews/plot_quadruped_run.txt`):

| | baseline (hand-set) | optimized (CEM) |
|---|---|---|
| CPG params f, hip, knee, phase, hip off, knee off | 2.0 Hz, 0.25, 0.50, 0, 0, 0 | 2.74 Hz, 0.221, 0.178, −0.742, −0.036, 0.171 |
| straight lane 6 s | fell, 0.03 m/s, CoT 8.95, tilt 19.5° rms | 0.70 m/s, CoT 1.04, lane 2 mm rms, tilt 1.2° rms |
| mission: falls / complete (8 trials) | 8 / 0 | 0 / 8 |
| mission: scans OK | 3 / 48 | 48 / 48 |
| mission: median reached | 1.0 m | 6.0 m (all trees) |
| mission: median speed, CoT, lane rms | – | 0.70 m/s, 1.06, 8 mm |
| mission time (nominal) | – | 19.9 s (stop errors −1 to +2 cm, sway < 0.9°) |

The optimized gait also finished the nominal mission at friction 0.3 and with a 50% heavier torso
(checked by hand, not part of the default run).

Preview: top = top-down plot (trees green, baseline path red, optimized blue, dots = scan stops);
bottom left = CEM best (blue) and population mean (grey) per iteration; bottom right = torso height
over time (baseline red, optimized blue).

Limits: the model is a toy and every number (sizes, masses, kp = 40 N m/rad, 12 N m torque limit,
damping, friction) is our own guess, not a real robot. 2-DoF sagittal legs (no hip roll), so turning is
only by stride scaling. Flat ground; trees are visual only (no collision), so "scan" is a logged stop, not
a sensor model. Mechanical CoT uses |τ·q̇| with no motor/electrical losses. CEM ran on 2 training
conditions with one seed; the hand-set baseline is deliberately a first guess, and a hand-tuned trot
(3 Hz, 0.15, 0.4) also walks, so the gain over careful hand tuning is smaller than the table suggests.
Not validated on hardware.
