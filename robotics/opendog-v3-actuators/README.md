# OpenDog-class actuator + drivetrain sizing (planning tool, sim only)

Original stdlib-only Python (CPU, no installs). It estimates what each of the 12 joints of a
~20 kg printable quadruped has to deliver while trotting and crouching, then sweeps BLDC motor
classes and belt / cycloid reductions and keeps only the combinations that pass every check.
No upstream OpenDog files or numbers are used; this is our own model.

- leg kinematics (abduction, hip pitch, knee pitch) with FK/IK and numerical Jacobians,
  laid out like our `robotics/unitree-go2-gait/` leg
- demand over one periodic trot cycle: point-mass leg links (`tau = sum m J^T (a - g)`) plus the
  stance foot force (`J^T F`), with a half-sine vertical ground force whose impulse is `m g T / 4`
  per leg; plus a static crouch (all four feet, `m g / 4` each)
- BLDC model: Kv, Kt = 8.27 / Kv (ODrive-style convention), phase resistance, current limit,
  continuous current, usable speed `Kv (0.9 Vbus - I R)` checked at every sample
- reductions: 1-stage belt 3-5:1 (eff 0.95), 2-stage belt 8-20:1 (0.90), cycloid 10-30:1 (0.80);
  motoring and back-driven power use the efficiency in opposite directions
- thermal: RMS current vs continuous rating, copper loss `1.5 R Iq^2`, steady-state winding
  temperature from a thermal resistance
- battery: mean electrical power (driver efficiency, regen off by default, 40 W overhead) and
  runtime for an 8 Ah 6S-class pack (80 % usable)
- fail-closed: a candidate fails on peak current x 1.3 headroom > limit, speed above what the
  sagged bus allows, RMS current > continuous, or winding > 90 C; a joint with no passing
  candidate fails the run (exit 1); out-of-range inputs are rejected (exit 2)
- writes a CSV bill of actuators (no prices), a PNG preview and optional JSON

```bash
python3 actuator_sizing.py                      # 20 kg, 0.6 m/s trot -> previews/*.csv, *.png
python3 actuator_sizing.py --vx 1.2 --freq 2.5 --dyn 1.5
python3 actuator_sizing.py --mass 30 --dyn 2    # knee has no passing actuator -> exit 1
python3 actuator_sizing.py --self-test          # 13 checks
python3 tests/test_actuator_sizing.py           # 7 unittest cases
```

![sizing preview](previews/opendog_v3_actuators.png)

Top: FL joint torque over one trot cycle (purple abduction, blue hip, orange knee; grey bar =
stance; ticks on the right = crouch torque). Middle: joint speeds. Bottom: pass (green) / fail
(red) for every motor x reduction x ratio candidate, one row per joint; white brackets mark the
chosen (lightest passing, then lowest energy) candidate; white lines separate motor classes.

Default run (20 kg, 0.6 m/s trot, 2 Hz, duty 0.55, 0.45 m hip height, 0.30 m crouch, 22 V sagged
bus): peak joint torque abd 12.1 / hip 9.9 / knee 33.3 N m; knee passes in 6 of 36 candidates,
lightest is the example 8308-90kv class on a 20:1 two-stage belt (20 A peak, 9.4 A RMS, ~62 C);
~152 W mean, ~56 min trotting on 142 Wh. See `previews/opendog_v3_actuators.csv`.

**Limits:** every robot, motor and reduction number (mass, link lengths, leg masses, Kv, R,
current ratings, thermal resistance, efficiencies, pack size) is an approximate guess for a robot
of this class, not measured or official data; the motor entries are generic "example" classes,
not specific products, and there are no prices. Ground force is an idealised half-sine with the
CoM centred (no front/rear split, no lateral or braking forces, no body pitch/roll); leg links are
point masses without rotational inertia; straight-line trot only, so abduction never moves;
belt stretch, backlash, cogging and driver current-loop limits are not modelled; thermal is
steady-state only. A planning estimate to check on a bench, not a guarantee. Nothing here talks
to hardware. MIT, like the rest of the repo.
