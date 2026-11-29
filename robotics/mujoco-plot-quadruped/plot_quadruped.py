#!/usr/bin/env python3
"""MuJoCo plot quadruped: CEM-optimized CPG trot + tree-row inspection waypoint follower.

SIM ONLY. Original code, MIT. Python 3 + numpy + mujoco (pip install mujoco, Apache-2.0), CPU only.

An original ~6.2 kg toy quadruped (8 actuated hinges, 2 per leg) walks down the lane
between two rows of trees, stops beside each tree pair and logs a "scan". The gait is a central-pattern-
generator (CPG) trot with 6 parameters; a cross-entropy-method (CEM) optimizer tunes them on CPU on short
2-tree stop-and-scan episodes (capped speed, cost of transport, tilt, lane error, stop error, falls). A hand-set baseline and the
optimized gait are then compared on the inspection mission over randomized trials (friction, mass, start yaw).

All model numbers (sizes, masses, gains, torque limits, friction) are our own guesses, not a real robot.
Exit codes: 0 ok, 1 a check failed, 2 bad input / mujoco missing.
"""
import argparse, json, math, os, struct, sys, time, zlib
import numpy as np

try:
    import mujoco
except ImportError:  # fail closed, say how to fix
    mujoco = None

# ---------------- model (all values are guesses, labelled as such) ----------------
TORSO_HALF = (0.20, 0.08, 0.04)   # m, guess
TORSO_MASS = 4.0                   # kg, guess
THIGH_L, SHANK_L = 0.15, 0.15      # m, guess
THIGH_M, SHANK_M, FOOT_M = 0.30, 0.20, 0.05  # kg, guess
FOOT_R = 0.02
HIP_X, HIP_Y = 0.16, 0.10
KP, JOINT_DAMP, TAU_MAX = 40.0, 0.5, 12.0   # N m/rad, N m s/rad, N m (guesses)
HIP0, KNEE0 = -0.6, 1.2            # stance pose (rad): foot under hip
LEGS = ("FL", "FR", "RL", "RR")
LEG_PHASE = {"FL": 0.0, "RR": 0.0, "FR": math.pi, "RL": math.pi}  # trot: diagonal pairs in phase
LEG_SIDE = {"FL": 1, "RL": 1, "FR": -1, "RR": -1}                  # +1 = left
TREE_XS = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
TREE_Y, TRUNK_R = 0.70, 0.06
DT = 0.002
SETTLE_S = 0.4   # s standing still before a scan starts
FALL_Z, FALL_TILT_DEG = 0.12, 50.0

# CPG parameters: f [Hz], hip amp [rad], knee lift [rad], knee phase lead [rad], hip offset, knee offset
PNAMES = ("freq_hz", "hip_amp", "knee_lift", "lift_phase", "hip_off", "knee_off")
LO = np.array([1.0, 0.05, 0.0, -1.0, -0.3, -0.4])
HI = np.array([4.0, 0.50, 0.9, 1.0, 0.3, 0.4])
BASELINE = np.array([2.0, 0.25, 0.5, 0.0, 0.0, 0.0])   # hand-set "first guess" trot
K_YAW, MAX_STEER = 1.5, 0.6


def mjcf(friction=1.0, torso_mass=TORSO_MASS):
    tx, ty, tz = TORSO_HALF
    trees = []
    for i, x in enumerate(TREE_XS):
        for s in (1, -1):
            trees.append(
                f'<geom name="trunk{i}{"L" if s > 0 else "R"}" type="cylinder" size="{TRUNK_R} 0.4" pos="{x} {s*TREE_Y} 0.4" '
                f'rgba="0.45 0.3 0.15 1" contype="0" conaffinity="0"/>'
                f'<geom type="sphere" size="0.3" pos="{x} {s*TREE_Y} 1.0" rgba="0.2 0.55 0.25 1" contype="0" conaffinity="0"/>')
    legs = []
    for leg in LEGS:
        sx = 1 if leg[0] == "F" else -1
        sy = LEG_SIDE[leg]
        legs.append(f"""
      <body name="{leg}_thigh" pos="{sx*HIP_X} {sy*HIP_Y} 0">
        <joint name="{leg}_hip" type="hinge" axis="0 1 0" range="-1.6 1.0" damping="{JOINT_DAMP}" armature="0.01"/>
        <geom type="capsule" fromto="0 0 0 0 0 {-THIGH_L}" size="0.018" mass="{THIGH_M}" rgba="0.3 0.3 0.35 1"/>
        <body name="{leg}_shank" pos="0 0 {-THIGH_L}">
          <joint name="{leg}_knee" type="hinge" axis="0 1 0" range="0.1 2.6" damping="{JOINT_DAMP}" armature="0.01"/>
          <geom type="capsule" fromto="0 0 0 0 0 {-SHANK_L}" size="0.014" mass="{SHANK_M}" rgba="0.5 0.5 0.55 1"/>
          <geom name="{leg}_foot" type="sphere" pos="0 0 {-SHANK_L}" size="{FOOT_R}" mass="{FOOT_M}" friction="{friction} 0.02 0.001" rgba="0.1 0.1 0.1 1"/>
        </body>
      </body>""")
    acts = "".join(f'<position joint="{leg}_{j}" kp="{KP}" forcerange="{-TAU_MAX} {TAU_MAX}" forcelimited="true"/>'
                   for leg in LEGS for j in ("hip", "knee"))
    return f"""<mujoco model="plot_quadruped">
  <compiler angle="radian"/>
  <option timestep="{DT}" integrator="implicitfast"/>
  <default><geom contype="1" conaffinity="1"/></default>
  <worldbody>
    <geom name="floor" type="plane" size="20 20 0.1" friction="{friction} 0.02 0.001" rgba="0.55 0.5 0.35 1"/>
    {''.join(trees)}
    <body name="torso" pos="0 0 0.30">
      <freejoint/>
      <geom type="box" size="{tx} {ty} {tz}" mass="{torso_mass}" rgba="0.85 0.6 0.2 1"/>
      {''.join(legs)}
    </body>
  </worldbody>
  <actuator>{acts}</actuator>
</mujoco>"""


def build(friction=1.0, torso_mass=TORSO_MASS):
    return mujoco.MjModel.from_xml_string(mjcf(friction, torso_mass))


def yaw_of(q):
    w, x, y, z = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def up_z(q):
    w, x, y, z = q
    return 1 - 2 * (x * x + y * y)


def cpg_targets(p, t, amp, steer):
    """Joint targets (hip, knee per leg, in LEGS order) for CPG params p at time t."""
    f, ah, ak, psi, dh, dk = p
    out = np.empty(8)
    for i, leg in enumerate(LEGS):
        ph = 2 * math.pi * f * t + LEG_PHASE[leg]
        side = 1.0 - steer if LEG_SIDE[leg] > 0 else 1.0 + steer   # left legs shorter stride to turn left
        out[2 * i] = HIP0 + dh + amp * ah * side * math.sin(ph)
        # swing = foot moving forward = hip decreasing = cos(ph) < 0 -> lift the knee then
        out[2 * i + 1] = KNEE0 + dk + amp * ak * max(0.0, -math.cos(ph + psi))
    return out


def _reset(m, d, yaw0=0.0, p=None):
    mujoco.mj_resetData(m, d)
    d.qpos[2] = 0.27
    d.qpos[3:7] = (math.cos(yaw0 / 2), 0, 0, math.sin(yaw0 / 2))
    pose = cpg_targets(p if p is not None else BASELINE, 0.0, 0.0, 0.0)
    for i, leg in enumerate(LEGS):
        d.qpos[7 + 2 * i] = pose[2 * i]
        d.qpos[8 + 2 * i] = pose[2 * i + 1]
    d.ctrl[:] = pose
    mujoco.mj_forward(m, d)


def rollout(p, mode="straight", T=5.0, friction=1.0, mass_scale=1.0, yaw0=0.0, record=False,
            scan_time=1.0, timeout=60.0, m=None, steer_gain=K_YAW, trees=TREE_XS):
    """Run one episode. mode 'straight': walk down the lane for T s. 'mission': stop at every tree pair."""
    p = np.clip(np.asarray(p, float), LO, HI)
    if m is None:
        m = build(friction, TORSO_MASS * mass_scale)
    d = mujoco.MjData(m)
    _reset(m, d, yaw0, p)
    mass = float(m.body_subtreemass[1])
    t, amp, energy, fell = 0.0, 0.0, 0.0, False
    lane_err2, n_lane, tilt2, phase_t = 0.0, 0, 0.0, 0.0
    walk_dist, walk_time = 0.0, 0.0
    wp, state, state_t = 0, "walk", 0.0
    scans, trace = [], []
    x_start_measure, t_start_measure = None, None
    tmax = T if mode == "straight" else timeout
    nsteps = int(round(tmax / DT))
    prev_xy = d.qpos[0:2].copy()
    for k in range(nsteps):
        x, y = d.qpos[0], d.qpos[1]
        yaw = yaw_of(d.qpos[3:7])
        # lane-keeping heading: aim 0.5 m ahead on the lane centre (y = 0)
        herr = math.atan2(-y, 0.5) - yaw
        herr = (herr + math.pi) % (2 * math.pi) - math.pi
        steer = max(-MAX_STEER, min(MAX_STEER, steer_gain * herr))
        if mode == "mission":
            if state == "walk":
                amp = min(1.0, amp + DT / 0.5)
                # start braking early by a speed-dependent lead so the body coasts to the tree
                if wp < len(trees) and x >= trees[wp] - (0.04 + 0.2 * max(0.0, d.qvel[0])):
                    state, state_t = "stop", t
            elif state == "stop":
                amp = max(0.0, amp - DT / 0.4)
                if amp == 0.0 and t - state_t > 0.4 + SETTLE_S:   # brake ramp, then let the body settle
                    state, state_t, tilts = "scan", t, []
            elif state == "scan":
                w, qx, qy, qz = d.qpos[3:7]
                roll = math.degrees(math.atan2(2 * (w * qx + qy * qz), 1 - 2 * (qx * qx + qy * qy)))
                pitch = math.degrees(math.asin(max(-1, min(1, 2 * (w * qy - qz * qx)))))
                tilts.append((roll, pitch))
                if t - state_t >= scan_time:
                    err = float(x - trees[wp])
                    tl = np.array(tilts)
                    sway = float((tl.max(0) - tl.min(0)).max())      # camera shake during the scan
                    lean = float(np.hypot(*tl.mean(0)))              # static body lean while standing
                    scans.append({"tree": wp + 1, "t_s": round(t, 2), "x_err_m": round(err, 3),
                                  "lane_y_m": round(float(y), 3), "sway_deg": round(sway, 2), "lean_deg": round(lean, 2),
                                  "ok": bool(abs(err) < 0.15 and abs(y) < 0.2 and sway < 1.5 and lean < 8.0)})
                    wp += 1
                    state = "walk" if wp < len(trees) else "done"
            if state == "done":
                break
        else:
            amp = min(1.0, amp + DT / 0.5)
        if amp > 0:
            phase_t += DT
        d.ctrl[:] = cpg_targets(p, phase_t, amp, steer)
        mujoco.mj_step(m, d)
        t += DT
        qd = d.qvel[6:]
        energy += float(np.sum(np.abs(d.actuator_force * qd))) * DT
        uz = up_z(d.qpos[3:7])
        if d.qpos[2] < FALL_Z or uz < math.cos(math.radians(FALL_TILT_DEG)) or not np.all(np.isfinite(d.qpos)):
            fell = True
            break
        moving = (mode == "straight" and t > 1.0) or (mode == "mission" and state == "walk" and amp >= 1.0)
        step_d = float(np.linalg.norm(d.qpos[0:2] - prev_xy))
        prev_xy = d.qpos[0:2].copy()
        if moving:
            walk_dist += step_d
            walk_time += DT
            lane_err2 += d.qpos[1] ** 2
            n_lane += 1
            tilt2 += math.degrees(math.acos(max(-1.0, min(1.0, uz)))) ** 2
            if x_start_measure is None:
                x_start_measure, t_start_measure = d.qpos[0], t
        if record and k % 10 == 0:
            trace.append((t, float(d.qpos[0]), float(d.qpos[1]), float(d.qpos[2]), state if mode == "mission" else "walk"))
    if mode == "straight" and x_start_measure is not None:
        speed = (d.qpos[0] - x_start_measure) / max(1e-9, t - t_start_measure)
    else:
        speed = walk_dist / max(1e-9, walk_time)
    dist = float(d.qpos[0])  # progress along the lane from x = 0
    cot = energy / (mass * 9.81 * dist) if dist > 0.05 else float("inf")
    res = {"speed_mps": float(speed), "cot": float(cot), "fell": fell, "t_s": round(t, 3),
           "lane_rms_m": math.sqrt(lane_err2 / n_lane) if n_lane else float("inf"),
           "tilt_rms_deg": math.sqrt(tilt2 / n_lane) if n_lane else float("inf"),
           "energy_J": energy, "x_end_m": dist, "mass_kg": mass}
    if mode == "mission":
        res.update(scans=scans, scans_ok=sum(s["ok"] for s in scans), complete=(len(scans) == len(trees)) and not fell,
                   stop_err_m=float(np.mean([abs(s["x_err_m"]) for s in scans])) if scans else 1.0)
    if record:
        res["trace"] = trace
    return res


V_CAP = 0.5        # m/s: an inspection walk gets no extra credit above this
TRAIN_TREES = (1.0, 2.0)  # training episode: start, walk, stop+scan at 2 trees (shortened mission)


def objective(r):
    """Higher is better: capped walking speed minus cost of transport, tilt, lane error and stop error.
    Falls are heavily penalised (with a little credit for distance so the search has a gradient)."""
    if r["fell"]:
        return -5.0 + 0.1 * r["x_end_m"]
    cot = min(r["cot"], 20.0)
    j = min(r["speed_mps"], V_CAP) - 0.05 * cot - 0.02 * r["tilt_rms_deg"] - 2.0 * min(r["lane_rms_m"], 1.0)
    if "stop_err_m" in r:
        j -= 1.0 * r["stop_err_m"] + (0.0 if r["complete"] else 1.0)
    return j


TRAIN_CONDS = ((1.0, 1.0, 0.0), (0.7, 1.12, 0.08))  # (friction, mass scale, start yaw rad): nominal + perturbed


def score(p, T=None, conds=TRAIN_CONDS, models=None):
    vals = []
    for i, (fr, ms, yw) in enumerate(conds):
        r = rollout(p, "mission", friction=fr, mass_scale=ms, yaw0=yw, m=models[i] if models else None,
                    trees=TRAIN_TREES, timeout=12.0, scan_time=0.5)
        vals.append(objective(r))
    return float(np.mean(vals))


def cem(iters=10, pop=24, elite=6, seed=0, T=4.0, init=BASELINE, verbose=False):
    rng = np.random.default_rng(seed)
    models = [build(fr, TORSO_MASS * ms) for fr, ms, _ in TRAIN_CONDS]
    mu = np.array(init, float)
    sd = (HI - LO) * 0.2
    best_p, best_s = mu.copy(), score(mu, T, models=models)
    hist = [{"iter": 0, "best": best_s, "mean": best_s, "elite_mean": best_s}]
    n_eval = 1
    for it in range(1, iters + 1):
        X = np.clip(mu + sd * rng.standard_normal((pop, len(mu))), LO, HI)
        X[0] = best_p  # elitism: keep the incumbent
        S = np.array([score(x, T, models=models) for x in X])
        n_eval += pop
        idx = np.argsort(S)[::-1][:elite]
        mu = X[idx].mean(0)
        sd = np.maximum(X[idx].std(0), (HI - LO) * 0.02)
        if S[idx[0]] > best_s:
            best_s, best_p = float(S[idx[0]]), X[idx[0]].copy()
        hist.append({"iter": it, "best": best_s, "mean": float(S.mean()), "elite_mean": float(S[idx].mean())})
        if verbose:
            print(f"  cem iter {it:2d}: best {best_s:+.3f}  pop mean {S.mean():+.3f}", flush=True)
    return best_p, best_s, hist, n_eval


def eval_missions(p, n=8, seed=123, record_first=False):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        fr = float(rng.uniform(0.6, 1.2))
        ms = float(rng.uniform(0.85, 1.15))
        yw = float(rng.uniform(-0.17, 0.17))
        if i == 0:
            fr, ms, yw = 1.0, 1.0, 0.0
        r = rollout(p, "mission", friction=fr, mass_scale=ms, yaw0=yw, record=(record_first and i == 0))
        r.update(friction=fr, mass_scale=ms, yaw0_deg=math.degrees(yw))
        out.append(r)
    return out


def summarize(rs):
    fin = [r for r in rs if not r["fell"]]
    med = lambda k: float(np.median([r[k] for r in fin])) if fin else float("nan")
    return {"trials": len(rs), "falls": sum(r["fell"] for r in rs), "complete": sum(r["complete"] for r in rs),
            "scans_ok": sum(r["scans_ok"] for r in rs), "x_reached_m_median": float(np.median([r["x_end_m"] for r in rs])), "scans_total": len(TREE_XS) * len(rs),
            "speed_mps_median": med("speed_mps"), "cot_median": med("cot"), "lane_rms_m_median": med("lane_rms_m"),
            "mission_time_s_median": med("t_s"), "tilt_rms_deg_median": med("tilt_rms_deg")}


# ---------------- tiny PNG writer (no matplotlib) ----------------
def _png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[r].astype(np.uint8).tobytes() for r in range(h))
    chunk = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _line(img, x0, y0, x1, y1, col, th=1):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for s in np.linspace(0, 1, n):
        x, y = int(round(x0 + s * (x1 - x0))), int(round(y0 + s * (y1 - y0)))
        img[max(0, y - th // 2):y + th // 2 + 1, max(0, x - th // 2):x + th // 2 + 1] = col


def _disc(img, cx, cy, r, col):
    h, w, _ = img.shape
    yy, xx = np.ogrid[:h, :w]
    img[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r] = col


def write_png(path, base_tr, opt_tr, hist, W=960, H=520):
    img = np.full((H, W, 3), 250, np.uint8)
    # panel 1: top-down plot (x -0.3..6.6, y -1.1..1.1)
    bx0, by0, bx1, by1 = 20, 20, W - 20, 300
    X = lambda x: bx0 + (x + 0.3) / 6.9 * (bx1 - bx0)
    Y = lambda y: by0 + (1.1 - y) / 2.2 * (by1 - by0)
    img[by0:by1, bx0:bx1] = (226, 214, 180)
    for gx in np.arange(0, 7):
        _line(img, X(gx), by0, X(gx), by1 - 1, (210, 198, 165))
    _line(img, X(-0.3), Y(0), X(6.6), Y(0), (190, 180, 150))
    for x in TREE_XS:
        for s in (1, -1):
            _disc(img, X(x), Y(s * TREE_Y), 26, (70, 150, 80))
            _disc(img, X(x), Y(s * TREE_Y), 6, (110, 75, 40))
    for tr, col in ((base_tr, (200, 60, 50)), (opt_tr, (40, 80, 200))):
        pts = [(X(a[1]), Y(a[2])) for a in tr]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            _line(img, x0, y0, x1, y1, col, 3)
        for a in tr:
            if a[4] == "scan":
                _disc(img, X(a[1]), Y(a[2]), 6, col)
    # panel 2: CEM curve (best = blue, pop mean = grey), panel 3: torso height (base red, opt blue)
    def panel(bx0, by0, bx1, by1, series, xr, yr):
        img[by0:by1, bx0:bx1] = 255
        img[by0, bx0:bx1] = img[by1 - 1, bx0:bx1] = 120
        img[by0:by1, bx0] = img[by0:by1, bx1 - 1] = 120
        for xs, ys, col in series:
            px = [bx0 + (x - xr[0]) / (xr[1] - xr[0]) * (bx1 - bx0 - 1) for x in xs]
            py = [by1 - 1 - (min(max(y, yr[0]), yr[1]) - yr[0]) / (yr[1] - yr[0]) * (by1 - by0 - 1) for y in ys]
            for i in range(len(px) - 1):
                _line(img, px[i], py[i], px[i + 1], py[i + 1], col, 2)
    it = [h["iter"] for h in hist]
    vals = [h["best"] for h in hist] + [h["mean"] for h in hist]
    panel(20, 320, 470, H - 20, [(it, [h["mean"] for h in hist], (150, 150, 150)), (it, [h["best"] for h in hist], (40, 80, 200))],
          (0, max(1, it[-1])), (min(vals) - 0.05, max(vals) + 0.05))
    tmax = max(base_tr[-1][0], opt_tr[-1][0])
    panel(490, 320, W - 20, H - 20, [([a[0] for a in base_tr], [a[3] for a in base_tr], (200, 60, 50)),
                                     ([a[0] for a in opt_tr], [a[3] for a in opt_tr], (40, 80, 200))], (0, tmax), (0.15, 0.32))
    _png(path, img)


# ---------------- self-test ----------------
def self_test(verbose=True):
    res = []
    def check(name, ok, info=""):
        res.append(ok)
        if verbose:
            print(f"[{'PASS' if ok else 'FAIL'}] {name} {info}", flush=True)
    m = build()
    exp_mass = TORSO_MASS + 4 * (THIGH_M + SHANK_M + FOOT_M)
    check("model compiles, mass matches guesses", abs(m.body_subtreemass[1] - exp_mass) < 1e-6 and m.nu == 8,
          f"({m.body_subtreemass[1]:.2f} kg, nu={m.nu})")
    # stance pose puts the foot under the hip
    hx = THIGH_L * math.sin(-HIP0) - SHANK_L * math.sin(HIP0 + KNEE0)
    check("stance pose: foot under hip", abs(hx) < 1e-9, f"(dx={hx:.1e} m)")
    # CPG phases: diagonals equal, sides opposite
    a = cpg_targets(BASELINE, 0.13, 1.0, 0.0)
    check("trot phasing: FL=RR, FR=RL, FL!=FR", abs(a[0] - a[6]) < 1e-12 and abs(a[2] - a[4]) < 1e-12 and abs(a[0] - a[2]) > 0.1)
    # stand still: amplitude 0 holds pose
    d = mujoco.MjData(m); _reset(m, d)
    for _ in range(1000):
        mujoco.mj_step(m, d)
    check("stand 2 s: stays up, barely moves", d.qpos[2] > 0.2 and np.hypot(*d.qpos[:2]) < 0.01 and up_z(d.qpos[3:7]) > 0.99,
          f"(z={d.qpos[2]:.3f} m, drift={np.hypot(*d.qpos[:2])*1000:.1f} mm)")
    # gravity check: total vertical contact force ~ m g at rest
    fz = 0.0
    for i in range(d.ncon):
        f6 = np.zeros(6); mujoco.mj_contactForce(m, d, i, f6)
        fz += abs(f6[0])
    mg = m.body_subtreemass[1] * 9.81
    check("standing contact force = m g", abs(fz - mg) / mg < 0.03, f"({fz:.1f} vs {mg:.1f} N)")
    mid = np.array([3.0, 0.15, 0.4, 0.0, 0.0, 0.0])   # a mid-range trot, not the optimized one
    rm = rollout(mid, "straight", 4.0)
    check("mid-range trot walks forward, no fall", (not rm["fell"]) and rm["speed_mps"] > 0.3, f"(v={rm['speed_mps']:.3f} m/s)")
    rb = rollout(BASELINE, "straight", 4.0)
    check("hand-set baseline is the unstable one (tilt rms > 10 deg or falls)", rb["fell"] or rb["tilt_rms_deg"] > 10,
          f"(tilt rms {rb['tilt_rms_deg']:.1f} deg, fell={rb['fell']})")
    # steering: start yawed 20 deg right of the lane, controller turns back toward +x
    rs = rollout(mid, "straight", 4.0, yaw0=-0.35)
    ry = rollout(mid, "straight", 4.0, yaw0=-0.35, steer_gain=0.0)
    check("lane keeping: steering recovers a 20 deg yaw offset", rs["lane_rms_m"] < ry["lane_rms_m"] * 0.7,
          f"(lane rms {rs['lane_rms_m']:.3f} vs {ry['lane_rms_m']:.3f} m without steering)")
    rw = rollout(mid, "mission", trees=(1.0, 2.0), timeout=15.0)
    check("waypoint follower stops + scans at 2 trees", rw["complete"] and rw["stop_err_m"] < 0.1,
          f"(mean stop error {rw['stop_err_m']*100:.1f} cm, scans ok {rw['scans_ok']}/2)")
    # fall detector: huge stride + no lift tips or stalls; tipped start must flag
    m3 = build(); d3 = mujoco.MjData(m3); _reset(m3, d3)
    d3.qpos[3:7] = (math.cos(math.pi / 4), math.sin(math.pi / 4), 0, 0)   # rolled 90 deg
    check("fall detector flags a tipped body", up_z(d3.qpos[3:7]) < math.cos(math.radians(FALL_TILT_DEG)))
    # optimizer improves the objective (small budget)
    bp, bs, hist, _ = cem(iters=3, pop=8, elite=3, seed=1, T=3.0)
    check("CEM improves on the baseline (small budget)", hist[-1]["best"] > hist[0]["best"],
          f"({hist[0]['best']:+.3f} -> {hist[-1]['best']:+.3f})")
    # PNG writer
    import tempfile
    fn = os.path.join(tempfile.mkdtemp(), "t.png")
    _png(fn, np.zeros((4, 5, 3), np.uint8))
    with open(fn, "rb") as f:
        hdr = f.read(24)
    check("PNG writer: valid signature + IHDR size", hdr[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", hdr[16:24]) == (5, 4))
    n_ok = sum(res)
    print(f"self-test: {n_ok}/{len(res)} passed")
    return n_ok == len(res)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--iters", type=int, default=10)
    ap.add_argument("--pop", type=int, default=24)
    ap.add_argument("--elite", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--trials", type=int, default=8, help="randomized mission trials per gait")
    ap.add_argument("--params", help="JSON file with optimized params (skips CEM)")
    ap.add_argument("--save-params", help="write optimized params JSON here")
    ap.add_argument("--png")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if mujoco is None:
        print("mujoco not installed: pip install mujoco  (Apache-2.0, CPU wheels)", file=sys.stderr)
        return 2
    if a.iters < 0 or a.pop < 2 or not (1 <= a.elite <= a.pop) or a.trials < 1:
        print("bad input: need iters >= 0, pop >= 2, 1 <= elite <= pop, trials >= 1", file=sys.stderr)
        return 2
    if a.self_test:
        return 0 if self_test() else 1
    t0 = time.time()
    if a.params:
        with open(a.params) as f:
            popt = np.array(json.load(f)["params"], float)
        hist, n_eval = [{"iter": 0, "best": score(popt), "mean": score(popt)}], 0
    else:
        print(f"CEM: {a.iters} iters x {a.pop} samples, 2 training conditions, short 2-tree stop-and-scan episodes")
        popt, _, hist, n_eval = cem(a.iters, a.pop, a.elite, a.seed, verbose=True)
    t_opt = time.time() - t0
    if a.save_params:
        with open(a.save_params, "w") as f:
            json.dump({"params": popt.tolist(), "names": PNAMES}, f, indent=1)
    sb, so = score(BASELINE), score(popt)
    print("params   " + "  ".join(f"{n}" for n in PNAMES))
    print("baseline " + "  ".join(f"{v:.3f}" for v in BASELINE) + f"   objective {sb:+.3f}")
    print("optimized" + "  ".join(f"{v:.3f}" for v in popt) + f"   objective {so:+.3f}")
    print(f"\nStraight lane, 6 s, nominal plot (no stops):")
    print(f"{'gait':10s}{'fell':>6s}{'speed m/s':>11s}{'CoT':>8s}{'lane rms m':>12s}{'tilt rms deg':>14s}")
    straight = {}
    for nm, p in (("baseline", BASELINE), ("optimized", popt)):
        r = rollout(p, "straight", 6.0)
        straight[nm] = {k: r[k] for k in ("fell", "speed_mps", "cot", "lane_rms_m", "tilt_rms_deg", "t_s")}
        print(f"{nm:10s}{str(r['fell']):>6s}{r['speed_mps']:11.3f}{r['cot']:8.2f}{r['lane_rms_m']:12.3f}{r['tilt_rms_deg']:14.2f}")
    rb = eval_missions(BASELINE, a.trials, record_first=True)
    ro = eval_missions(popt, a.trials, record_first=True)
    Sb, So = summarize(rb), summarize(ro)
    print(f"\nInspection mission: {len(TREE_XS)} tree pairs, stop + 1 s scan at each; {a.trials} trials "
          f"(trial 1 nominal, others friction 0.6-1.2, mass x0.85-1.15, start yaw +-10 deg)")
    print(f"{'metric':24s}{'baseline':>12s}{'optimized':>12s}")
    for k in ("falls", "complete", "scans_ok", "x_reached_m_median", "speed_mps_median", "cot_median", "lane_rms_m_median",
              "tilt_rms_deg_median", "mission_time_s_median"):
        fmt = (lambda v: f"{v:12d}") if isinstance(Sb[k], int) else (lambda v: f"{v:12.3f}")
        lbl = k + (f" /{Sb['scans_total']}" if k == "scans_ok" else (f" /{a.trials}" if k in ("falls", "complete") else ""))
        print(f"{lbl:24s}{fmt(Sb[k])}{fmt(So[k])}")
    print("\nScan log (optimized, nominal trial):")
    for s in ro[0].get("scans", []):
        print(f"  tree {s['tree']}: t={s['t_s']:5.2f} s  x_err={s['x_err_m']:+.3f} m  lane_y={s['lane_y_m']:+.3f} m  "
              f"sway {s['sway_deg']:.2f} deg  lean {s['lean_deg']:.1f} deg  {'SCAN OK' if s['ok'] else 'SCAN BAD'}")
    print(f"\nCPU time: optimize {t_opt:.1f} s ({n_eval} candidates), total {time.time()-t0:.1f} s")
    if a.png:
        write_png(a.png, rb[0]["trace"], ro[0]["trace"], hist)
        print(f"wrote {a.png}")
    if a.json:
        strip = lambda rs: [{k: v for k, v in r.items() if k != "trace"} for r in rs]
        with open(a.json, "w") as f:
            json.dump({"params": dict(zip(PNAMES, popt.tolist())), "straight": straight, "baseline": Sb, "optimized": So,
                       "cem_history": hist, "trials_baseline": strip(rb), "trials_optimized": strip(ro)}, f, indent=1)
    ok = So["falls"] == 0 and So["complete"] == a.trials
    if not ok:
        print("CHECK FAILED: optimized gait fell or did not finish every mission", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
