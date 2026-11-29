# cpu-rl-lab: our CPU stand-in for the GPU robot-learning loop

SIM ONLY. Original code, MIT. Python 3 + numpy, CPU only. MuJoCo (`pip install mujoco`, Apache-2.0) is
optional and is used only to cross-check the arm dynamics. Tested with numpy 2.5.5, mujoco 4.0.1 and
Python 3.13. Default run ~33 s, self-test ~3 s, unit tests ~4 s.

**This is not Isaac Lab or Isaac Sim, and it runs no NVIDIA code.** Isaac Lab needs Linux and an NVIDIA
GPU, and we have not run it. This folder is a small CPU version of the same workflow shape (batched envs,
managers, randomization, PPO), so we can build and test the training loop here before any GPU run.

## What it does

A top-down planar 2-link arm (links 0.50 m and 0.40 m, 1.0 kg and 0.8 kg, torque limits 3.0 and
1.5 N·m) sits at the end of a plot bed. Seedlings are planted in three rows (x = 0.3, 0.5, 0.7 m) at
0.15 m spacing. Each episode the arm starts at a random pose and has 2 s (100 control steps at 50 Hz,
4 × 5 ms physics substeps) to reach a seedling and settle. An episode counts as a success if, at the
end, the hand is within 3 cm of the seedling and moving slower than 0.1 m/s.

- `vecenv.py`: batched environment. `VecReachEnv(n)` steps N arms as one numpy array.
  - `ArmDynamics`: manipulator equations M(q) q̈ + C(q, q̇) + friction = τ. Friction is viscous plus
    Coulomb (tanh). Integration is semi-implicit Euler.
  - `ObservationManager`: joint cos/sin, joint velocities, hand-to-target vector and target (10 values).
  - `RewardManager`: weighted terms (distance, near bonus, settle bonus, joint-velocity and
    action-rate penalties), with per-term episode sums.
  - `TerminationManager`: separate *terminated* (joint speed > 25 rad/s) and *truncated* (time out)
    flags.
  - `Randomizer`: draws per-env link-mass and joint-friction scales at every reset.
  - Auto-reset: finished envs reset inside `step()`. `info["final_obs"]` keeps the pre-reset observation
    so PPO can bootstrap V(s_T) on time outs instead of treating them as failures.
- `ppo.py`: our numpy PPO. It has a tanh MLP with hand-written backprop, Adam, running observation
  normalization, GAE(γ = 0.98, λ = 0.95) with episode cuts, a clipped surrogate (ε = 0.2), a
  state-independent Gaussian log-std, global grad-norm clipping and a linear learning-rate decay
  (3e-3 → 3e-4).
- `cpu_rl_lab.py`: runs training (64 envs × 64 steps × 300 iterations = 1.23 M env steps), then
  evaluation, robustness, throughput, the MuJoCo cross-check and the PNG. It has its own PNG writer.

Baselines:

- **random:** uniform torques.
- **scripted:** analytic IK (nearest elbow solution) plus a joint PD controller that knows only the
  nominal arm. Its gains come from a 5-point sweep on a separate seed.

Evaluation is deterministic (mean action) on **held-out off-grid seedlings**: anywhere along a row,
±4 cm off the row line. Each setting runs 256 episodes.

```
pip install numpy                     # + optional: pip install mujoco (dynamics cross-check)
python3 cpu_rl_lab.py --self-test     # 10 checks
python3 tests/test_cpu_rl_lab.py      # 13 tests (MuJoCo test skips if not installed)
python3 cpu_rl_lab.py --png previews/cpu_rl_lab.png --json out.json
python3 cpu_rl_lab.py --iters 100 --n-envs 256   # other budgets
```

## Results (seed 1, `previews/cpu_rl_lab_run.txt`)

Training took 1.23 M env steps in 30.6 s, about 40 k steps/s including PPO updates. Training success
(the last 256 episodes, sampled actions) went 0.00 → 0.45 at 0.31 M steps → 0.80 at 0.62 M → 0.89 at
1.23 M. Mean return went −85 → +28.

| held-out seedlings (256 eps) | policy | scripted IK-PD | random |
|---|---|---|---|
| nominal arm | **0.94** | 0.98 | 0.00 |
| train DR (mass ×0.8–1.2, friction ×0.5–2) | **0.94** | 0.98 | 0.00 |
| wide DR (mass ×0.5–1.5, friction ×0–4) | **0.93** | 0.96 | 0.00 |
| both links 2× heavy (outside training range) | **0.73** | 0.66 | 0.00 |

On the grid seedlings used in training, with train DR: policy 0.89, scripted 0.97, random 0.00.
Median final distance: policy ~9–12 mm, scripted 0–3 mm.

- The tuned scripted controller still beats PPO inside the training range. PPO only comes out ahead
  when both links are 2× heavy, where the fixed PD gains overshoot.
- CPU env throughput (zero action, single-threaded numpy): N = 1: 5.1 k/s, N = 16: 81 k/s,
  N = 64: 296 k/s, N = 256: 769 k/s, N = 1024: 1.31 M steps/s. With policy sampling: N = 64: 150 k/s,
  N = 256: 313 k/s. Batching is the whole speed-up; one env is Python-overhead bound.
- MuJoCo cross-check: friction off, same torque sequence for 1 s. The max joint-angle difference is
  3.1e-3 rad (our 1 ms Euler vs MuJoCo RK4).

## Tests

**Self-test (10 checks):**

- the vectorized env matches single-env stepping bit-for-bit
- auto-reset with final obs
- kinetic energy is conserved for a free arm (drift 4e-4)
- GAE matches a hand computation
- the PPO clipped-loss gradient matches a finite difference (6.5e-11)
- MLP backprop matches a finite difference
- IK hits every seedling
- DR varies mass and friction
- 40 PPO iterations raise return (−79 → −44)
- the arm dynamics match MuJoCo

**Unit tests (13):** the checks above, plus:

- GAE trace cut at done
- per-term reward sums equal the episode return
- Adam on a quadratic
- running normalization matches batch statistics
- the clipped gradient with heavy clipping
- a short training run beats random
- the scripted baseline reaches the grid

## Limits

- This is our CPU stand-in, not Isaac Lab. There is no GPU, no Isaac Sim rendering or USD assets, and
  no Isaac Lab API. The class names only mirror the workflow idea.
- The arm is a planar 2-DOF toy with no contacts, no gravity (top-down), no actuator model and no
  sensor noise by default. The physical values are guesses.
- The policy is still weaker than a tuned IK-PD controller in-distribution. Results are from one seed
  and one hyperparameter setting. We tuned lr and γ in three short trials before fixing them.
- Throughput numbers are for this 8-core box with single-threaded numpy. They are not comparable to
  GPU simulators.

## Next step

- Swap the arm for the MuJoCo plot quadruped (`../mujoco-plot-quadruped/`) batched as N `MjData`s with
  a heading-command task, and reuse `ppo.py` unchanged.
- Add seeds × 3 and an asymmetric critic.
- Once a Linux + NVIDIA GPU box exists, port the same reach task to an Isaac Lab manager-based env and
  compare learning curves at equal env steps.
