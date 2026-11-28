# Menagerie robots in the tree plot

**Status: runnable now (CPU, tested headless).** Three real robots from [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie) stand in the same stylized tree plot as the starter.

| Robot | Menagerie folder | License | Tested result |
|---|---|---|---|
| `go2` (Unitree Go2 quadruped) | `unitree_go2` | BSD-3-Clause | holds its stance with a slow sway, stays upright |
| `g1` (Unitree G1 humanoid) | `unitree_g1` | BSD-3-Clause | stands, upright |
| `berkeley_humanoid` | `berkeley_humanoid` | BSD-3-Clause | stands, upright (stock kp=10 is too soft, so we raise it to 100) |

```bash
cd robotics/menagerie-plot
./run.sh go2                 # or: g1, berkeley_humanoid
./run.sh g1 --no-render      # physics only
```

`run.sh` sparse-fetches only that model folder (no LFS) into gitignored `robotics/vendor/mujoco_menagerie/` and shares the starter's venv. Outputs (`outputs/<robot>.png` and `.gif`) are gitignored. [`preview.png`](preview.png) is a checked-in sample (left to right: Go2, G1, Berkeley Humanoid).

**What this is not:** a walking controller. The robots hold their Menagerie keyframe pose (the Go2 adds a gentle sway; humanoids just stand, because a uniform sway tips them). Torque-motor models (Go2) are held by a small PD loop in `run.py`; position-actuator models (G1, Berkeley) use their own actuators.

**Menagerie licenses are per model.** Each folder ships its own `LICENSE`; read it before you copy a model into anything we ship. Nothing from Menagerie is committed here.

**Next:** replace the hold with a learned policy (Isaac Lab / MuJoCo Playground on a GPU host, see `../gated/`), or a gait generator.
