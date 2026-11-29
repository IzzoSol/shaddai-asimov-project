# Engine cross-check: MuJoCo vs Genesis vs our own reference integrator

SIM ONLY. Original code, MIT. Python 3 + numpy, CPU only. MuJoCo (`pip install mujoco`, Apache-2.0) and
Genesis (`pip install genesis-world` plus CPU torch, Apache-2.0) are optional engines. If one is missing,
it is skipped and the rest still run. Tested with mujoco 4.0.1, genesis-world 1.5.0, torch 2.15.0+cpu
and numpy 2.5 on Python 3.13.

The same plot scenarios run in every engine. Each result is scored against a closed-form answer:

| scenario | setup | analytic reference |
|---|---|---|
| drop | 0.2 m, 1 kg box dropped from 1 m; restitution target e = 0.5 | impact at sqrt(2h/g) = 0.4515 s; first bounce apex e²h = 0.25 m; rests at 0.1 m |
| slide | box launched at 2 m/s, μ = 0.5 | stops after v0²/(2μg) = 0.4077 m and v0/(μg) = 0.4077 s; energy lost = μ m g d |
| pendulum | 1 kg bob on a 1 m massless arm, released at 1.0 rad, 20 s | exact period 4·sqrt(I/(mgL))·K(sin(θ0/2)) = 2.1395 s (the small-angle formula gives 2.0064 s); energy conserved |
| log | 0.1 m × 0.6 m, 2 kg log rolling from rest down a 20° slope, μ 0.8 | s = ½·(2/3)·g·sin α·t²; 2.516 m after 1.5 s; no slip, energy conserved |
| seedpod | 0.05 m, 0.1 kg solid-sphere seed pod on the same slope | s = ½·(5/7)·g·sin α·t²; 2.696 m after 1.5 s |

Engines (all at dt = 1 ms):

- **mujoco**: each scenario is one MJCF string (`mjcf(name)`), run with the default Euler integrator.
- **genesis**: `gs.init(backend=gs.cpu)` loads the **same MJCF file** through `gs.morphs.MJCF`. One change:
  Genesis gives hinge dofs a default armature of 0.1 kg m². The MJCF has none, so the adapter sets it to
  0. Use `--genesis-default-armature` to keep the default; the pendulum period then comes out +4.9% long.
  If the import or `gs.init` fails, the adapter records the error and the engine is skipped.
- **ref2d** (`refsim2d.py`): our own small planar rigid-body solver, written for this check. It uses
  semi-implicit Euler with sequential impulses (contact normal ≥ 0, Coulomb friction cone, restitution
  from the pre-solve normal speed above 0.5 m/s, warm starting), 2×2 block pin joints, and a
  position-only penetration/joint correction. Shapes are boxes (corner contacts) and discs (the inertia
  is passed in, so a disc can stand for a cylinder or a sphere).

```
pip install numpy mujoco                    # + optional: pip install genesis-world torch (CPU wheel)
python3 engine_crosscheck.py --self-test    # 11 checks, ~1 s
python3 tests/test_engine_crosscheck.py     # 12 tests; Genesis test skips unless XCHECK_GENESIS=1
python3 engine_crosscheck.py --png previews/engine_crosscheck.png --json out.json
python3 engine_crosscheck.py --engines mujoco,ref2d --scenarios drop,pendulum
```

Exit codes: 0 if every engine/scenario passes the loose sanity check; 1 if any result has a gross error;
2 for bad input or a missing mujoco. The per-result `ok`/`FAIL` column uses tighter tolerances: impact
±3 ms, rest ±3 mm, stop distance ±5%, period ±1%, energy drift ±5%, rolling distance ±3%.

## Default run (`previews/engine_crosscheck_run.txt`), ~25 s total with Genesis kernels already cached

| | MuJoCo | Genesis (CPU) | ref2d (ours) |
|---|---|---|---|
| drop: impact time error | +0.50 ms | +1.48 ms | +1.48 ms |
| drop: first apex (target 0.25 m) | 0.369 m (e_eff 0.61) | 0.369 m (e_eff 0.61) | 0.250 m (e_eff 0.50) |
| drop: settle / rest error | 1.62 s / −0.01 mm | 1.57 s / −0.00 mm | 1.37 s / −0.07 mm |
| slide: stop distance (0.4077 m) | 0.4074 m (−0.09%) | 0.4069 m (−0.22%) | 0.4068 m (−0.24%) |
| slide: stop time (0.4077 s) | 0.432 s (+5.9%, slow soft-contact creep at the end) | 0.417 s (+2.3%) | 0.408 s (+0.06%) |
| pendulum: period (2.13952 s) | 2.13952 s (−0.000%) | 2.13952 s (−0.000%) | 2.13468 s (−0.23%) |
| pendulum: energy drift over 20 s | −0.14% (oscillating, max 0.15%) | +0.14% (max 0.15%) | **−6.0%** (steady loss) |
| log: distance at 1.5 s (2.5164 m) | −0.08%, slip −0.02% | +0.07%, slip 0.00% | +0.07%, slip 0.00% |
| seedpod: distance at 1.5 s (2.6962 m) | −0.16%, slip −0.16% | +0.05%, slip −0.03% | +0.07%, slip 0.00% |
| wall time per simulated second | 0.003–0.007 s | 0.24–0.47 s | 0.007–0.022 s |

14 of 15 results are within tolerance; none have gross errors. What the run shows:

- **Restitution is not portable.** MuJoCo and Genesis both read the MJCF `solref` (time constant
  0.01 s, damping ratio 0.215, which is what a linear spring-damper with e = 0.5 would use). Both bounce
  to the same 0.369 m, an effective e of 0.61. To get a target bounce in MuJoCo, solref has to be
  calibrated; the spring-damper formula is not enough.
- **Our solver loses energy on joints.** The maximal-coordinate pin joint with position projection drains
  about 6% of the pendulum's swing energy in 20 s and shortens the period by 0.23%. MuJoCo and Genesis
  use reduced (joint) coordinates, so they keep it to ±0.15%.
- **Friction and rolling match** across all three engines to within 0.25% of μ g and of (2/3)/(5/7) g sin α.
- Genesis on CPU is about 50–100× slower per simulated second than MuJoCo on these one-body scenes. That
  figure includes our per-step Python state reads, and Genesis is built for large GPU batches, so it is
  not a fair speed test. The first Genesis run also spends ~80 s compiling kernels, which are cached
  after that.

## Limits

- Single-body scenes only, all planar (x-z). ref2d is 2D only, has point/corner contacts and no
  rolling resistance, and its restitution is an exact velocity flip, not a material model.
- One time step (1 ms) and default solver settings per engine. No step-size sweep yet.
- Genesis wall times include Python-side state reads every step. No GPU or batched runs.
- The friction, restitution and mass values are illustrative, not measured plot materials. Not
  validated against real drops or slides.

`previews/engine_crosscheck.png` has six panels: drop height, slide x(t), pendulum energy drift,
pendulum angle, and log and seed-pod distance against the dashed analytic curves. Genesis (green) is
drawn first and is mostly hidden under the MuJoCo/ref2d lines where they agree. The PNG writer is our
own (no matplotlib).
