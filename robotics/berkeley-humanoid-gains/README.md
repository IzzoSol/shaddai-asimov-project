# Stance PD gain study for a small humanoid (sim only)

Original stdlib-only Python (CPU, no installs). It asks how stiff the joint position gains
of a ~0.9 m / 16 kg humanoid have to be to hold its own standing pose, and answers it two
ways that are checked against each other:

- **analytic:** gravity acts like a negative spring. With joint PD gain `kp`, the pose is
  held only if `kp*I + H_V` is positive definite (`H_V` = Hessian of potential energy), so
  `kp_min = -min eig(H_V)`. The linearised steady-state sag is predicted too.
- **simulated:** nonlinear 3-link sagittal dynamics (ankle, knee, hip; both legs lumped,
  feet flat), 1 kHz integration, 1 kHz zero-order-hold joint PD with a configurable
  sensing delay, torque limits, an optional push, fall detection, and a foot-tipping check
  (ankle torque vs. weight x toe/heel lever).

Default sweep result (5 ms delay): `kp_min` = 133 N m/rad; 80 and 120 fall, 150 stands
but sags ~11 deg and tips the foot, 200 / 300 / 500 hold (sag 4.1 / 2.0 / 1.1 deg), 800
chatters at the torque limit and tips. At kp 200 the stance survives a 0.3 rad/s push with
up to 8 ms of delay.

One thing it turned up: sizing each joint's damping from the diagonal of the mass matrix
overdamps the light internal mode, and with 5 ms of delay that version falls at kp 300.
Sizing damping from each joint's apparent inertia (`1 / (M^-1)_kk`, other joints free)
holds. The self-test keeps both cases.

```bash
python3 stance_gain_study.py                       # sweep, writes previews/stance_gain_study.png
python3 stance_gain_study.py --kp 300 --delay-ms 5 --push 0.4
python3 stance_gain_study.py --gains 150,200,300 --json sweep.json
python3 stance_gain_study.py --self-test           # 13 checks
python3 tests/test_stance_gains.py                 # 5 unittest cases
```

![gain study](previews/stance_gain_study.png)

Left: the standing pose (grey) and where the softest surviving gain ends up (orange).
Middle: worst-joint sag vs. gain (log scale), green = holds within 5 deg, red = fell or
tipped, blue dotted line = analytic `kp_min`. Right: trunk pitch error after a push for
0.8x`kp_min`, 150, 200 and 300.

**Limits:** link lengths, masses, torque limits and foot size are approximate guesses for
a robot of this class, not measured values, and both legs are lumped into one sagittal
chain. Rigid joints, no motor dynamics or friction, flat ground. The numbers are not the
MuJoCo model's gains and nothing here talks to a real robot. MIT, like the rest of the repo.
