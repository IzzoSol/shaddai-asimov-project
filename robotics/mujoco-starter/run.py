#!/usr/bin/env python3
"""CPU-only MuJoCo starter: a small quadruped walking a stylized tree plot.

Original S.A.P. code. MIT, same as this repository.
No NVIDIA GPU required. Tested headless with mujoco.Renderer.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "quadruped.xml"

# Diagonal trot: FL+RR in phase, FR+RL opposite.
HIP_ACTUATORS = ("fl_hip", "fr_hip", "rl_hip", "rr_hip")
KNEE_ACTUATORS = ("fl_knee", "fr_knee", "rl_knee", "rr_knee")
TROT_PHASE = {
    "fl_hip": 0.0,
    "rr_hip": 0.0,
    "fr_hip": math.pi,
    "rl_hip": math.pi,
    "fl_knee": 0.0,
    "rr_knee": 0.0,
    "fr_knee": math.pi,
    "rl_knee": math.pi,
}


def trot_targets(t: float) -> dict[str, float]:
    omega = 2.0 * math.pi * 1.4  # 1.4 Hz gait
    hip_amp = 0.35
    knee_bias = -0.55
    knee_amp = 0.45
    targets = {}
    for name in HIP_ACTUATORS:
        targets[name] = hip_amp * math.sin(omega * t + TROT_PHASE[name])
    for name in KNEE_ACTUATORS:
        swing = max(0.0, math.sin(omega * t + TROT_PHASE[name]))
        targets[name] = knee_bias - knee_amp * swing
    return targets


def apply_controls(model: mujoco.MjModel, data: mujoco.MjData, targets: dict[str, float]) -> None:
    for name, value in targets.items():
        data.ctrl[model.actuator(name).id] = value


def simulate(steps: int) -> tuple[mujoco.MjModel, mujoco.MjData]:
    model = mujoco.MjModel.from_xml_path(str(MODEL_PATH))
    data = mujoco.MjData(model)
    # Settle onto the floor before the gait starts.
    for _ in range(200):
        apply_controls(model, data, {name: 0.0 for name in HIP_ACTUATORS} | {name: -0.4 for name in KNEE_ACTUATORS})
        mujoco.mj_step(model, data)
    for step in range(steps):
        apply_controls(model, data, trot_targets(step * model.opt.timestep))
        mujoco.mj_step(model, data)
        if not np.isfinite(data.qpos).all():
            raise RuntimeError(f"simulation diverged at step {step}")
    return model, data


def render_preview(model: mujoco.MjModel, steps: int, out_dir: Path, width: int, height: int, stride: int) -> tuple[Path, Path]:
    import imageio.v2 as imageio

    data = mujoco.MjData(model)
    frames: list[np.ndarray] = []
    renderer = mujoco.Renderer(model, height=height, width=width)
    try:
        cam = mujoco.MjvCamera()
        mujoco.mjv_defaultCamera(cam)
        cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        cam.lookat[:] = (0.15, 0.0, 0.15)
        cam.distance = 1.6
        cam.azimuth = 135
        cam.elevation = -20

        for _ in range(200):
            apply_controls(model, data, {name: 0.0 for name in HIP_ACTUATORS} | {name: -0.4 for name in KNEE_ACTUATORS})
            mujoco.mj_step(model, data)

        for step in range(steps):
            apply_controls(model, data, trot_targets(step * model.opt.timestep))
            mujoco.mj_step(model, data)
            if step % stride == 0:
                renderer.update_scene(data, camera=cam)
                frames.append(renderer.render().copy())
    finally:
        renderer.close()

    if not frames:
        raise RuntimeError("no frames were rendered")

    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / "preview.png"
    gif_path = out_dir / "walk.gif"
    imageio.imwrite(png_path, frames[len(frames) // 2])
    imageio.mimsave(gif_path, frames, duration=stride * model.opt.timestep, loop=0)
    return png_path, gif_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Asimov MuJoCo plot-quadruped starter.")
    parser.add_argument("--steps", type=int, default=2500, help="physics steps after settle (default: 2500)")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=360)
    parser.add_argument("--stride", type=int, default=20, help="render every N steps")
    parser.add_argument("--no-render", action="store_true", help="physics only, skip PNG/GIF")
    args = parser.parse_args()

    if not MODEL_PATH.exists():
        print(f"missing model: {MODEL_PATH}", file=sys.stderr)
        return 2

    print(f"MuJoCo {mujoco.__version__}  model={MODEL_PATH.name}  steps={args.steps}")
    model, data = simulate(args.steps)
    z = float(data.qpos[2])
    xy = (float(data.qpos[0]), float(data.qpos[1]))
    print(f"final torso xy=({xy[0]:.3f}, {xy[1]:.3f})  z={z:.3f}")
    if z < 0.08:
        print("warning: torso is very low; the gait may have fallen", file=sys.stderr)

    if not args.no_render:
        png_path, gif_path = render_preview(
            model, args.steps, args.output_dir, args.width, args.height, args.stride
        )
        print(f"wrote {png_path}")
        print(f"wrote {gif_path}")

    print("ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
