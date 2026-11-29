#!/usr/bin/env python3
"""OpenArm-scale 7-DoF arm: kinematics, redundancy IK, Newton-Euler dynamics and a contact-rich wiping task.

SIM ONLY. Original code (MIT). Python 3 + numpy, CPU.

What it does:
  * 7-DoF humanoid-scale arm model (shoulder pitch/roll/yaw, elbow, forearm
    yaw, wrist pitch, pad roll), forward kinematics and the 6x7 geometric Jacobian;
  * damped-least-squares IK with null-space posture control (uses the 7th DoF);
  * recursive Newton-Euler inverse dynamics (gravity, Coriolis, inertia) and
    the joint-space mass matrix from link Jacobians;
  * a wiping task on a table: the tool pad is pressed onto a spring-damper
    surface with Coulomb friction while it traces a figure-8. The controller is
    Cartesian impedance in x/y + orientation, an explicit PI force loop on the
    normal force, model-based gravity compensation (from a deliberately WRONG
    mass model) and null-space posture damping. Torques are clipped to assumed
    limits; force tracking, path error, torque and speed use are reported.

All link lengths, masses, inertias and joint limits are GUESSES for a
humanoid-scale arm. They are NOT official OpenArm values.

Exit codes: 0 ok, 1 a task check failed (force error, contact loss, torque or
speed limits), 2 bad input.
"""
import argparse, json, math, os, struct, sys, zlib
import numpy as np

G = 9.81
# ---- geometry guesses (m) ----
SHOULDER = np.array([0.0, 0.0, 0.35])   # shoulder centre above the table surface (z = 0)
L_UP, L_FORE, L_HAND = 0.28, 0.24, 0.12  # shoulder->elbow, elbow->wrist, wrist->pad
# joint axes in the local frame (before the joint rotates): pitch=y, roll=x, yaw=z
AXES = np.array([[0, 1, 0], [1, 0, 0], [0, 0, 1], [0, 1, 0], [0, 0, 1], [0, 1, 0], [0, 0, 1]], float)
# translation from frame i-1 to joint i, expressed in frame i-1
OFFS = np.array([SHOULDER, [0, 0, 0], [0, 0, 0], [0, 0, -L_UP], [0, 0, 0], [0, 0, -L_FORE], [0, 0, 0]], float)
TOOL = np.array([0.0, 0.0, -L_HAND])
N = 7
# ---- mass guesses (kg) and centre of mass in each link frame ----
MASS = np.array([0.9, 0.8, 1.6, 0.6, 1.1, 0.4, 0.7])
COM = np.array([[0, 0, 0], [0, 0, 0], [0, 0, -0.13], [0, 0, -0.03], [0, 0, -0.11], [0, 0, 0], [0, 0, -0.07]], float)
_R = 0.04  # link radius guess


def _inertia(m, length):
    if length <= 0:
        return np.eye(3) * 0.4 * m * _R ** 2
    t = m * length ** 2 / 12 + m * _R ** 2 / 4
    return np.diag([t, t, 0.5 * m * _R ** 2])


LINK_LEN = [0, 0, L_UP, 0.06, L_FORE, 0, 0.12]
INERTIA = np.array([_inertia(m, l) for m, l in zip(MASS, LINK_LEN)])
# ---- joint limit guesses ----
Q_MIN = np.array([-3.0, -1.6, -2.6, -2.4, -2.6, -1.9, -2.9])
Q_MAX = np.array([1.2, 1.6, 2.6, 0.05, 2.6, 1.9, 2.9])
TAU_MAX = np.array([40, 40, 27, 27, 7, 7, 7], float)     # N m
QD_MAX = np.array([3.1, 3.1, 3.1, 3.1, 6.3, 6.3, 6.3])     # rad/s
Q_NOM = np.array([-0.55, 0.0, 0.0, -1.5, 0.0, 2.05, 0.0])  # elbow-down "at the table" posture


# reflected rotor inertia of each actuator (kg m^2, guess); adds to the mass-matrix diagonal
ARMATURE = np.array([0.04, 0.04, 0.02, 0.02, 0.006, 0.006, 0.006])


def model(mass_scale=1.0, com_scale=1.0):
    return dict(m=MASS * mass_scale, c=COM * com_scale, I=INERTIA * mass_scale, arm=ARMATURE * mass_scale)


PLANT = model()


def rot(axis, a):
    x, y, z = axis
    c, s, v = math.cos(a), math.sin(a), 1 - math.cos(a)
    return np.array([[c + x * x * v, x * y * v - z * s, x * z * v + y * s],
                     [y * x * v + z * s, c + y * y * v, y * z * v - x * s],
                     [z * x * v - y * s, z * y * v + x * s, c + z * z * v]])


def kin(q):
    """Frames after each joint: rotations R[i], origins o[i], world axes w[i]; plus tool pos/rot."""
    R, o, w = [], [], []
    Rp, op = np.eye(3), np.zeros(3)
    for i in range(N):
        oi = op + Rp @ OFFS[i]
        wi = Rp @ AXES[i]
        Ri = Rp @ rot(AXES[i], q[i])
        R.append(Ri); o.append(oi); w.append(wi)
        Rp, op = Ri, oi
    return R, o, w, op + Rp @ TOOL, Rp


def fk(q):
    _, _, _, p, Rt = kin(q)
    return p, Rt


def jacobian(q, K=None):
    K = K or kin(q)
    R, o, w, p, _ = K
    J = np.zeros((6, N))
    for i in range(N):
        J[:3, i] = np.cross(w[i], p - o[i]); J[3:, i] = w[i]
    return J


def rotvec(Rm):
    """Log map SO(3) -> axis*angle."""
    c = max(-1.0, min(1.0, (np.trace(Rm) - 1) / 2))
    a = math.acos(c)
    v = np.array([Rm[2, 1] - Rm[1, 2], Rm[0, 2] - Rm[2, 0], Rm[1, 0] - Rm[0, 1]])
    if a < 1e-9:
        return 0.5 * v
    if math.pi - a < 1e-6:
        Bm = (Rm + np.eye(3)) / 2
        k = int(np.argmax(np.diag(Bm)))
        ax = Bm[:, k] / math.sqrt(max(Bm[k, k], 1e-12))
        return ax * a
    return v * a / (2 * math.sin(a))


def potential(q, M=PLANT):
    R, o, _, _, _ = kin(q)
    return sum(M["m"][i] * G * (o[i] + R[i] @ M["c"][i])[2] for i in range(N))


def rnea(q, qd, qdd, M=PLANT, g=G):
    """Recursive Newton-Euler (world-frame vectors). Returns joint torques."""
    R, o, w, _, _ = kin(q)
    om, al, ao = np.zeros(3), np.zeros(3), np.array([0.0, 0.0, g])  # base accel = -gravity
    op = o[0]
    F, Nm, cs = [], [], []
    for i in range(N):
        r = o[i] - op
        ao = ao + np.cross(al, r) + np.cross(om, np.cross(om, r))
        wq = w[i] * qd[i]
        al = al + w[i] * qdd[i] + np.cross(om, wq)
        om = om + wq
        rc = R[i] @ M["c"][i]
        ac = ao + np.cross(al, rc) + np.cross(om, np.cross(om, rc))
        Iw = R[i] @ M["I"][i] @ R[i].T
        F.append(M["m"][i] * ac); Nm.append(Iw @ al + np.cross(om, Iw @ om)); cs.append(rc)
        op = o[i]
    tau = np.zeros(N)
    f, n = np.zeros(3), np.zeros(3)
    for i in range(N - 1, -1, -1):
        rn = (o[i + 1] - o[i]) if i < N - 1 else np.zeros(3)
        n = Nm[i] + n + np.cross(cs[i], F[i]) + np.cross(rn, f)
        f = F[i] + f
        tau[i] = w[i] @ n
    return tau + M["arm"] * qdd


def mass_matrix(q, M=PLANT, K=None):
    """M(q) = sum_k m_k Jv_k^T Jv_k + Jw_k^T I_k Jw_k (link-COM Jacobians) + diag(armature)."""
    R, o, w, _, _ = K or kin(q)
    Mm = np.zeros((N, N))
    W = np.array(w).T
    for k in range(N):
        c = o[k] + R[k] @ M["c"][k]
        Jv = np.zeros((3, N)); Jw = np.zeros((3, N))
        for i in range(k + 1):
            Jv[:, i] = np.cross(w[i], c - o[i])
        Jw[:, :k + 1] = W[:, :k + 1]
        Iw = R[k] @ M["I"][k] @ R[k].T
        Mm += M["m"][k] * Jv.T @ Jv + Jw.T @ Iw @ Jw
    return Mm + np.diag(M["arm"])


def ik(p_d, R_d, seed=None, iters=200, lam=0.02, k_null=0.1, tol=1e-8, restarts=12, rng=None):
    """DLS IK on [position; orientation] with null-space pull toward Q_NOM; random restarts."""
    rng = rng or np.random.default_rng(0)
    seeds = [Q_NOM.copy() if seed is None else np.array(seed, float)]
    for _ in range(restarts):
        seeds.append(rng.uniform(Q_MIN, Q_MAX))
    best = None
    for q in seeds:
        q = q.copy()
        for it in range(iters):
            K = kin(q); p, Rt = K[3], K[4]
            e = np.concatenate([p_d - p, rotvec(R_d @ Rt.T)])
            err = np.linalg.norm(e)
            if err < tol:
                break
            J = jacobian(q, K)
            l2 = lam ** 2 if err > 1e-4 else 1e-8
            JJ = J @ J.T + l2 * np.eye(6)
            dq = J.T @ np.linalg.solve(JJ, e)
            Jp = J.T @ np.linalg.inv(J @ J.T + 1e-8 * np.eye(6))
            if err > 1e-5:  # posture pull only while far away; pure Gauss-Newton to finish
                dq += (np.eye(N) - Jp @ J) @ (k_null * (Q_NOM - q))
            s = np.linalg.norm(dq)
            if s > 0.3:
                dq *= 0.3 / s
            q = np.clip(q + dq, Q_MIN, Q_MAX)
        if best is None or err < best[1]:
            best = (q, err)
        if err < tol:
            break
    return best[0], best[1]


# ---------------- wiping task ----------------
DEFAULTS = dict(force=15.0, k_contact=2.0e4, c_contact=150.0, mu=0.3, mass_error=0.08, noise=0.3,
                center=(0.38, 0.0), amp=(0.05, 0.10), period=4.0, loops=1.0, dt=1e-3,
                kxy=1500.0, dxy=90.0, ko=30.0, do=0.6, kp_f=0.6, ki_f=25.0, dz=60.0,
                kn=4.0, dn=0.6, force_tol=1.5, seed=3)
R_DOWN = np.eye(3)   # tool frame aligned with world: pad points straight down


def wipe_path(t, P):
    """Figure-8 in x/y with a 0.5 s smoothstep amplitude envelope at both ends."""
    T = P["period"] * P["loops"]
    s = min(max(t / 0.5, 0), 1); e = min(max((T - t) / 0.5, 0), 1)
    env = (s * s * (3 - 2 * s)) * (e * e * (3 - 2 * e))
    w = 2 * math.pi / P["period"]
    cx, cy = P["center"]; ax, ay = P["amp"]
    return np.array([cx + env * ax * math.sin(2 * w * t), cy + env * ay * math.sin(w * t)])


def run_task(**kw):
    P = dict(DEFAULTS); P.update(kw)
    rng = np.random.default_rng(P["seed"])
    dt = P["dt"]
    ctrl_model = model(mass_scale=1 + P["mass_error"], com_scale=1 + 0.5 * P["mass_error"])
    hover = 0.03
    start = np.array([P["center"][0], P["center"][1], hover])
    q, ik_err = ik(start, R_DOWN)
    if ik_err > 1e-6:
        raise ValueError("start pose unreachable (IK err %.2e)" % ik_err)
    q_post = q.copy()
    qd = np.zeros(N)
    T_wipe = P["period"] * P["loops"]
    phase, t_contact, t_wipe0, fint, Fs = "approach", None, None, 0.0, 0.0
    log = {k: [] for k in ("t", "Fn", "Fd", "x", "y", "xd", "yd", "tau", "qd", "phase", "orient")}
    t, sat_steps, steps = 0.0, 0, 0
    t_end_max = 2.0 + T_wipe + 1.5
    while t < t_end_max:
        K = kin(q); p, Rt = K[3], K[4]
        J = jacobian(q, K)
        v = J @ qd
        # --- plant contact (pad = point at the tool tip, surface z = 0) ---
        pen = -p[2]
        Fn = max(0.0, P["k_contact"] * pen - P["c_contact"] * v[2]) if pen > 0 else 0.0
        vt = v[:2]
        Ft = -P["mu"] * Fn * vt / math.sqrt(vt @ vt + 0.005 ** 2)
        Fc = np.array([Ft[0], Ft[1], Fn])
        # --- sensor: 1 kHz with noise and a 40 Hz first-order filter ---
        a_f = dt / (dt + 1 / (2 * math.pi * 40))
        Fs += a_f * (Fn + rng.normal(0, P["noise"]) - Fs)
        # --- phase logic / references ---
        if phase == "approach":
            z_d = hover - 0.05 * t
            if Fs > 3.0:
                phase, t_contact = "press", t
        elif phase == "press" and t - t_contact >= 0.5:
            phase, t_wipe0 = "wipe", t
        elif phase == "wipe" and t - t_wipe0 >= T_wipe:
            phase, t_lift, z_lift0 = "lift", t, p[2]
        elif phase == "lift" and t - t_lift >= 0.8:
            break
        if phase == "approach" and t > 2.0:
            raise RuntimeError("never touched the surface")
        tw = (t - t_wipe0) if phase == "wipe" else 0.0
        if phase == "wipe":
            xy_d = wipe_path(tw, P); xy_v = (wipe_path(tw + 1e-4, P) - wipe_path(tw - 1e-4, P)) / 2e-4
        else:
            xy_d = np.array(P["center"]); xy_v = np.zeros(2)
        Fd = 0.0
        F = np.zeros(6)
        F[:2] = P["kxy"] * (xy_d - p[:2]) + P["dxy"] * (xy_v - v[:2])
        if phase in ("press", "wipe"):
            Fd = P["force"] * min(1.0, (t - t_contact) / 0.3)
            e = Fd - Fs
            fint += e * dt
            fint = max(-20.0, min(20.0, fint * 1.0))
            F[2] = -(Fd + P["kp_f"] * e + P["ki_f"] * fint) - P["dz"] * v[2]
        else:
            if phase == "approach":
                z_ref = z_d
            else:  # smoothstep lift from the contact height to hover over 0.5 s
                u = min(1.0, (t - t_lift) / 0.5)
                z_ref = z_lift0 + (hover - z_lift0) * u * u * (3 - 2 * u)
            F[2] = P["kxy"] * (z_ref - p[2]) - P["dxy"] * v[2]
        eo = rotvec(R_DOWN @ Rt.T)
        F[3:] = P["ko"] * eo - P["do"] * v[3:]
        Jp = J.T @ np.linalg.inv(J @ J.T + 1e-6 * np.eye(6))
        Nproj = np.eye(N) - J.T @ Jp.T
        tau = rnea(q, np.zeros(N), np.zeros(N), ctrl_model) + J.T @ F \
            + Nproj @ (P["kn"] * (q_post - q) - P["dn"] * qd)
        sat = np.abs(tau) > TAU_MAX
        sat_steps += bool(sat.any())
        tau = np.clip(tau, -TAU_MAX, TAU_MAX)
        # --- plant dynamics (true masses, joint friction, contact wrench at the pad) ---
        Mp = mass_matrix(q, PLANT, K)
        h = rnea(q, qd, np.zeros(N), PLANT)
        fric = 0.3 * qd + 0.25 * np.tanh(qd / 0.02)
        qdd = np.linalg.solve(Mp, tau - h - fric + J[:3].T @ Fc)
        qd = qd + dt * qdd
        q = q + dt * qd
        if not np.all(np.isfinite(q)):
            raise RuntimeError("simulation blew up")
        t += dt; steps += 1
        for k, val in (("t", t), ("Fn", Fn), ("Fd", Fd), ("x", p[0]), ("y", p[1]), ("xd", xy_d[0]),
                       ("yd", xy_d[1]), ("tau", tau.copy()), ("qd", qd.copy()), ("phase", phase),
                       ("orient", math.degrees(np.linalg.norm(eo)))):
            log[k].append(val)
    L = {k: (np.array(v) if k != "phase" else v) for k, v in log.items()}
    ph = np.array(L["phase"])
    wipe = (ph == "wipe") & (L["t"] >= t_wipe0 + 0.3)
    fe = L["Fn"][wipe] - L["Fd"][wipe]
    pe = np.hypot(L["x"][wipe] - L["xd"][wipe], L["y"][wipe] - L["yd"][wipe])
    tau_use = np.abs(L["tau"]) / TAU_MAX
    qd_use = np.abs(L["qd"]) / QD_MAX
    path_len = float(np.sum(np.hypot(np.diff(L["x"][wipe]), np.diff(L["y"][wipe]))))
    res = dict(
        force_set_N=P["force"], contact_time_s=round(t_contact, 3),
        force_rms_err_N=float(np.sqrt(np.mean(fe ** 2))), force_max_err_N=float(np.max(np.abs(fe))),
        force_mean_N=float(np.mean(L["Fn"][wipe])),
        contact_loss_frac=float(np.mean(L["Fn"][wipe] <= 0)),
        path_rms_err_mm=float(1000 * np.sqrt(np.mean(pe ** 2))), path_max_err_mm=float(1000 * np.max(pe)),
        wiped_path_m=path_len, orient_max_err_deg=float(np.max(L["orient"][wipe])),
        peak_tau_frac=[round(float(x), 3) for x in tau_use.max(0)],
        peak_tau_Nm=[round(float(x), 2) for x in np.abs(L["tau"]).max(0)],
        peak_qd_frac=[round(float(x), 3) for x in qd_use.max(0)],
        torque_sat_frac=sat_steps / steps, steps=steps,
        mass_error=P["mass_error"], mu=P["mu"], k_contact=P["k_contact"])
    fails = []
    if res["force_rms_err_N"] > P["force_tol"]: fails.append("force RMS error %.2f N > %.2f N" % (res["force_rms_err_N"], P["force_tol"]))
    if res["contact_loss_frac"] > 0.01: fails.append("lost contact %.1f%% of wipe" % (100 * res["contact_loss_frac"]))
    if res["torque_sat_frac"] > 0.01: fails.append("torque limit hit on %.1f%% of steps" % (100 * res["torque_sat_frac"]))
    if max(res["peak_qd_frac"]) > 1.0: fails.append("joint speed limit exceeded")
    res["fails"] = fails; res["ok"] = not fails
    return res, L


# ---------------- PNG (own writer, no matplotlib) ----------------
def _png(path, img):
    H, W, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(H))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _poly(img, xs, ys, box, xr, yr, col, thick=1):
    x0, y0, w, h = box
    px = x0 + (np.asarray(xs) - xr[0]) / (xr[1] - xr[0]) * (w - 1)
    py = y0 + h - 1 - (np.asarray(ys) - yr[0]) / (yr[1] - yr[0]) * (h - 1)
    for i in range(len(px) - 1):
        n = int(max(abs(px[i + 1] - px[i]), abs(py[i + 1] - py[i]))) + 1
        for s in np.linspace(0, 1, n + 1):
            x = int(round(px[i] + s * (px[i + 1] - px[i]))); y = int(round(py[i] + s * (py[i + 1] - py[i])))
            for dx in range(-(thick // 2), thick // 2 + 1):
                for dy in range(-(thick // 2), thick // 2 + 1):
                    if x0 <= x + dx < x0 + w and y0 <= y + dy < y0 + h:
                        img[y + dy, x + dx] = col


def _frame(img, box, grid_y=()):
    x0, y0, w, h = box
    img[y0:y0 + h, x0:x0 + w] = 250
    for gy in grid_y:
        img[gy, x0:x0 + w] = 225
    img[y0, x0:x0 + w] = img[y0 + h - 1, x0:x0 + w] = 120
    img[y0:y0 + h, x0] = img[y0:y0 + h, x0 + w - 1] = 120


def write_png(path, L, res, W=960, H=480):
    img = np.full((H, W, 3), 235, np.uint8)
    t = L["t"]
    # panel 1: normal force vs set point (top-left)
    b1 = (20, 20, 560, 210)
    fmax = max(5.0, float(np.max(L["Fn"])) * 1.1)
    _frame(img, b1, [int(b1[1] + b1[3] - 1 - k / fmax * (b1[3] - 1)) for k in range(0, int(fmax), 5)])
    _poly(img, t, L["Fn"], b1, (0, t[-1]), (0, fmax), (40, 90, 200))
    _poly(img, t, L["Fd"], b1, (0, t[-1]), (0, fmax), (230, 120, 20), 2)
    # panel 2: torque use |tau|/limit per joint (bottom-left), red line = limit
    b2 = (20, 250, 560, 210)
    _frame(img, b2, [int(b2[1] + b2[3] - 1 - k * (b2[3] - 1) / 1.1) for k in (0.25, 0.5, 0.75)])
    cols = [(200, 40, 40), (230, 140, 20), (180, 180, 0), (40, 160, 60), (30, 150, 200), (60, 60, 200), (150, 60, 180)]
    for j in range(N):
        _poly(img, t[::5], (np.abs(L["tau"][::5, j]) / TAU_MAX[j]), b2, (0, t[-1]), (0, 1.1), cols[j])
    _poly(img, [0, t[-1]], [1, 1], b2, (0, t[-1]), (0, 1.1), (220, 0, 0), 1)
    # panel 3: top-down wipe path, desired vs actual (right)
    b3 = (600, 20, 340, 440)
    _frame(img, b3)
    ph = np.array(L["phase"]); m = ph == "wipe"
    yr = (-0.14, 0.14); xr_c = 0.38; xr = (xr_c - 0.14 * 440 / 340, xr_c + 0.14 * 440 / 340)
    # plot with y horizontal, x vertical (arm reaches "up" the image)
    _poly(img, L["yd"][m], L["xd"][m], b3, yr, xr, (230, 120, 20), 3)
    _poly(img, L["y"][m], L["x"][m], b3, yr, xr, (40, 90, 200), 1)
    _png(path, img)


# ---------------- self-test ----------------
def self_test(verbose=True):
    rng = np.random.default_rng(1)
    ok_all = True
    def check(name, ok, info=""):
        nonlocal ok_all
        ok_all &= bool(ok)
        if verbose: print("%-4s %s %s" % ("ok" if ok else "FAIL", name, info))
    # 1 IK o FK round trip
    n_ok, worst = 0, 0.0
    for _ in range(60):
        qt = rng.uniform(Q_MIN * 0.85, Q_MAX * 0.85)
        p, Rt = fk(qt)
        q, err = ik(p, Rt, rng=rng)
        p2, R2 = fk(q)
        e = max(np.linalg.norm(p2 - p), np.linalg.norm(rotvec(Rt @ R2.T)))
        n_ok += e < 1e-6; worst = max(worst, e) if e < 1e-6 else worst
    check("IK∘FK round trip (pose + orientation), random targets", n_ok >= 57, "%d/60 < 1e-6, worst converged %.1e" % (n_ok, worst))
    # 2 Jacobian vs finite difference
    q = rng.uniform(Q_MIN * 0.8, Q_MAX * 0.8); J = jacobian(q); h = 1e-6; Jn = np.zeros((6, N))
    p0, R0 = fk(q)
    for i in range(N):
        dq = np.zeros(N); dq[i] = h
        p1, R1 = fk(q + dq)
        Jn[:3, i] = (p1 - p0) / h; Jn[3:, i] = rotvec(R1 @ R0.T) / h
    check("Jacobian vs finite difference", np.abs(J - Jn).max() < 1e-5, "max %.1e" % np.abs(J - Jn).max())
    # 3 gravity torque = gradient of potential energy
    gt = rnea(q, np.zeros(N), np.zeros(N)); gn = np.zeros(N)
    for i in range(N):
        dq = np.zeros(N); dq[i] = 1e-6
        gn[i] = (potential(q + dq) - potential(q - dq)) / 2e-6
    check("RNEA gravity torque = dPE/dq", np.abs(gt - gn).max() < 1e-6, "max %.1e N m" % np.abs(gt - gn).max())
    # 4 mass matrix: Jacobian formula vs RNEA columns, symmetric positive definite
    Mj = mass_matrix(q); Mr = np.zeros((N, N))
    for i in range(N):
        e = np.zeros(N); e[i] = 1
        Mr[:, i] = rnea(q, np.zeros(N), e, g=0.0)
    check("mass matrix: link Jacobians = RNEA columns, SPD",
          np.abs(Mj - Mr).max() < 1e-10 and np.all(np.linalg.eigvalsh(Mj) > 0), "max %.1e" % np.abs(Mj - Mr).max())
    # 5 energy conservation of the free (unactuated, frictionless) arm, RK4
    def f(x):
        qq, vv = x[:N], x[N:]
        return np.concatenate([vv, np.linalg.solve(mass_matrix(qq), -rnea(qq, vv, np.zeros(N)))])
    x = np.concatenate([Q_NOM + 0.3, np.zeros(N)])
    E = lambda x: 0.5 * x[N:] @ mass_matrix(x[:N]) @ x[N:] + potential(x[:N])
    E0, dt, Emax = E(x), 5e-4, 0.0
    for _ in range(600):
        k1 = f(x); k2 = f(x + dt / 2 * k1); k3 = f(x + dt / 2 * k2); k4 = f(x + dt * k3)
        x = x + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        Emax = max(Emax, abs(E(x) - E0))
    ke = 0.5 * x[N:] @ mass_matrix(x[:N]) @ x[N:]
    check("free-fall energy conserved (0.3 s, RK4)", Emax < 1e-5 * max(1.0, ke), "drift %.1e J, KE %.2f J" % (Emax, ke))
    # 6 null-space motion leaves the pad still
    J = jacobian(Q_NOM); Jp = np.linalg.pinv(J); z = (np.eye(N) - Jp @ J) @ rng.normal(size=N)
    check("null-space velocity moves no task coord", np.linalg.norm(J @ z) < 1e-10 and np.linalg.norm(z) > 1e-3,
          "|J z| %.1e" % np.linalg.norm(J @ z))
    # 7 force tracking within tolerance on the default wipe (with 8% model error)
    res, _ = run_task()
    check("wipe: force tracking within 1.5 N RMS, contact kept", res["ok"],
          "rms %.2f N, max %.2f N, loss %.1f%%" % (res["force_rms_err_N"], res["force_max_err_N"], 100 * res["contact_loss_frac"]))
    # 8 integral action matters: no force loop -> model error shows up as force bias
    res2, _ = run_task(kp_f=0.0, ki_f=0.0, mass_error=0.25, loops=0.5)
    check("feed-forward only with 25% model error is worse", res2["force_rms_err_N"] > res["force_rms_err_N"],
          "%.2f N vs %.2f N" % (res2["force_rms_err_N"], res["force_rms_err_N"]))
    # 9 fail closed: excessive press force saturates torques
    res3, _ = run_task(force=150.0, loops=0.5)
    check("150 N press fails closed", not res3["ok"], "; ".join(res3["fails"]))
    return ok_all


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--force", type=float, default=DEFAULTS["force"], help="normal force set point, N")
    ap.add_argument("--mu", type=float, default=DEFAULTS["mu"])
    ap.add_argument("--k-contact", type=float, default=DEFAULTS["k_contact"], help="surface stiffness, N/m")
    ap.add_argument("--mass-error", type=float, default=DEFAULTS["mass_error"], help="controller model mass error (fraction)")
    ap.add_argument("--period", type=float, default=DEFAULTS["period"], help="figure-8 period, s")
    ap.add_argument("--loops", type=float, default=DEFAULTS["loops"])
    ap.add_argument("--seed", type=int, default=DEFAULTS["seed"])
    ap.add_argument("--png"); ap.add_argument("--json")
    ap.add_argument("--sweep", action="store_true", help="force set point x surface stiffness grid")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return 0 if self_test() else 1
    if a.force <= 0 or a.k_contact <= 0 or a.mu < 0 or a.period <= 1.0 or a.loops <= 0 or not (-0.5 < a.mass_error < 1):
        print("bad input", file=sys.stderr); return 2
    try:
        res, L = run_task(force=a.force, mu=a.mu, k_contact=a.k_contact, mass_error=a.mass_error,
                          period=a.period, loops=a.loops, seed=a.seed)
    except (ValueError, RuntimeError) as e:
        print("FAIL:", e); return 1
    print(json.dumps(res, indent=1))
    if a.png:
        write_png(a.png, L, res)
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)
    if a.sweep:
        print("\nsweep: force set point (N) x surface stiffness (N/m) -> rms err N / peak torque use / ok")
        for k in (5e3, 2e4, 1e5):
            row = []
            for fset in (5, 15, 30, 60):
                try:
                    r, _ = run_task(force=fset, k_contact=k, mu=a.mu, mass_error=a.mass_error, seed=a.seed)
                    row.append("%5.2f/%3.0f%%/%s" % (r["force_rms_err_N"], 100 * max(r["peak_tau_frac"]), "ok" if r["ok"] else "FAIL"))
                except (ValueError, RuntimeError) as e:
                    row.append("error")
            print("k=%6.0f  " % k + "  ".join("F=%2d:%s" % (f_, s) for f_, s in zip((5, 15, 30, 60), row)))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
