# Unitree Go2-scale trot / walk gait generator (sim only)

Original stdlib-only Python (CPU, no installs). It plans foot and joint trajectories for a
small quadruped about the size of a Unitree Go2 and checks them before anything is
rendered or simulated.

- per-leg 3-DoF analytic IK (hip abduction, thigh, calf; knee-back branch) and FK;
  every planned sample goes through an FK round trip
- gait phase scheduler: trot (diagonal pairs) or lateral-sequence walk, with a duty factor
- Raibert-style foot placement: land under the hip at the predicted touchdown time plus
  hip velocity x stance time / 2 (hip velocity includes yaw rate, so turning works)
- swing trajectories: cycloid horizontal blend (zero speed at lift-off and touchdown),
  raised-cosine lift to the clearance height
- walk: smooth body sway away from the swinging leg, and a static stability check
  (CoM projection inside the stance-foot polygon); trot: CoM distance to the diagonal line
- fail-closed: unreachable feet, joint-range and joint-speed violations are listed and fail
  the plan (exit code 1); bad commands are rejected up front (exit code 2); nothing is clamped
- PNG preview and optional JSON timeline

```bash
python3 go2_trot_gait.py                       # 0.4 m/s trot, writes previews/go2_trot_gait.png
python3 go2_trot_gait.py --gait walk --vx 0.15 # statically stable walk
python3 go2_trot_gait.py --vx 0.3 --wz 0.6 --json trot.json
python3 go2_trot_gait.py --self-test           # 13 checks
python3 tests/test_go2_gait.py                 # 6 unittest cases
```

![gait preview](previews/go2_trot_gait.png)

Top: footfalls (blue FL, green FR, yellow RL, red RR) and the CoM path (white).
Middle: gait diagram (bar = foot on the ground). Bottom: FL joint angles over time
(purple abduction, blue thigh, orange calf; grey line = 0 rad).

Default 0.4 m/s trot (2 Hz, duty 0.5): 0 failures, FK round-trip error ~1e-16 m,
peak joint speed 6.6 rad/s, FL thigh 37-68 deg, calf -121 to -96 deg. The walk at
0.15 m/s keeps the CoM at least 32 mm inside the support triangle; without the sway it
dips 3.5 mm outside and the plan fails.

**Limits:** link lengths, hip offsets, joint ranges and the 30 rad/s speed limit are
approximate Go2-scale guesses, not measured or official values. Kinematics only: no
dynamics, torques, contact forces or balance control; the trot is only dynamically
stable on a real robot, and nothing here proves that. Flat ground, fixed body height,
no roll/pitch. The Raibert velocity-error term is not modelled because the body follows
the command exactly. Not yet wired into the MuJoCo plot runner (`robotics/menagerie-plot/`
lives on another branch), and nothing here talks to a real robot. MIT, like the rest of the repo.
