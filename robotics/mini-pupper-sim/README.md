# Mini Pupper-scale servo-level trot sim (sim only)

Original stdlib-only Python (CPU, no installs). A small **dynamic** sim of a ~0.56 kg,
12-servo hobby quadruped trotting on flat ground, built to answer one question: how
good do cheap position servos have to be before an open-loop trot stops working?
No Mini Pupper or Pupper code is used; the leg IK is adapted from our own
`robotics/unitree-go2-gait/` tool at a smaller scale.

- rigid-body trunk in 3D (quaternion, body-frame angular velocity, box inertia), 1 kHz
- four massless 3-DoF legs; feet come from FK of the **actual servo output angles**
- point-foot contact: spring-damper normal force (never pulls), Coulomb friction via an
  anchored stick spring that slides past mu x Fn; slip = anchor travel
- hobby servo per joint: 50 Hz PWM command with zero-order hold, P loop with deadband,
  output speed limit, gear backlash (play operator)
- open-loop trot (diagonal pairs, duty 0.5), swing matched to ground speed at lift-off
  and touchdown
- reports stays-up / fell (trunk height, tilt > 35 deg, trunk touching floor), forward
  speed vs command, pitch/roll, slip, joint torque J^T F vs an assumed stall torque, and a
  deadband x speed-limit sweep
- fail-closed: bad inputs rejected (exit 2); IK failures, joint-limit hits, non-finite
  state, falls and p99 torque above the stall guess fail the run (exit 1)

```bash
python3 pupper_servo_sim.py                     # 0.15 m/s trot + servo sweep + PNG
python3 pupper_servo_sim.py --deadband 4 --speed 3 --no-sweep
python3 pupper_servo_sim.py --json run.json
python3 pupper_servo_sim.py --self-test         # 16 checks
python3 tests/test_pupper_sim.py                # 7 unittest cases
```

![sim preview](previews/mini_pupper_sim.png)

Left, top to bottom: forward position (white) vs commanded (grey); pitch (orange) and
roll (blue), +-10 deg full scale; foot contact bars (blue FL, green FR, yellow RL, red RR);
trunk height. Right: servo sweep, rows = deadband 0.5 / 2 / 4 / 6 / 8 deg (top to bottom),
columns = speed limit 10.5 / 6 / 4 / 2.5 / 1.5 rad/s (left to right); green = walks
(>= 50% of commanded speed, tilt < 15 deg), yellow = stays up but barely walks, red = fell.

Default (0.15 m/s command, 2.5 Hz trot, 0.5 deg deadband, 10.5 rad/s, 1 deg backlash):
stays up, 0.083 m/s achieved (55% of command), pitch/roll RMS 2.8 / 2.7 deg, max tilt
5.8 deg, p99 joint torque 0.26 N m (peak 0.50 N m at touchdown spikes), 0.54 m of total
foot slip over 0.28 m travelled (0.29 m of it under real load); most slip is scuffing at
lift-off and touchdown, mostly on the rear feet. Sweep: walks up to 2 deg deadband down to
2.5 rad/s; at 4 deg and above it stalls or shuffles backwards; 1.5 rad/s barely walks at
any deadband. **It never falls in this grid**: the low, wide body just stops making
progress, so "falls" is not the failure mode here; "stops walking" is.

**Limits:** every number (mass, box size, hip spacing, 20/50/60 mm leg links, joint
ranges, servo speed/deadband/backlash/kp, 0.30 N m stall torque, contact stiffness,
mu = 0.6) is an approximate guess, not a measured or official Mini Pupper value. Legs are
massless and the servo always reaches its angle regardless of load (torque is only
checked, not fed back), so servo sag/compliance is not modelled. Point feet, flat ground,
straight line, open loop (no IMU feedback). Sweep results are from one 4 s run per cell
and are not monotonic (e.g. 4 deg / 2.5 rad/s happens to walk). Not validated against a
real robot or a physics engine; nothing here talks to hardware. MIT, like the rest of the repo.
