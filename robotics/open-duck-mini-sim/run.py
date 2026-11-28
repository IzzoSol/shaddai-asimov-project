#!/usr/bin/env python3
"""Open Duck Mini v2 as a small 'plot ambassador' in the S.A.P. tree plot (CPU only).

Original S.A.P. glue (MIT). The robot model is NOT vendored: fetch it with
../scripts/fetch-open-duck.sh (Apache-2.0, apirrone/Open_Duck_Mini).

What it does: stands on its feet (a leg pose found by search, held by the model's
position actuators), then looks around at the trees with neck/head and wiggles its
antennae. NOT a walking controller: Open Duck's trained walking policy needs its
own observation pipeline (see README for the upstream path).
"""
from __future__ import annotations
import argparse, math, sys
from pathlib import Path
import mujoco, numpy as np

ROOT = Path(__file__).resolve().parent
SCENE = ROOT.parent / "vendor" / "Open_Duck_Mini" / "mini_bdx" / "robots" / "open_duck_mini_v2" / "scene_position.xml"
STAND = {"hip_pitch": -0.02, "knee": 0.2, "ankle": -0.18}
TREES = [(0.45, 0.35, 0.55), (-0.4, 0.5, 0.45), (0.3, -0.5, 0.5), (-0.55, -0.35, 0.6)]


def build():
    if not SCENE.exists():
        sys.exit(f"missing {SCENE}\nrun: robotics/scripts/fetch-open-duck.sh")
    spec = mujoco.MjSpec.from_file(str(SCENE)); wb = spec.worldbody
    spec.body("base").add_freejoint()
    wb.add_light(pos=[1, -1, 2], dir=[-0.4, 0.3, -1], diffuse=[0.8, 0.8, 0.75])
    for i, (x, y, s) in enumerate(TREES):
        b = wb.add_body(name=f"tree{i}", pos=[x, y, 0])
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.025 * s * 2, 0.3 * s * 1.6, 0], pos=[0, 0, 0.3 * s * 1.6],
                   rgba=[0.35, 0.24, 0.14, 1], contype=0, conaffinity=0)
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_ELLIPSOID, size=[0.17 * s * 2, 0.17 * s * 2, 0.12 * s * 2],
                   pos=[0, 0, 0.62 * s * 1.6], rgba=[0.16, 0.42, 0.20, 1], contype=0, conaffinity=0)
    return spec.compile()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--steps", type=int, default=3000); p.add_argument("--stride", type=int, default=150)
    p.add_argument("--width", type=int, default=480); p.add_argument("--height", type=int, default=270)
    p.add_argument("--output-dir", type=Path, default=ROOT / "outputs"); p.add_argument("--no-render", action="store_true")
    a = p.parse_args()
    m = build(); d = mujoco.MjData(m)
    names = [m.actuator(i).name for i in range(m.nu)]; idx = {n: i for i, n in enumerate(names)}
    base = np.zeros(m.nu)
    for side in ("left", "right"):
        for j, v in STAND.items(): base[idx[f"{side}_{j}"]] = v
    d.qpos[2] = 0.30; mujoco.mj_forward(m, d)
    rend = None if a.no_render else mujoco.Renderer(m, height=a.height, width=a.width)
    cam = mujoco.MjvCamera(); mujoco.mjv_defaultCamera(cam); cam.distance, cam.azimuth, cam.elevation = 0.9, 145, -12; cam.lookat[:] = (0, 0, 0.15)
    frames = []
    for i in range(a.steps):
        t = i * m.opt.timestep; ctrl = base.copy()
        if t > 1.0:  # settle first, then look around
            k = t - 1.0
            ctrl[idx["head_yaw"]] = 0.6 * math.sin(2 * math.pi * 0.35 * k)
            ctrl[idx["neck_pitch"]] = 0.15 * math.sin(2 * math.pi * 0.2 * k)
            ctrl[idx["left_antenna"]] = 0.5 * math.sin(2 * math.pi * 1.2 * k)
            ctrl[idx["right_antenna"]] = -0.5 * math.sin(2 * math.pi * 1.2 * k)
        d.ctrl[:] = ctrl; mujoco.mj_step(m, d)
        if rend is not None and i % a.stride == 0:
            rend.update_scene(d, camera=cam); frames.append(rend.render().copy())
    up = abs(d.xmat[m.body("base").id].reshape(3, 3)[2, 2]); z = float(d.qpos[2])
    upright = bool(up > 0.9 and z > 0.12)
    print(f"open_duck_mini_v2: z={z:.3f} uprightness={up:.3f} upright={upright}")
    if rend is not None:
        rend.close(); import imageio.v2 as imageio
        a.output_dir.mkdir(parents=True, exist_ok=True)
        imageio.imwrite(a.output_dir / "open_duck.png", frames[len(frames) // 2])
        imageio.mimsave(a.output_dir / "open_duck.gif", frames, duration=a.stride * m.opt.timestep, loop=0)
        print(f"wrote {a.output_dir}/open_duck.png and .gif")
    return 0 if upright else 1


if __name__ == "__main__":
    raise SystemExit(main())
