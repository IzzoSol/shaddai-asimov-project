# MuJoCo plot-quadruped starter

**Status: runnable now (CPU).** This is original S.A.P. code, MIT like the rest of the repo. It depends on [MuJoCo](https://github.com/google-deepmind/mujoco) (Apache-2.0) only.

A small quadruped walks a scripted diagonal trot through a stylized tree plot. No NVIDIA GPU, no ROS, no downloaded meshes or weights.

## Run

```bash
cd robotics/mujoco-starter
./run.sh
```

That creates a local `.venv`, installs `requirements.txt`, and writes:

- `outputs/preview.png` — one frame of the walk
- `outputs/walk.gif` — a short loop (stays in `outputs/`, gitignored)

A checked-in [`preview.png`](preview.png) shows a run from this branch, so you can see the scene without executing it.

Useful flags (passed through `run.sh`):

```bash
./run.sh --no-render          # physics only, good on a tight machine
./run.sh --steps 4000
./run.sh --width 480 --height 270 --stride 30
```

On headless Linux the script sets `MUJOCO_GL=egl` if you have not set it. If EGL is missing, try `MUJOCO_GL=osmesa ./run.sh`.

Manual venv:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
MUJOCO_GL=egl .venv/bin/python run.py
```

## What you should see

The process prints MuJoCo’s version, the final torso position, and `ok`. A healthy run keeps torso `z` around 0.2 m and moves a little in `x`/`y`. If `z` drops below about 0.08 m, the gait has probably fallen — still useful as a physics smoke test, but adjust `trot_targets()` in `run.py` before you treat it as a walker.

## What to build next

- Swap this body for a Menagerie model (`../scripts/fetch.sh mujoco-menagerie`) and keep the tree plot. Check that model’s folder license first.
- Drive the actuators from a learned policy later (LeRobot or Isaac Lab on a GPU host) instead of the sine trot.
- Export a short clip into EduTwin / the Asimov site as a “plot inspector” sketch.

Do not add this starter to a GPU-only path. It exists so the ThinkPad gate still has a real robot simulation to run.
