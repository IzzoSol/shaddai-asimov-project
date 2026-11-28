#!/usr/bin/env python3
"""Asimov 1 (Menlo/Asimov Inc open humanoid) standing in the S.A.P. tree plot. CPU only.

Original S.A.P. glue (MIT). The robot model is NOT in this repo: fetch it with
../scripts/fetch-asimov1-sim.sh (CERN-OHL-S-2.0 / GPL-2.0, upstream menloresearch/asimov-1).

Uses the 27-DoF MJCF (fixed base). The motion is KINEMATIC (we set joint angles and
call mj_forward): a friendly arm wave plus a look-around. It is a showcase/visual
check, not a physics or balance controller (upstream says locomotion policy is on its roadmap).
"""
from __future__ import annotations
import argparse, math, sys
from pathlib import Path
import mujoco, numpy as np

ROOT = Path(__file__).resolve().parent
XML = ROOT.parent / "vendor" / "asimov-1" / "sim-model" / "asimov_1_27dof" / "xml" / "asimov_1_27dof.xml"
TREES = [(0.9, 0.7, 1.0), (-0.8, 0.9, 0.8), (0.7, -0.9, 0.9), (-1.0, -0.6, 1.1)]


def build():
    if not XML.exists():
        sys.exit(f"missing {XML}\nrun: robotics/scripts/fetch-asimov1-sim.sh")
    spec = mujoco.MjSpec.from_file(str(XML)); wb = spec.worldbody
    root = wb.first_body(); root.pos = [0, 0, 0.64]  # pelvis height so the feet reach the ground
    tex = spec.add_texture(name="plot_grid", type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER,
                           width=256, height=256, rgb1=[0.36, 0.46, 0.30], rgb2=[0.28, 0.38, 0.24])
    mat = spec.add_material(name="plot_ground", texrepeat=[8, 8], texuniform=True)
    mat.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "plot_grid"
    wb.add_geom(name="plot_floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[6, 6, 0.1], material="plot_ground")
    wb.add_light(pos=[1.5, -1.5, 3], dir=[-0.4, 0.4, -1], diffuse=[0.85, 0.85, 0.8])
    for i, (x, y, s) in enumerate(TREES):
        b = wb.add_body(name=f"plot_tree{i}", pos=[x, y, 0])
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.06 * s, 0.6 * s, 0], pos=[0, 0, 0.6 * s], rgba=[0.35, 0.24, 0.14, 1], contype=0, conaffinity=0)
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_ELLIPSOID, size=[0.38 * s, 0.38 * s, 0.28 * s], pos=[0, 0, 1.45 * s], rgba=[0.16, 0.42, 0.20, 1], contype=0, conaffinity=0)
    return spec.compile()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--frames", type=int, default=48); p.add_argument("--width", type=int, default=480); p.add_argument("--height", type=int, default=360)
    p.add_argument("--output-dir", type=Path, default=ROOT / "outputs"); p.add_argument("--no-render", action="store_true")
    a = p.parse_args()
    m = build(); d = mujoco.MjData(m)
    q = lambda n: m.joint(n).qposadr[0]
    rend = None if a.no_render else mujoco.Renderer(m, height=a.height, width=a.width)
    cam = mujoco.MjvCamera(); mujoco.mjv_defaultCamera(cam); cam.distance, cam.azimuth, cam.elevation = 3.2, 95, -6; cam.lookat[:] = (0, 0, 0.55)
    frames = []; clearance = []
    for i in range(a.frames):
        t = i / a.frames * 2 * math.pi
        d.qpos[:] = m.qpos0
        d.qpos[q("right_shoulder_pitch_joint")] = 2.3
        d.qpos[q("right_shoulder_roll_joint")] = 0.35
        d.qpos[q("right_elbow_joint")] = -0.5 + 0.7 * math.sin(2 * t)
        d.qpos[q("neck_yaw_joint")] = 0.5 * math.sin(t)
        mujoco.mj_forward(m, d)
        clearance.append(float(d.geom_xpos[:, 2].min()))
        if rend is not None:
            rend.update_scene(d, camera=cam); frames.append(rend.render().copy())
    print(f"asimov_1_27dof: nq={m.nq} bodies={m.nbody} lowest geom z={min(clearance):.3f} (feet on ground ~0)")
    if rend is not None:
        rend.close(); import imageio.v2 as imageio
        a.output_dir.mkdir(parents=True, exist_ok=True)
        imageio.imwrite(a.output_dir / "asimov1.png", frames[a.frames // 8])
        imageio.mimsave(a.output_dir / "asimov1.gif", frames, duration=0.07, loop=0)
        print(f"wrote {a.output_dir}/asimov1.png and .gif")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
