# OpenArm-scale 7-DoF arm: kinematics, dynamics and a force-controlled wiping task

SIM ONLY. Original code, MIT. Python 3 + numpy, CPU (default run ~16 s, self-test ~45 s).

A humanoid-scale 7-DoF arm model (shoulder pitch/roll/yaw, elbow, forearm yaw, wrist pitch, pad roll)
with:

- **Kinematics:** forward kinematics, 6×7 geometric Jacobian, damped-least-squares IK on position +
  orientation with a null-space pull toward an "at the table" posture (the 7th DoF), random restarts.
- **Dynamics:** recursive Newton-Euler inverse dynamics (gravity, Coriolis, inertia, reflected rotor
  inertia) and the joint mass matrix from link-COM Jacobians.
- **Contact-rich task:** the arm presses a pad onto a table (spring-damper surface, Coulomb friction with
  a smooth stick zone) and wipes a 10 cm × 20 cm figure-8 while holding a normal-force set point.
  Controller: Cartesian impedance in x/y and orientation, explicit PI force loop on the measured normal
  force (noisy 1 kHz sensor, 40 Hz filter), gravity compensation from a deliberately wrong model
  (+8% mass by default), null-space posture damping. Torques are clipped to assumed limits.
  Reports force tracking error, contact loss, path error, orientation error, torque use and joint
  speed use per joint.

```
python3 openarm_sim.py --self-test
python3 tests/test_openarm_sim.py
python3 openarm_sim.py --png previews/openarm_sim.png --sweep
python3 openarm_sim.py --force 150 --loops 0.5     # too hard a press: fails closed (exit 1)
python3 openarm_sim.py --mass-error 0.25 --mu 0.5  # worse model, stickier surface
```

Exit codes: 0 ok, 1 a check failed (force RMS error > 1.5 N, contact lost > 1% of the wipe, torque limit
hit on > 1% of steps, or a joint speed limit exceeded), 2 bad input.

Self-test checks: IK∘FK round trip on random targets, Jacobian vs finite difference, RNEA gravity
torque = gradient of potential energy, mass matrix (Jacobian formula) = RNEA columns and SPD, energy
conservation of the free arm, null-space motion leaves the pad still, force tracking on the default
wipe, the PI force loop beats feed-forward only, and a 150 N press fails closed.

Default run (15 N, 4 s figure-8, μ = 0.3, k = 2·10⁴ N/m): force RMS error 0.62 N (max 2.4 N), no
contact loss, path RMS error 7.4 mm (max 13.4 mm, mostly friction lag against the 1500 N/m x/y
stiffness), pad tilt ≤ 3.2°, peak torque 30% of the shoulder-pitch limit, peak joint speed 54% of the
elbow limit. See `previews/openarm_sim_run.txt` for the full output and the sweep.

Preview: normal force (blue) vs set point (orange), top-left; |τ|/limit per joint (dark line = limit),
bottom-left; top-down figure-8, desired (orange) vs actual pad path (blue), right.

**Limits:** all link lengths, masses, inertias, rotor inertias, joint/torque/speed limits are guesses for a
humanoid-scale arm, NOT official OpenArm values. The pad is a point contact (no contact patch,
torsional friction or table compliance beyond one spring-damper); the force sensor is ideal apart
from noise and a filter; actuators are ideal torque sources (no current loop, gear backlash, cable or
belt compliance); single arm on a fixed base; semi-implicit Euler at 1 kHz. The force error is mostly
sensor noise, so the number says little about real hardware. Not validated against a physics engine
or the real arm.
