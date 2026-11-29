# Open Duck Mini walking gait (SIM ONLY, original code)

`duck_walk_gait.py` is our own walking-gait planner for a small (~0.4 m) biped about
the size of Open Duck Mini. Stdlib-only Python, runs on any CPU in under a second. It
plans footsteps, a CoM pattern, swing feet, leg joint targets and an expressive
head/antenna track, then checks all of it before anything is rendered or simulated.

- per-leg analytic IK for a simplified 5-DoF leg (hip yaw, hip roll, hip pitch, knee,
  ankle pitch) and FK; every planned sample goes through an FK round trip. The ankle
  keeps the sole level front-to-back; there is no ankle roll, so the sole rolls with
  the hip roll (reported, and stance roll above 15 deg fails the plan)
- footstep planner: walk in place, forward/backward, turn on the spot, or an arc
  (mid-frame advance + yaw per step, the foot on the turning side goes first, closing
  step at the end, swing/stance sole collision check)
- LIPM (cart-table) CoM pattern from a ZMP reference by preview control with integral
  action, 100 Hz, x and y
- swing feet: cycloid horizontal and yaw blend (zero speed at lift-off/touchdown),
  raised-cosine lift
- head/antenna track synced to the gait phase: head yaw looks 0.5 s ahead into a turn,
  the neck bobs once per step, the antennae wiggle once per stride and flick just after
  their side's foot lands
- fail-closed: reach, leg and head joint limits, joint speeds, stance sole roll, foot
  collision, and the planned ZMP inside the stance sole (single support) or the two-sole
  hull (double support). Violations are listed and the plan fails (exit 1); bad commands
  are rejected up front (exit 2). Nothing is clamped.
- PNG preview and optional JSON timeline (CoM, ZMP, pelvis yaw, 5 joints per leg, head)

```bash
python3 duck_walk_gait.py                  # forward walk, writes previews/duck_walk_gait.png
python3 duck_walk_gait.py --mode inplace   # walk in place
python3 duck_walk_gait.py --mode turn      # turn on the spot, 15 deg per step
python3 duck_walk_gait.py --mode arc --json arc.json
python3 duck_walk_gait.py --step-len -0.03 # backwards
python3 duck_walk_gait.py --self-test      # 16 checks
python3 tests/test_duck_walk.py            # 6 unittest cases
```

![gait preview](previews/duck_walk_gait.png)

Top: top-down soles (blue left, orange right), CoM path (white), planned ZMP (yellow).
Middle: lateral CoM/ZMP in the pelvis frame (grey = ZMP reference) and support bars
(bar = foot on the ground). Below: left-leg joints (purple hip yaw, green hip roll,
blue hip pitch, orange knee, red ankle). Bottom: head track (white neck pitch, purple
head yaw, blue/orange antennae).

Default forward walk (8 steps of 0.04 m + closing step, 0.30 s single / 0.10 s double
support): 5.0 s, 0 violations, ZMP tracking error up to 8.7 mm, ZMP at least 14.4 mm
inside the stance sole, FK round-trip error ~6e-17 m, peak leg joint speed 5.9 rad/s,
stance sole roll up to 12.3 deg. Walk in place, turn on the spot (120 deg in 8 steps)
and a 0.03 m / 10 deg arc also pass. A 0.05 s preview horizon and 0.06 m steps at
0.12 s are caught.

**Limits:** every dimension here (thigh/shin 85 mm, hip height 0.18 m, CoM height
0.20 m, sole 90 x 45 mm, joint ranges, the 10 rad/s servo speed) is an approximate
guess for a robot of this size, not measured from the real robot or its model. LIPM
with constant CoM height and the CoM assumed over the pelvis centre; no full-body
dynamics, torques, servo backlash or contact model, so this does not show the real
robot can walk. The sole rolls with the hip (no ankle roll) while the ZMP check
assumes flat sole contact. Flat ground only. Not yet replayed in the MuJoCo scene in
`robotics/open-duck-mini-sim/`, and nothing here talks to a real robot. This does not
use or include any upstream walking code. MIT, like the rest of the repo.
