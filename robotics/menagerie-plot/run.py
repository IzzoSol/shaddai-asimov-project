#!/usr/bin/env python3
"""Drop a MuJoCo Menagerie robot into the S.A.P. tree plot (CPU only).

Original S.A.P. glue code (MIT). The robot models are NOT in this repo: fetch
them with ../scripts/fetch-menagerie.sh (each is BSD-3-Clause, see its LICENSE).

The robot holds its Menagerie keyframe pose (the quadruped adds a slow sway).
This is a stand-in-the-plot demo, not a walking controller.
"""
from __future__ import annotations
import argparse, math, sys
from pathlib import Path
import mujoco, numpy as np

ROOT = Path(__file__).resolve().parent
MENAGERIE = ROOT.parent / "vendor" / "mujoco_menagerie"
ROBOTS = {  # name -> (folder, xml, keyframe, camera distance, lookat z)
    "go2": ("unitree_go2", "go2.xml", "home", 2.2, 0.25),
    "g1": ("unitree_g1", "g1.xml", "stand", 3.4, 0.7),
    "berkeley_humanoid": ("berkeley_humanoid", "berkeley_humanoid.xml", "home", 2.6, 0.45),
}
# PD gains (kp, kd) used when the model's actuators are torque motors.
GAINS = {"go2": (40.0, 1.5), "g1": (150.0, 6.0), "berkeley_humanoid": (60.0, 2.5)}
# Position-actuator models: Berkeley's stock kp=10 is too soft to hold itself up here.
KP_OVERRIDE = {"berkeley_humanoid": (100.0, 5.0)}
SWAY = {"go2": 0.04, "g1": 0.0, "berkeley_humanoid": 0.0}  # humanoids just stand: a uniform sway tips them
TREES = [(1.2, 0.9, 1.0), (-1.1, 1.3, 0.8), (0.6, -1.4, 0.7), (-1.6, -0.8, 0.9)]


def build(robot: str) -> tuple[mujoco.MjModel, int]:
    folder, xml, key, *_ = ROBOTS[robot]
    path = MENAGERIE / folder / xml
    if not path.exists():
        sys.exit(f"missing {path}\nrun: robotics/scripts/fetch-menagerie.sh {folder}")
    spec = mujoco.MjSpec.from_file(str(path))
    wb = spec.worldbody
    tex = spec.add_texture(name="plot_grid", type=mujoco.mjtTexture.mjTEXTURE_2D,
                           builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER, width=256, height=256,
                           rgb1=[0.36, 0.46, 0.30], rgb2=[0.28, 0.38, 0.24])
    mat = spec.add_material(name="plot_ground", texrepeat=[8, 8], texuniform=True)
    mat.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "plot_grid"
    wb.add_geom(name="plot_floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[6, 6, 0.1], material="plot_ground")
    wb.add_light(pos=[1.5, -1, 3], dir=[-0.4, 0.3, -1], diffuse=[0.8, 0.8, 0.75])
    for i, (x, y, s) in enumerate(TREES):
        b = wb.add_body(name=f"tree{i}", pos=[x, y, 0])
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.05 * s, 0.5 * s, 0], pos=[0, 0, 0.5 * s],
                   rgba=[0.35, 0.24, 0.14, 1], contype=0, conaffinity=0)
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_ELLIPSOID, size=[0.3 * s, 0.3 * s, 0.22 * s],
                   pos=[0, 0, 1.15 * s], rgba=[0.16, 0.42, 0.20, 1], contype=0, conaffinity=0)
    model = spec.compile()
    if robot in KP_OVERRIDE:
        kp, kd = KP_OVERRIDE[robot]
        model.actuator_gainprm[:, 0] = kp
        model.actuator_biasprm[:, 1] = -kp
        model.actuator_biasprm[:, 2] = -kd
    return model, model.key(key).id


def run(robot: str, steps: int, out: Path | None, stride: int, w: int, h: int) -> int:
    model, kid = build(robot)
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, kid)
    base_ctrl = model.key_ctrl[kid].copy() if model.nu and model.key_ctrl.size else None
    # Torque-motor models (biastype none) need a PD loop toward the keyframe pose.
    is_motor = model.nu > 0 and bool((model.actuator_biastype == 0).all()) and float(model.actuator_gainprm[0, 0]) == 1.0
    jid = model.actuator_trnid[:, 0] if model.nu else None
    qadr = model.jnt_qposadr[jid] if model.nu else None
    dadr = model.jnt_dofadr[jid] if model.nu else None
    kp, kd = GAINS[robot]
    if model.nu:  # target = the keyframe's joint angles (not every keyframe ships ctrl)
        base_ctrl = model.key_qpos[kid][qadr].copy()
    z0 = float(data.qpos[2])
    frames, renderer, cam = [], None, None
    if out is not None:
        import imageio.v2 as imageio  # noqa: F401
        renderer = mujoco.Renderer(model, height=h, width=w)
        cam = mujoco.MjvCamera(); mujoco.mjv_defaultCamera(cam)
        cam.distance, cam.azimuth, cam.elevation = ROBOTS[robot][3], 140, -15
        cam.lookat[:] = (0, 0, ROBOTS[robot][4])
    try:
        for i in range(steps):
            t = i * model.opt.timestep
            if base_ctrl is not None:
                target = base_ctrl + SWAY[robot] * math.sin(2 * math.pi * 0.5 * t)  # slow sway
                if is_motor:
                    tau = kp * (target - data.qpos[qadr]) - kd * data.qvel[dadr]
                    lo, hi = model.actuator_ctrlrange[:, 0], model.actuator_ctrlrange[:, 1]
                    data.ctrl[:] = np.clip(tau, lo, hi) if (hi > lo).all() else tau
                else:
                    data.ctrl[:] = target
            mujoco.mj_step(model, data)
            if not np.isfinite(data.qpos).all():
                print("diverged", file=sys.stderr); return 1
            if renderer is not None and i % stride == 0:
                renderer.update_scene(data, camera=cam); frames.append(renderer.render().copy())
    finally:
        if renderer is not None: renderer.close()
    z = float(data.qpos[2])
    upright = z > 0.6 * z0
    print(f"{robot}: z0={z0:.3f} z={z:.3f} upright={upright}")
    if out is not None and frames:
        import imageio.v2 as imageio
        out.mkdir(parents=True, exist_ok=True)
        imageio.imwrite(out / f"{robot}.png", frames[len(frames) // 2])
        imageio.mimsave(out / f"{robot}.gif", frames[::2], duration=0.08, loop=0)
        print(f"wrote {out}/{robot}.png and .gif")
    return 0 if upright else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--robot", choices=sorted(ROBOTS), default="go2")
    p.add_argument("--steps", type=int, default=1500)
    p.add_argument("--stride", type=int, default=25)
    p.add_argument("--width", type=int, default=640); p.add_argument("--height", type=int, default=360)
    p.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    p.add_argument("--no-render", action="store_true")
    a = p.parse_args()
    raise SystemExit(run(a.robot, a.steps, None if a.no_render else a.output_dir, a.stride, a.width, a.height))
