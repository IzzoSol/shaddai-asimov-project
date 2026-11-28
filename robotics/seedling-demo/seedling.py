#!/usr/bin/env python3
"""'Place a seedling' demo: SO-ARM100 (MuJoCo Menagerie, Apache-2.0) in MuJoCo, CPU only.

Original S.A.P. code (MIT). A scripted IK policy picks a seedling and drops it in a pot,
and records episodes (state/action/optional camera frames) as .npz for LeRobot.

HONEST LIMITS: the grasp is a *kinematic shortcut* (the seedling is carried with the
tool while "closed"), because small-jaw contact grasping is unreliable in sim. Good
for plumbing a dataset pipeline and a teleop/policy interface; not a grasp benchmark.
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path
import mujoco, numpy as np

ROOT = Path(__file__).resolve().parent
ARM = ROOT.parent / "vendor" / "mujoco_menagerie" / "trs_so_arm100" / "so_arm100.xml"
FPS, DT_CTRL = 30, 1 / 30
POT_XY = np.array([-0.11, -0.21]); POT_R = 0.045


def build(rng: np.random.Generator):
    if not ARM.exists():
        sys.exit(f"missing {ARM}\nrun: robotics/scripts/fetch-menagerie.sh trs_so_arm100")
    spec = mujoco.MjSpec.from_file(str(ARM)); wb = spec.worldbody
    jaw = spec.body("Fixed_Jaw"); jaw.add_site(name="tool", pos=[0, -0.085, 0], size=[0.006] * 3)
    wb.add_geom(name="table", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0.8, 0.8, 0.1], rgba=[0.42, 0.34, 0.26, 1])
    wb.add_light(pos=[0.3, -0.4, 1.0], dir=[-0.2, 0.3, -1], diffuse=[0.9, 0.9, 0.85])
    pot = wb.add_body(name="pot", pos=[*POT_XY, 0])
    pot.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[POT_R, 0.002, 0], pos=[0, 0, 0.002], rgba=[0.55, 0.28, 0.16, 1])
    for k in range(10):  # ring wall
        a = 2 * np.pi * k / 10
        pot.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.004, 0.015, 0.02],
                     pos=[POT_R * np.cos(a), POT_R * np.sin(a), 0.02], euler=[0, 0, a],
                     rgba=[0.55, 0.28, 0.16, 1])
    sx, sy = 0.09 + rng.uniform(-0.015, 0.015), -0.20 + rng.uniform(-0.02, 0.02)
    sd = wb.add_body(name="seedling", pos=[sx, sy, 0.035]); sd.add_freejoint()
    sd.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.005, 0.03, 0], mass=0.004, rgba=[0.3, 0.6, 0.25, 1], contype=1, conaffinity=1)
    sd.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[0.016, 0, 0], pos=[0, 0, 0.032], mass=0.002, rgba=[0.15, 0.5, 0.2, 1], contype=0, conaffinity=0)
    return spec.compile(), (sx, sy)


class IK:
    def __init__(self, m):
        self.m, self.d = m, mujoco.MjData(m); self.site = m.site("tool").id
        self.dofs = [m.joint(n).dofadr[0] for n in ("Rotation", "Pitch", "Elbow", "Wrist_Pitch")]
        self.qadr = [m.joint(n).qposadr[0] for n in ("Rotation", "Pitch", "Elbow", "Wrist_Pitch")]
        self.lo = m.jnt_range[[m.joint(n).id for n in ("Rotation", "Pitch", "Elbow", "Wrist_Pitch")], 0]
        self.hi = m.jnt_range[[m.joint(n).id for n in ("Rotation", "Pitch", "Elbow", "Wrist_Pitch")], 1]
    def solve(self, q0, target, iters=200):
        d, m = self.d, self.m; d.qpos[:] = q0
        for _ in range(iters):
            mujoco.mj_kinematics(m, d); mujoco.mj_comPos(m, d)
            err = target - d.site_xpos[self.site]
            if np.linalg.norm(err) < 1e-3: break
            J = np.zeros((3, m.nv)); mujoco.mj_jacSite(m, d, J, None, self.site)
            Jr = J[:, self.dofs]
            dq = Jr.T @ np.linalg.solve(Jr @ Jr.T + 1e-4 * np.eye(3), err)
            d.qpos[self.qadr] = np.clip(d.qpos[self.qadr] + 0.5 * dq, self.lo, self.hi)
        mujoco.mj_kinematics(m, d)
        return d.qpos.copy(), float(np.linalg.norm(target - d.site_xpos[self.site]))


def episode(seed: int, render: tuple[int, int] | None):
    rng = np.random.default_rng(seed); m, (sx, sy) = build(rng); d = mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m, d, m.key("home").id); mujoco.mj_forward(m, d)
    ik = IK(m); sid = m.body("seedling").id; qs = m.joint(m.body_jntadr[sid]).qposadr[0]
    arm_q = lambda: d.qpos[:6].copy()
    cur = d.qpos.copy(); cur[qs:qs + 7] = d.qpos[qs:qs + 7]
    seed_pos = np.array([sx, sy, 0.04]); pot_top = np.array([*POT_XY, 0.06])
    plan = [  # (target xyz or None, jaw ctrl, grasp state after, seconds)
        (seed_pos + [0, 0, 0.09], 1.2, False, 1.4), (seed_pos + [0, 0, 0.0], 1.2, False, 1.0),
        (None, 0.0, True, 0.5), (seed_pos + [0, 0, 0.10], 0.0, True, 1.0),
        (pot_top + [0, 0, 0.06], 0.0, True, 1.4), (pot_top, 0.0, True, 0.8),
        (None, 1.2, False, 0.5), (pot_top + [0, 0, 0.10], 1.2, False, 0.8),
    ]
    renderer = mujoco.Renderer(m, height=render[1], width=render[0]) if render else None
    cam = None
    if renderer:
        cam = mujoco.MjvCamera(); mujoco.mjv_defaultCamera(cam); cam.distance, cam.azimuth, cam.elevation = 0.9, 150, -30; cam.lookat[:] = (0.1, 0.1, 0.08)
    states, actions, frames, grasped, worst = [], [], [], False, 0.0
    ctrl = d.ctrl.copy(); sub = int(DT_CTRL / m.opt.timestep)
    for target, jaw, grasp_after, secs in plan:
        if target is not None:
            q_goal, err = ik.solve(d.qpos[:m.nq], target); worst = max(worst, err)
        q_start = ctrl.copy(); q_end = ctrl.copy()
        if target is not None: q_end[:4] = q_goal[ik.qadr]
        q_end[5] = jaw
        n = max(1, int(secs * FPS))
        for i in range(n):
            a = 0.5 - 0.5 * np.cos(np.pi * (i + 1) / n)  # smooth ease
            ctrl = q_start + a * (q_end - q_start); d.ctrl[:] = ctrl
            for _ in range(sub):
                if grasped:
                    d.qpos[qs:qs + 3] = d.site_xpos[ik.site]; d.qvel[m.body_dofadr[sid]:m.body_dofadr[sid] + 6] = 0
                mujoco.mj_step(m, d)
            states.append(arm_q()); actions.append(ctrl[:6].copy())
            if renderer: renderer.update_scene(d, camera=cam); frames.append(renderer.render().copy())
        grasped = grasp_after
    for _ in range(int(0.7 / m.opt.timestep)): mujoco.mj_step(m, d)  # let it settle
    s = d.qpos[qs:qs + 3]
    ok = bool(np.linalg.norm(s[:2] - POT_XY) < POT_R and s[2] < 0.08)
    if renderer: renderer.close()
    return dict(state=np.array(states, np.float32), action=np.array(actions, np.float32),
                frames=np.array(frames, np.uint8) if frames else None, success=ok, ik_err=worst, seedling=s.copy())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--episodes", type=int, default=3); p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", type=Path, default=ROOT / "outputs"); p.add_argument("--frames", action="store_true", help="also render 160x120 camera frames")
    p.add_argument("--gif", action="store_true", help="write outputs/episode0.gif (implies --frames)")
    a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    wins = 0
    for e in range(a.episodes):
        r = episode(a.seed + e, (320, 240) if (a.frames or a.gif) else None); wins += r["success"]
        np.savez_compressed(a.out / f"episode_{e:03d}.npz", state=r["state"], action=r["action"], fps=FPS,
                            **({"frames": r["frames"]} if r["frames"] is not None else {}), task="Place the seedling in the pot")
        print(f"episode {e}: steps={len(r['state'])} success={r['success']} ik_err={r['ik_err']*1000:.1f}mm seedling_xyz={np.round(r['seedling'],3)}")
        if a.gif and e == 0:
            import imageio.v2 as imageio; imageio.mimsave(a.out / "episode0.gif", r["frames"][::2], duration=2 / FPS, loop=0); print("wrote episode0.gif")
    print(f"{wins}/{a.episodes} placed in pot; npz in {a.out}")
    raise SystemExit(0 if wins == a.episodes else 1)
