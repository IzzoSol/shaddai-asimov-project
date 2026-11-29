# SO-ARM100-scale seedling pick-and-place: grasp physics + varied demos

SIM ONLY. Original code, MIT. Python 3 stdlib only, runs on CPU in under a second.

This replaces two shortcuts in the seedling demo:

- **Grasp check instead of "carried at the tool point".** Every 5 ms tick the seedling plug's
  gravity + inertial load `m·|a − g|` (tool acceleration from FK of the min-jerk joint path) is
  compared with a two-finger friction pinch `2·μ·F_grip` (1.5× safety). If it is short, the plug slips.
  A grip above the crush limit is also flagged. On release the fingers open and the plug drops once
  friction can no longer hold it; it then falls ballistically and must land inside the pot.
- **Varied demos instead of one scripted path.** Each episode samples seedling and pot positions,
  an operator speed (log-normal), waypoint jitter and grasp-height error from a seeded RNG. If the jaw
  closes above or below the plug, or too far to the side, the grasp misses.

It also has analytic 5-DoF IK (top-down grasp, wrist tilts up to 60° for high waypoints) with an FK
round trip, gravity torques per joint vs an assumed continuous servo torque, and a joint-speed limit.
Episodes are written as 30 Hz JSONL frames (`state` = 5 joints + gripper, `action` = next frame's
state).

```
python3 so_arm_grasp.py --self-test
python3 tests/test_so_arm_grasp.py
python3 so_arm_grasp.py --png previews/so_arm_grasp.png --jsonl /tmp/episodes.jsonl
python3 so_arm_grasp.py --speed 3        # fast operator: fails closed on joint speed
python3 so_arm_grasp.py --grip-force 0.4 # weak grip: slips and missed pots
```

Exit codes: 0 ok, 1 success rate below `--min-success` (0.7), 2 bad input.

Preview: top-down (left; base is the grey dot, seedlings on the right, pots as circles, green = success,
red = failure, lines from seedling to landing point), side view of episode 0 at keyframes
(amber = carrying), and episode 0's grip margin in newtons.

**Limits:** link lengths, masses, servo torque/speed, μ, plug size/mass and the crush limit are
approximate guesses, not measured SO-ARM100 values. Friction is a point Coulomb model (no torsional
slip, no deformation of the plug or the fingers); kinematic arm (no servo tracking error or
compliance); the seedling does not tip or bounce in the pot. The JSONL frames are not yet in
LeRobot format and nothing was tested on a real arm.
