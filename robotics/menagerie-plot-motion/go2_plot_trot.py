#!/usr/bin/env python3
"""Go2 trot down the tree lane: our own PD + CPG/Raibert trot, CEM-tuned on CPU.

SIM ONLY. Original code, MIT. Python 3 + numpy + mujoco (pip install mujoco, Apache-2.0), CPU only.
The Unitree Go2 MJCF and meshes are NOT in this repo: they are fetched at runtime from
MuJoCo Menagerie (unitree_go2/, BSD-3-Clause, see its LICENSE) into a gitignored ./.cache/.
Everything else (scene, IK, gait, PD, Raibert foot placement, lane steering, CEM, metrics,
PNG writer) is written here.

  python3 go2_plot_trot.py               # fetch (once), CEM tune, compare, write previews
  python3 go2_plot_trot.py --self-test   # quick checks (needs the fetched model)
  python3 go2_plot_trot.py --offline     # never touch the network; use cache or exit 3

Exit codes: 0 ok, 1 a check failed, 2 bad input / mujoco missing, 3 model unavailable (offline).
"""
import argparse, json, math, os, struct, sys, time, urllib.request, zlib, hashlib
import numpy as np
try:
    import mujoco
except ImportError:
    mujoco = None

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("GO2_CACHE", os.path.join(HERE, ".cache", "unitree_go2"))
REF = os.environ.get("MENAGERIE_REF", "main")
RAW = "https://raw.githubusercontent.com/google-deepmind/mujoco_menagerie/{ref}/unitree_go2/{f}"

LEGS = ["FL", "FR", "RL", "RR"]
HIP = {"FL": (0.1934, 0.0465), "FR": (0.1934, -0.0465), "RL": (-0.1934, 0.0465), "RR": (-0.1934, -0.0465)}
SIDE = {"FL": 1, "FR": -1, "RL": 1, "RR": -1}
D_ABD, L1, L2, FOOT_DX = 0.0955, 0.213, 0.213, -0.002
HOME_Q = np.array([0, 0.9, -1.8] * 4)
TAU_LIM = np.array([23.7, 23.7, 45.43] * 4)
LANE_Y, TREE_DX, LANE_LEN = 0.9, 1.0, 6.0


# ---------------------------------------------------------------- fetch + scene
def fetch_model(offline=False, log=print):
    """Return path to go2.xml in cache, downloading go2.xml, LICENSE and meshes if needed."""
    xml = os.path.join(CACHE, "go2.xml")
    ok = os.path.exists(xml) and os.path.exists(os.path.join(CACHE, "LICENSE"))
    if ok:
        import re
        files = re.findall(r'mesh file="([^"]+)"', open(xml).read())
        ok = all(os.path.exists(os.path.join(CACHE, "assets", f)) for f in files)
    if ok:
        return xml
    if offline:
        return None
    os.makedirs(os.path.join(CACHE, "assets"), exist_ok=True)
    def get(f):
        with urllib.request.urlopen(RAW.format(ref=REF, f=f), timeout=30) as r:
            return r.read()
    try:
        import re
        data = get("go2.xml"); lic = get("LICENSE")
        files = re.findall(r'mesh file="([^"]+)"', data.decode())
        log(f"fetching Menagerie unitree_go2 @{REF}: go2.xml, LICENSE, {len(files)} meshes -> {CACHE}")
        for f in files:
            open(os.path.join(CACHE, "assets", f), "wb").write(get("assets/" + f))
        open(os.path.join(CACHE, "LICENSE"), "wb").write(lic)
        open(xml, "wb").write(data)
        return xml
    except Exception as e:  # network down, rate limit, moved file ...
        log(f"model fetch failed ({type(e).__name__}: {e})")
        return None


def scene_xml(friction=0.8, mass_scale=1.0, trees=True):
    t = []
    if trees:
        for i in range(int(LANE_LEN / TREE_DX) + 2):
            for s in (1, -1):
                x, y = 0.5 + i * TREE_DX, s * LANE_Y
                t.append(f'<geom type="cylinder" size="0.05 0.45" pos="{x} {y} 0.45" rgba=".42 .27 .14 1" contype="0" conaffinity="0"/>'
                         f'<geom type="sphere" size="0.32" pos="{x} {y} 1.05" rgba=".16 .45 .2 1" contype="0" conaffinity="0"/>')
    return f"""<mujoco model="go2_tree_plot">
  <include file="go2.xml"/>
  <statistic center="2 0 0.3" extent="2.5"/>
  <visual><headlight diffuse=".6 .6 .6" ambient=".35 .35 .35"/><global azimuth="-120" elevation="-22"/></visual>
  <asset>
    <texture type="2d" name="soil" builtin="checker" rgb1=".45 .37 .25" rgb2=".40 .33 .22" width="300" height="300"/>
    <material name="soil" texture="soil" texrepeat="8 8"/>
    <texture type="skybox" builtin="gradient" rgb1=".75 .85 .95" rgb2="1 1 1" width="64" height="64"/>
  </asset>
  <worldbody>
    <light pos="2 0 4" dir="0 0 -1" directional="true"/>
    <geom name="ground" type="plane" size="12 4 0.1" pos="4 0 0" material="soil" friction="{friction} 0.02 0.01"/>
    <geom type="box" size="4 0.03 0.002" pos="3.5 0 0.001" rgba=".85 .8 .6 1" contype="0" conaffinity="0"/>
    {''.join(t)}
  </worldbody>
</mujoco>"""


_MODELS = {}
def build(friction=0.8, mass_scale=1.0):
    key = (round(friction, 4), round(mass_scale, 4))
    if key not in _MODELS:
        path = os.path.join(CACHE, f"_scene_{key[0]}_{key[1]}.xml")
        open(path, "w").write(scene_xml(friction))
        m = mujoco.MjModel.from_xml_path(path)
        b = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "base")
        m.body_mass[b] *= mass_scale; m.body_inertia[b] *= mass_scale
        _MODELS[key] = m
    return _MODELS[key]


# ---------------------------------------------------------------- kinematics
def leg_fk(q, side):
    """Foot centre in hip (abduction joint) frame for joint angles (a, t, k)."""
    a, t, k = q
    px = -L1 * math.sin(t) - L2 * math.sin(t + k) + FOOT_DX * math.cos(t + k)
    pz = -L1 * math.cos(t) - L2 * math.cos(t + k) - FOOT_DX * math.sin(t + k)
    d = side * D_ABD
    return np.array([px, d * math.cos(a) - pz * math.sin(a), d * math.sin(a) + pz * math.cos(a)])


def leg_ik(p, side):
    """Analytic IK (FOOT_DX ignored) + 2 Newton steps on leg_fk; returns (a, t, k), knee bent back (k<0)."""
    q = _ik0(p, side)
    for _ in range(2):
        f0 = leg_fk(q, side); J = np.zeros((3, 3))
        for j in range(3):
            dq = np.zeros(3); dq[j] = 1e-6; J[:, j] = (leg_fk(q + dq, side) - f0) / 1e-6
        try:
            q = q + np.linalg.solve(J, np.asarray(p) - f0)
        except np.linalg.LinAlgError:
            break
    return q


def _ik0(p, side):
    x, y, z = p
    d = side * D_ABD
    r2 = y * y + z * z
    pz = -math.sqrt(max(r2 - d * d, 1e-9))
    a = math.atan2(z, y) - math.atan2(pz, d)
    a = (a + math.pi) % (2 * math.pi) - math.pi
    D2 = x * x + pz * pz
    c = np.clip((D2 - L1 * L1 - L2 * L2) / (2 * L1 * L2), -1, 1)
    k = -math.acos(c)
    t = math.atan2(-x, -pz) - math.atan2(L2 * math.sin(k), L1 + L2 * math.cos(k))
    return np.array([a, t, k])


# ---------------------------------------------------------------- controller
# params: freq_hz, step_h, body_h, kp, kd, k_raibert (foot-placement speed gain, sign left to CEM), k_att, swing_ahead, stride_gain
PNAMES = ["freq_hz", "step_h", "body_h", "kp", "kd", "k_raibert", "k_att", "swing_ahead", "stride_gain"]
BASELINE = np.array([2.0, 0.06, 0.27, 30.0, 1.0, 0.0, 0.0, 0.0, 1.0])     # untuned trot: first guess, no feedback
LO = np.array([1.2, 0.03, 0.22, 15.0, 0.3, -0.25, 0.0, -0.04, 0.8])
HI = np.array([4.0, 0.15, 0.33, 80.0, 4.0, 0.25, 1.5, 0.06, 2.5])
OFFSET = {"FL": 0.0, "RR": 0.0, "FR": 0.5, "RL": 0.5}


def quat_rpy(qw):
    w, x, y, z = qw
    roll = math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = math.asin(max(-1, min(1, 2 * (w * y - z * x))))
    yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return roll, pitch, yaw


class Trot:
    def __init__(self, p, v_cmd=0.6, lane=True, hold=False):
        self.p = np.asarray(p, float); self.v = v_cmd; self.lane = lane; self.hold = hold

    def targets(self, t, d):
        f, h, H, kp, kd, kr, ka, ahead, sg = self.p
        roll, pitch, yaw = quat_rpy(d.qpos[3:7])
        cy, sy = math.cos(yaw), math.sin(yaw)
        vw = d.qvel[0:2]
        vx, vy = cy * vw[0] + sy * vw[1], -sy * vw[0] + cy * vw[1]   # heading-frame velocity
        ramp = min(1.0, t / 1.0)
        v = self.v * ramp
        wz = 0.0
        if self.lane:
            wz = float(np.clip(-1.5 * d.qpos[1] - 2.0 * yaw, -0.6, 0.6))
        q = np.zeros(12)
        Ts = 0.5 / f
        for i, L in enumerate(LEGS):
            hx, hy = HIP[L]
            ph = (f * t + OFFSET[L]) % 1.0
            vlx = v - wz * hy               # leg ground speed for yaw rate wz
            vly = wz * hx
            stride_x, stride_y = sg * vlx * Ts, sg * vly * Ts
            # Raibert-style placement: land ahead by (v_meas - v_cmd) and lateral speed error
            rx = kr * (vx - v) + ahead
            ry = kr * vy
            if self.hold or t < 0.3:
                x, y, z = 0.0, 0.0, 0.0
            elif ph < 0.5:                  # stance: sweep back
                s = ph / 0.5
                x = stride_x / 2 - stride_x * s; y = stride_y / 2 - stride_y * s; z = 0.0
            else:                           # swing: cycloid-ish forward + lift
                s = (ph - 0.5) / 0.5
                blend = 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, (s - 0.15) / 0.7)))  # lift first, then reach
                x = -stride_x / 2 + (stride_x + rx) * blend
                y = -stride_y / 2 + (stride_y + ry) * blend
                z = h * math.sin(math.pi * s) * ramp
            # attitude compensation: lengthen legs on the low side
            dz = ka * (math.sin(pitch) * hx - math.sin(roll) * hy)
            # foot target in level heading frame relative to hip, then rotate into body frame
            pl = np.array([x, y + SIDE[L] * D_ABD, -H + z - dz])
            cr, sr, cp, sp = math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch)
            Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]]); Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
            pb = (Ry @ Rx).T @ pl
            q[3 * i:3 * i + 3] = leg_ik(pb, SIDE[L])
        return q

    def torque(self, t, d):
        qd = self.targets(t, d)
        kp, kd = self.p[3], self.p[4]
        tau = kp * (qd - d.qpos[7:19]) - kd * d.qvel[6:18]
        return np.clip(tau, -TAU_LIM, TAU_LIM), tau


# ---------------------------------------------------------------- rollout
def reset(m, d, yaw0=0.0):
    mujoco.mj_resetDataKeyframe(m, d, 0)
    d.qpos[2] = 0.30
    d.qpos[3:7] = [math.cos(yaw0 / 2), 0, 0, math.sin(yaw0 / 2)]
    mujoco.mj_forward(m, d)


def rollout(ctrl, T=6.0, friction=0.8, mass_scale=1.0, yaw0=0.0, record=False, stop_x=None):
    m = build(friction, mass_scale); d = mujoco.MjData(m); reset(m, d, yaw0)
    n = int(T / m.opt.timestep); fell = False; work = 0.0
    taus, raw, tilt, lane, xs, ts = [], [], [], [], [], []
    t_fall = None
    for k in range(n):
        t = k * m.opt.timestep
        tau, tr = ctrl.torque(t, d)
        d.ctrl[:] = tau
        mujoco.mj_step(m, d)
        work += float(np.sum(np.abs(tau * d.qvel[6:18]))) * m.opt.timestep
        r, p, _ = quat_rpy(d.qpos[3:7])
        if k % 5 == 0:
            taus.append(np.abs(tau)); raw.append(np.abs(tr)); tilt.append(math.hypot(r, p)); lane.append(d.qpos[1])
            xs.append(d.qpos[0]); ts.append(t)
        if not np.all(np.isfinite(d.qpos)) or d.qpos[2] < 0.15 or math.hypot(r, p) > 0.8:
            fell = True; t_fall = t; break
        if stop_x is not None and d.qpos[0] >= stop_x:
            break
    taus, raw = np.array(taus), np.array(raw)
    xs = np.array(xs); ts = np.array(ts)
    t_end = ts[-1] if len(ts) else 0.0
    i0 = np.searchsorted(ts, min(1.5, t_end * 0.5))
    speed = (xs[-1] - xs[i0]) / max(ts[-1] - ts[i0], 1e-6) if len(xs) > i0 + 1 else 0.0
    mass = float(np.sum(m.body_mass))
    dist = float(d.qpos[0])
    res = dict(fell=fell, t_fall=t_fall, t_end=float(t_end), x=dist, speed=float(speed),
               lane_rms=float(np.sqrt(np.mean(np.square(lane)))) if lane else 0.0,
               tilt_rms_deg=float(np.degrees(np.sqrt(np.mean(np.square(tilt))))) if tilt else 0.0,
               cot=float(work / (mass * 9.81 * max(dist, 1e-3))) if dist > 0.05 else float("nan"),
               tau_peak=[float(taus[:, j::3].max()) for j in range(3)] if len(taus) else [0, 0, 0],
               tau_p99=[float(np.percentile(taus[:, j::3], 99)) for j in range(3)] if len(taus) else [0, 0, 0],
               sat_frac=float(np.mean(raw > TAU_LIM[None, :] * 0.999)) if len(raw) else 0.0)
    if record:
        res.update(ts=ts, xs=xs, lane_y=np.array(lane), tilt=np.degrees(np.array(tilt)))
    return res


def objective(p, conds, T=4.0, v_cmd=0.6):
    s = 0.0
    for fr, ms, y0 in conds:
        r = rollout(Trot(p, v_cmd), T, fr, ms, y0)
        if r["fell"]:
            s += -5.0 + r["t_end"] / T
            continue
        s += (-abs(r["speed"] - v_cmd) * 4 - 2 * r["lane_rms"] - 0.05 * r["tilt_rms_deg"]
              - 2 * r["sat_frac"] - 0.1 * (min(r["cot"], 5.0) if np.isfinite(r["cot"]) else 5.0))
    return s / len(conds)


def cem(iters=8, pop=20, elite=5, seed=0, log=print):
    rng = np.random.default_rng(seed)
    mu = BASELINE.copy(); sig = (HI - LO) * 0.3
    conds = [(0.8, 1.0, 0.0), (0.6, 1.1, 0.15)]
    best, bestf = mu.copy(), objective(mu, conds)
    log(f"  cem start: baseline objective {bestf:+.3f}")
    for it in range(iters):
        X = np.clip(mu + sig * rng.standard_normal((pop, len(mu))), LO, HI)
        F = np.array([objective(x, conds) for x in X])
        idx = np.argsort(F)[::-1][:elite]
        if F[idx[0]] > bestf:
            bestf, best = float(F[idx[0]]), X[idx[0]].copy()
        mu = 0.7 * X[idx].mean(0) + 0.3 * mu
        sig = np.maximum(0.7 * X[idx].std(0) + 0.3 * sig * 0.8, (HI - LO) * 0.02)
        log(f"  cem iter {it + 1:2d}: best {bestf:+.3f}  pop mean {F.mean():+.3f}")
    return best, bestf


# ---------------------------------------------------------------- tiny PNG
def write_png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].astype(np.uint8).tobytes() for y in range(h))
    def chunk(t, b): return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def plot_panel(W, H, series, ylim, xlim):
    img = np.full((H, W, 3), 255, np.uint8); img[[0, -1], :] = 120; img[:, [0, -1]] = 120
    def py(v): return int(np.clip(H - 1 - (v - ylim[0]) / (ylim[1] - ylim[0]) * (H - 1), 0, H - 1))
    if ylim[0] < 0 < ylim[1]: img[py(0), :] = 200
    for (x, y, col) in series:
        pts = [(int(np.clip((a - xlim[0]) / (xlim[1] - xlim[0]) * (W - 1), 0, W - 1)), py(b)) for a, b in zip(x, y)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(abs(x1 - x0), abs(y1 - y0), 1)
            for s in range(n + 1):
                xx, yy = x0 + (x1 - x0) * s // n, y0 + (y1 - y0) * s // n
                img[max(yy - 1, 0):yy + 2, max(xx - 1, 0):xx + 2] = col
    return img


def render_frames(p, T, times):
    os.environ.setdefault("MUJOCO_GL", "egl")
    m = build(); d = mujoco.MjData(m); reset(m, d); ctrl = Trot(p)
    r = mujoco.Renderer(m, 300, 400); cam = mujoco.MjvCamera()
    cam.type = mujoco.mjtCamera.mjCAMERA_FREE; cam.distance, cam.azimuth, cam.elevation = 2.2, -125, -20
    frames, k, ti = [], 0, 0
    while ti < len(times):
        t = k * m.opt.timestep
        if t >= times[ti]:
            cam.lookat[:] = [d.qpos[0] + 0.3, 0, 0.25]; r.update_scene(d, cam); frames.append(r.render().copy()); ti += 1
        d.ctrl[:] = ctrl.torque(t, d)[0]; mujoco.mj_step(m, d); k += 1
    return frames


def preview(path, runs, p_opt):
    W, Hh = 400, 160
    col = {"pose hold": (120, 120, 120), "untuned trot": (220, 60, 40), "CEM trot": (30, 110, 220)}
    xlim = (0, max(r["ts"][-1] for r in runs.values()) if runs else 1)
    a = plot_panel(W, Hh, [(r["ts"], r["xs"], col[k]) for k, r in runs.items()], (-1.0, 6.5), xlim)
    b = plot_panel(W, Hh, [(r["ts"], r["tilt"], col[k]) for k, r in runs.items()], (0, 45), xlim)
    c = plot_panel(W, Hh, [(r["ts"], r["lane_y"], col[k]) for k, r in runs.items()], (-0.3, 0.3), xlim)
    plots = np.concatenate([np.concatenate([a, b], 1), np.concatenate([c, np.full_like(c, 255)], 1)], 0)
    legend = plots[Hh:, W:]
    for i, (k, cc) in enumerate(col.items()):
        legend[30 + 40 * i:46 + 40 * i, 30:90] = cc
    try:
        fr = render_frames(p_opt, 3.0, [0.2, 1.5, 3.0])
        top = np.concatenate([f[:, :, :3] for f in fr], 1)
        top = top[:, :800] if top.shape[1] >= 800 else np.pad(top, ((0, 0), (0, 800 - top.shape[1]), (0, 0)), constant_values=255)
        img = np.concatenate([top, plots], 0); rendered = True
    except Exception as e:
        img = plots; rendered = False; print(f"  (no offscreen GL render: {type(e).__name__}; plots only)")
    write_png(path, img)
    return rendered


# ---------------------------------------------------------------- self-test
def self_test():
    ok_all = True
    def check(name, ok, info=""):
        nonlocal ok_all; ok_all &= bool(ok); print(f"  [{'ok' if ok else 'FAIL'}] {name} {info}")
    m = build(); d = mujoco.MjData(m); reset(m, d)
    # 1. our FK matches MuJoCo foot geom in hip-frame for random joint angles
    rng = np.random.default_rng(1); err = 0.0
    for _ in range(20):
        q = HOME_Q + rng.uniform(-0.4, 0.4, 12); d.qpos[7:19] = q; d.qpos[0:7] = [0, 0, 0.6, 1, 0, 0, 0]
        mujoco.mj_kinematics(m, d)
        for i, L in enumerate(LEGS):
            g = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, L)
            hb = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, L + "_hip")
            pw = d.geom_xpos[g] - d.xpos[hb]
            err = max(err, np.max(np.abs(pw - leg_fk(q[3 * i:3 * i + 3], SIDE[L]))))
    check("FK == MuJoCo foot position", err < 1e-6, f"max err {err:.1e} m")
    # 2. IK inverts FK
    e2 = 0.0
    for _ in range(50):
        q = HOME_Q[:3] + rng.uniform(-0.3, 0.3, 3); s = rng.choice([1, -1])
        p = leg_fk(q, s); e2 = max(e2, np.max(np.abs(leg_fk(leg_ik(p, s), s) - p)))
    check("FK(IK(p)) == p", e2 < 1e-6, f"max err {e2:.1e} m")
    # 3. pose hold stands, ground force ~ m g
    r = rollout(Trot(BASELINE, hold=True), 2.0)
    m = build(); d = mujoco.MjData(m); reset(m, d); c = Trot(BASELINE, hold=True)
    for k in range(1000):
        d.ctrl[:] = c.torque(k * m.opt.timestep, d)[0]; mujoco.mj_step(m, d)
    fz = 0.0
    for i in range(d.ncon):
        f6 = np.zeros(6); mujoco.mj_contactForce(m, d, i, f6); fz += f6[0]
    mg = float(np.sum(m.body_mass)) * 9.81
    check("pose hold stands, ΣFn ≈ m g", (not r["fell"]) and abs(fz - mg) / mg < 0.05, f"ΣFn {fz:.1f} N vs m g {mg:.1f} N")
    check("pose hold does not move", abs(r["x"]) < 0.08, f"x {r['x']:+.3f} m")
    # 4. torque clipping respects actuator limits
    _, raw = c.torque(0.0, d); d.qpos[7:19] += 1.0; t2, raw2 = c.torque(0.0, d)
    check("torque clipped to ctrlrange", np.all(np.abs(t2) <= TAU_LIM + 1e-9) and np.any(np.abs(raw2) > TAU_LIM))
    # 5. trot phasing: diagonal pairs in phase, pairs half a cycle apart
    check("trot phasing", OFFSET["FL"] == OFFSET["RR"] and OFFSET["FR"] == OFFSET["RL"] and abs(OFFSET["FL"] - OFFSET["FR"]) == 0.5)
    # 6. fall detector: zero torque collapses
    class Limp(Trot):
        def torque(self, t, d): return np.zeros(12), np.zeros(12)
    r0 = rollout(Limp(BASELINE), 3.0)
    check("fall detector (limp robot)", r0["fell"] or r0["tilt_rms_deg"] > 0, f"fell={r0['fell']}")
    # 7. lane steering pulls a yaw offset back
    p_ref = np.array([2.5, 0.10, 0.28, 60.0, 1.5, -0.1, 0.5, 0.0, 1.5])
    ra = rollout(Trot(p_ref, lane=False), 5.0, yaw0=0.25); rb = rollout(Trot(p_ref, lane=True), 5.0, yaw0=0.25)
    check("lane steering reduces drift", abs(rb["lane_rms"]) < abs(ra["lane_rms"]), f"{ra['lane_rms']:.3f} -> {rb['lane_rms']:.3f} m rms")
    # 8. PNG writer
    import tempfile
    fn = os.path.join(tempfile.gettempdir(), "go2_selftest.png"); write_png(fn, np.zeros((4, 4, 3), np.uint8))
    check("PNG header", open(fn, "rb").read(8) == b"\x89PNG\r\n\x1a\n")
    return ok_all


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--iters", type=int, default=8)
    ap.add_argument("--pop", type=int, default=16)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--v", type=float, default=0.6, help="commanded speed m/s")
    ap.add_argument("--out", default=os.path.join(HERE, "previews"))
    a = ap.parse_args()
    if mujoco is None:
        print("mujoco not installed: pip install mujoco  (Apache-2.0, CPU wheels)", file=sys.stderr); return 2
    if a.iters < 0 or a.pop < 4 or not (0 < a.v < 2):
        print("bad input", file=sys.stderr); return 2
    xml = fetch_model(a.offline)
    if xml is None:
        print("Go2 model not available (offline or fetch failed). Nothing simulated. "
              "Re-run online once to fill .cache/, or set GO2_CACHE to a Menagerie unitree_go2 folder.", file=sys.stderr)
        return 3
    sha = hashlib.sha256(open(xml, "rb").read()).hexdigest()[:12]
    if a.self_test:
        print(f"self-test (Menagerie unitree_go2 go2.xml sha256 {sha}):")
        ok = self_test(); print("PASS" if ok else "FAIL"); return 0 if ok else 1
    os.makedirs(a.out, exist_ok=True)
    lines = []
    def log(s=""): print(s); lines.append(s)
    t0 = time.time()
    log(f"Model: MuJoCo Menagerie unitree_go2 @{REF} (BSD-3-Clause, fetched at runtime), go2.xml sha256 {sha}; mujoco {mujoco.__version__}")
    log(f"CEM: {a.iters} iters x {a.pop} samples, 2 training conditions (friction 0.8 / 0.6, mass x1.0 / x1.1, yaw 0 / 0.15 rad), 4 s each, v_cmd {a.v} m/s")
    best, bf = cem(a.iters, a.pop, seed=a.seed, log=log)
    t_cem = time.time() - t0
    log("params   " + "  ".join(f"{n:>10s}" for n in PNAMES))
    log("untuned  " + "  ".join(f"{v:10.3f}" for v in BASELINE))
    log("CEM      " + "  ".join(f"{v:10.3f}" for v in best) + f"   objective {bf:+.3f}")
    log("")
    log(f"Tree lane, {LANE_LEN:.0f} m between two tree rows (y = ±{LANE_Y} m), 25 s max, nominal friction 0.8:")
    log(f"{'controller':14s} {'fell':>5s} {'x m':>6s} {'speed':>6s} {'CoT':>5s} {'lane rms':>8s} {'tilt rms':>8s} "
        f"{'peak τ abd/hip/knee N m':>24s} {'p99 τ abd/hip/knee':>20s} {'sat %':>6s}")
    runs = {}
    for name, c in [("pose hold", Trot(BASELINE, hold=True)), ("untuned trot", Trot(BASELINE, a.v)), ("CEM trot", Trot(best, a.v))]:
        r = rollout(c, 25.0, record=True, stop_x=LANE_LEN); runs[name] = r
        log(f"{name:14s} {str(r['fell']):>5s} {r['x']:6.2f} {r['speed']:6.3f} {r['cot']:5.2f} {r['lane_rms']:8.3f} {r['tilt_rms_deg']:8.2f} "
            f"{'/'.join(f'{v:.1f}' for v in r['tau_peak']):>24s} {'/'.join(f'{v:.1f}' for v in r['tau_p99']):>20s} {100 * r['sat_frac']:6.2f}")
    log(f"actuator limits (Menagerie ctrlrange): abd/hip 23.7 N m, knee 45.43 N m")
    log("")
    rng = np.random.default_rng(a.seed + 100)
    trials = [(0.8, 1.0, 0.0)] + [(rng.uniform(0.5, 1.0), rng.uniform(0.85, 1.2), rng.uniform(-0.2, 0.2)) for _ in range(7)]
    log("Robustness: 8 lane trials (trial 1 nominal; others friction 0.5-1.0, mass x0.85-1.2, start yaw ±0.2 rad)")
    log(f"{'controller':14s} {'falls/8':>7s} {'reached 6 m':>11s} {'median speed':>12s} {'median lane rms':>15s} {'max p99 knee τ':>14s}")
    summary = {}
    for name, p in [("untuned trot", BASELINE), ("CEM trot", best)]:
        R = [rollout(Trot(p, a.v), 25.0, fr, ms, y0, stop_x=LANE_LEN) for fr, ms, y0 in trials]
        falls = sum(r["fell"] for r in R); done = sum((not r["fell"]) and r["x"] >= LANE_LEN - 1e-3 for r in R)
        ok = [r for r in R if not r["fell"]]
        med = lambda k: float(np.median([r[k] for r in ok])) if ok else float("nan")
        summary[name] = dict(falls=falls, done=done)
        log(f"{name:14s} {falls:7d} {done:11d} {med('speed'):12.3f} {med('lane_rms'):15.3f} {max(r['tau_p99'][2] for r in R):14.1f}")
    rendered = preview(os.path.join(a.out, "go2_plot_trot.png"), runs, best)
    log("")
    log(f"preview: previews/go2_plot_trot.png ({'MuJoCo offscreen frames + ' if rendered else ''}x(t), tilt(t), lane y(t); grey pose hold, red untuned, blue CEM)")
    log(f"total CPU time {time.time() - t0:.0f} s (CEM {t_cem:.0f} s)")
    json.dump(dict(params=dict(zip(PNAMES, map(float, best))), objective=bf), open(os.path.join(a.out, "optimized_params.json"), "w"), indent=1)
    open(os.path.join(a.out, "go2_plot_trot_run.txt"), "w").write("\n".join(lines) + "\n")
    cem_r = runs["CEM trot"]
    ok = (not cem_r["fell"]) and cem_r["x"] >= LANE_LEN - 1e-3 and all(v <= l + 1e-6 for v, l in zip(cem_r["tau_peak"], [23.7, 23.7, 45.43]))
    print("RESULT:", "CEM trot walked the lane" if ok else "CEM trot did NOT complete the lane")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
