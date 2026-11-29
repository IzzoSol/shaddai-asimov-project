#!/usr/bin/env python3
"""Stance PD gain study for a small (~16 kg) humanoid in the sagittal plane. SIM ONLY.

Original stdlib-only code (CPU). Answers "how stiff do the joint position gains have to be
for the robot to hold its own standing pose?" two ways and checks they agree:

  1. analytic: gravity acts like a negative spring. Linearise the potential energy V(q)
     around the pose; a joint-space PD with gain kp holds the pose only if kp*I + H_V is
     positive definite, so kp_min = -min eig(H_V).
  2. simulated: full nonlinear 3-link dynamics (ankle, knee, hip; feet flat, ankle pinned),
     1 kHz semi-implicit Euler, 1 kHz zero-order-hold joint PD (motor-driver style) with a sensing/actuation delay,
     torque limits, and a foot-tipping check (ankle torque vs. weight x heel/toe lever).

Outputs a gain sweep (sag per joint, peak torque, fell / tipped), the largest delay the
chosen gain tolerates, and a PNG preview. Body sizes are approximate guesses for a robot
of this class, not measured values; nothing here talks to hardware.

  python3 stance_gain_study.py                # sweep + previews/stance_gain_study.png
  python3 stance_gain_study.py --kp 100 --delay-ms 10 --push 0.4
  python3 stance_gain_study.py --self-test
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib

G = 9.81
HERE = os.path.dirname(os.path.abspath(__file__))

# Sagittal model: both legs lumped into one chain. Lengths m, masses kg, COM offset from the
# proximal joint m, inertia about COM kg m^2. APPROXIMATE guesses for a ~0.9 m / 16 kg robot.
BODY = [
    {"name": "shank", "l": 0.30, "m": 2.0, "c": 0.13, "I": 0.016},
    {"name": "thigh", "l": 0.30, "m": 4.0, "c": 0.12, "I": 0.032},
    {"name": "trunk", "l": 0.40, "m": 10.0, "c": 0.18, "I": 0.14},
]
JOINTS = ["ankle", "knee", "hip"]
# Standing pose (relative joint angles, rad, + = lean forward / flex): slight crouch.
POSE = [math.radians(8.0), math.radians(-20.0), math.radians(14.0)]
TAU_MAX = [40.0, 60.0, 60.0]       # lumped both-leg torque limits, N m (guess)
FOOT_TOE, FOOT_HEEL = 0.10, 0.05   # ankle-to-toe / ankle-to-heel, m (guess)
FALL_RAD = math.radians(25.0)


# ---------------------------------------------------------------- kinematics / dynamics
def _abs_angles(q):
    out, s = [], 0.0
    for qi in q:
        s += qi
        out.append(s)
    return out


def com_points(q, body=BODY):
    """COM position (x forward, z up) of each link; angles measured from vertical."""
    phi = _abs_angles(q)
    pts, bx, bz = [], 0.0, 0.0
    for i, b in enumerate(body):
        pts.append((bx + b["c"] * math.sin(phi[i]), bz + b["c"] * math.cos(phi[i])))
        bx += b["l"] * math.sin(phi[i])
        bz += b["l"] * math.cos(phi[i])
    return pts


def com_jacobians(q, body=BODY):
    """Jv[i][k] = d(x_i, z_i)/dq_k for link COM i."""
    phi = _abs_angles(q)
    n = len(body)
    J = []
    for i in range(n):
        row = []
        for k in range(n):
            if k > i:
                row.append((0.0, 0.0))
                continue
            dx = dz = 0.0
            for j in range(k, i):
                dx += body[j]["l"] * math.cos(phi[j])
                dz -= body[j]["l"] * math.sin(phi[j])
            dx += body[i]["c"] * math.cos(phi[i])
            dz -= body[i]["c"] * math.sin(phi[i])
            row.append((dx, dz))
        J.append(row)
    return J


def mass_matrix(q, body=BODY):
    n = len(body)
    J = com_jacobians(q, body)
    M = [[0.0] * n for _ in range(n)]
    for i, b in enumerate(body):
        for r in range(n):
            for c in range(n):
                vr, vc = J[i][r], J[i][c]
                M[r][c] += b["m"] * (vr[0] * vc[0] + vr[1] * vc[1])
                if r <= i and c <= i:
                    M[r][c] += b["I"]
    return M


def potential(q, body=BODY):
    return sum(b["m"] * G * p[1] for b, p in zip(body, com_points(q, body)))


def gravity_torque(q, body=BODY):
    """dV/dq (what the motors must cancel to hold still)."""
    J = com_jacobians(q, body)
    n = len(body)
    return [sum(body[i]["m"] * G * J[i][k][1] for i in range(n)) for k in range(n)]


def coriolis(q, qd, body=BODY, h=1e-6):
    """C(q,qd)qd = Mdot qd - 0.5 d/dq (qd^T M qd), by central differences on M."""
    n = len(q)
    dM = []
    for k in range(n):
        qp = list(q); qm = list(q)
        qp[k] += h; qm[k] -= h
        Mp, Mm = mass_matrix(qp, body), mass_matrix(qm, body)
        dM.append([[(Mp[r][c] - Mm[r][c]) / (2 * h) for c in range(n)] for r in range(n)])
    out = []
    for r in range(n):
        s = 0.0
        for k in range(n):
            for c in range(n):
                s += (dM[k][r][c] - 0.5 * dM[r][k][c]) * qd[k] * qd[c]
        out.append(s)
    return out


def solve(A, b):
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for col in range(n):
        p = max(range(col, n), key=lambda r: abs(M[r][col]))
        M[col], M[p] = M[p], M[col]
        for r in range(n):
            if r != col:
                f = M[r][col] / M[col][col]
                for c in range(col, n + 1):
                    M[r][c] -= f * M[col][c]
    return [M[i][n] / M[i][i] for i in range(n)]


def sym_eigs(A, sweeps=60):
    """Jacobi eigenvalues of a small symmetric matrix."""
    n = len(A)
    a = [list(r) for r in A]
    for _ in range(sweeps):
        off = sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j)
        if off < 1e-20:
            break
        for p in range(n):
            for r in range(p + 1, n):
                if abs(a[p][r]) < 1e-15:
                    continue
                th = 0.5 * math.atan2(2 * a[p][r], a[r][r] - a[p][p])
                c, s = math.cos(th), math.sin(th)
                for k in range(n):
                    akp, akr = a[k][p], a[k][r]
                    a[k][p], a[k][r] = c * akp - s * akr, s * akp + c * akr
                for k in range(n):
                    apk, ark = a[p][k], a[r][k]
                    a[p][k], a[r][k] = c * apk - s * ark, s * apk + c * ark
    return sorted(a[i][i] for i in range(n))


def gravity_stiffness(q, body=BODY, h=1e-5):
    """Hessian of V at q (negative eigenvalues = gravity pulling the pose over)."""
    n = len(q)
    H = [[0.0] * n for _ in range(n)]
    for k in range(n):
        qp = list(q); qm = list(q)
        qp[k] += h; qm[k] -= h
        gp, gm = gravity_torque(qp, body), gravity_torque(qm, body)
        for r in range(n):
            H[r][k] = (gp[r] - gm[r]) / (2 * h)
    for r in range(n):
        for k in range(r + 1, n):
            H[r][k] = H[k][r] = 0.5 * (H[r][k] + H[k][r])
    return H


def kp_min_analytic(q=POSE, body=BODY):
    return max(0.0, -sym_eigs(gravity_stiffness(q, body))[0])


# ---------------------------------------------------------------- simulation
def apparent_inertia(q=POSE, body=BODY):
    """Inertia each joint feels when the other joints are free: 1 / (M^-1)_kk.

    Much smaller than M_kk for a chain like this; sizing damping on M_kk overdamps the
    light internal mode and makes it delay-sensitive (see README)."""
    M = mass_matrix(q, body)
    n = len(q)
    out = []
    for k in range(n):
        e = [0.0] * n
        e[k] = 1.0
        out.append(1.0 / solve(M, e)[k])
    return out


def damping_for(kp, q=POSE, body=BODY, zeta=0.7, rule="apparent"):
    if rule == "diagonal":
        M = mass_matrix(q, body)
        m = [M[k][k] for k in range(len(q))]
    else:
        m = apparent_inertia(q, body)
    return [2 * zeta * math.sqrt(kp * mk) for mk in m]


def simulate(kp, delay_ms=5.0, push=0.0, t_end=3.0, dt=0.001, ctrl_hz=1000, body=BODY,
             pose=POSE, tau_max=TAU_MAX, gravity_ff=False, record=False, damping="apparent"):
    """Start at the pose at rest (plus an optional trunk-velocity push, rad/s) and hold it.

    Returns sag per joint (final error, deg), peak |error|, peak torque, fell, tipped, trace.
    """
    n = len(pose)
    kd = damping_for(kp, pose, body, rule=damping)
    q, qd = list(pose), [0.0] * n
    qd[-1] += push
    every = max(1, int(round(1.0 / (ctrl_hz * dt))))
    lag = int(round(delay_ms / 1000.0 / (every * dt)))
    hist = []                      # sensed (q, qd) at each control tick
    tau = [0.0] * n
    m_tot = sum(b["m"] for b in body)
    tip_lim = (m_tot * G * FOOT_TOE, m_tot * G * FOOT_HEEL)
    peak_err, peak_tau, fell, tipped, sat = [0.0] * n, [0.0] * n, False, None, 0
    trace = []
    steps = int(round(t_end / dt))
    for s in range(steps):
        t = s * dt
        if s % every == 0:
            hist.append((list(q), list(qd)))
            qs, qds = hist[max(0, len(hist) - 1 - lag)]
            ff = gravity_torque(pose, body) if gravity_ff else [0.0] * n
            tau = []
            for k in range(n):
                u = ff[k] + kp * (pose[k] - qs[k]) - kd[k] * qds[k]
                if abs(u) > tau_max[k]:
                    sat += 1
                    u = math.copysign(tau_max[k], u)
                tau.append(u)
        # Ground reaction moment at the ankle = motor ankle torque (quasi-static foot check):
        # the robot pushes the foot toes-down when tau_ankle > 0.
        if tipped is None and (tau[0] > tip_lim[0] or -tau[0] > tip_lim[1]):
            tipped = round(t, 3)
        M = mass_matrix(q, body)
        rhs = [tau[k] - gravity_torque(q, body)[k] - c for k, c in enumerate(coriolis(q, qd, body))]
        qdd = solve(M, rhs)
        for k in range(n):
            qd[k] += qdd[k] * dt
            q[k] += qd[k] * dt
            e = abs(q[k] - pose[k])
            peak_err[k] = max(peak_err[k], e)
            peak_tau[k] = max(peak_tau[k], abs(tau[k]))
        if record and s % 5 == 0:
            trace.append((t, [q[k] - pose[k] for k in range(n)]))
        if max(abs(q[k] - pose[k]) for k in range(n)) > FALL_RAD:
            fell = True
            break
    return {
        "kp": kp, "kd": [round(x, 2) for x in kd], "delay_ms": delay_ms, "push": push,
        "sag_deg": [round(math.degrees(q[k] - pose[k]), 3) for k in range(n)],
        "peak_err_deg": [round(math.degrees(x), 2) for x in peak_err],
        "peak_tau": [round(x, 2) for x in peak_tau], "saturated_ticks": sat,
        "fell": fell, "tipped_at": tipped, "t_end": round(t if fell else t_end, 3),
        "trace": trace,
    }


def predicted_sag(kp, q=POSE, body=BODY):
    """Linearised steady-state error (rad): (kp I + H_V) e = -dV/dq at the pose."""
    H = gravity_stiffness(q, body)
    A = [[H[r][c] + (kp if r == c else 0.0) for c in range(len(q))] for r in range(len(q))]
    return solve(A, [-g for g in gravity_torque(q, body)])


def holds(r, sag_tol_deg=5.0):
    return (not r["fell"]) and r["tipped_at"] is None and max(abs(x) for x in r["sag_deg"]) <= sag_tol_deg


def sweep(kps, delay_ms=5.0, push=0.0, t_end=3.0):
    return [simulate(kp, delay_ms, push, t_end) for kp in kps]


def max_delay(kp, push=0.3, delays=(0, 2, 4, 6, 8, 10, 12, 15, 20, 30), t_end=2.5):
    best = None
    for d in delays:
        r = simulate(kp, d, push, t_end)
        if not (r["fell"] or r["tipped_at"] is not None):
            best = d
        else:
            break
    return best


# ---------------------------------------------------------------- PNG preview (stdlib)
def write_png(path, w, h, px):
    raw = b"".join(b"\x00" + bytes(px[y * w * 3:(y + 1) * w * 3]) for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


class Canvas:
    def __init__(self, w, h, bg=(18, 22, 28)):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def dot(self, x, y, c, r=0):
        for yy in range(int(y) - r, int(y) + r + 1):
            for xx in range(int(x) - r, int(x) + r + 1):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    i = (yy * self.w + xx) * 3
                    self.px[i:i + 3] = bytes(c)

    def line(self, x0, y0, x1, y1, c, r=0):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            t = i / n
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, c, r)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1)):
            for x in range(int(x0), int(x1)):
                self.dot(x, y, c)


def render(path, sweep_res, traces, pose=POSE, kp_min=None):
    W, H = 900, 420
    cv = Canvas(W, H)
    # left: stick figure at the pose (grey) and the worst sagging held pose (orange)
    def figure(q, col, ox=140, oy=360, s=300):
        pts = [(0.0, 0.0)]
        phi = _abs_angles(q)
        for i, b in enumerate(BODY):
            x, z = pts[-1]
            pts.append((x + b["l"] * math.sin(phi[i]), z + b["l"] * math.cos(phi[i])))
        cv.line(ox - FOOT_HEEL * s, oy, ox + FOOT_TOE * s, oy, (120, 120, 120), 1)
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            cv.line(ox + x0 * s, oy - z0 * s, ox + x1 * s, oy - z1 * s, col, 2)
        for x, z in pts:
            cv.dot(ox + x * s, oy - z * s, (230, 230, 230), 3)
    soft = [r for r in sweep_res if not r["fell"]]
    if soft:
        worst = soft[0]
        figure([p + math.radians(d) for p, d in zip(pose, worst["sag_deg"])], (240, 150, 60))
    figure(pose, (150, 160, 175))
    # middle: sag (max |deg|) vs kp, red = fell/tipped, green = holds
    x0, x1, y0, y1 = 310, 580, 40, 380
    cv.line(x0, y1, x1, y1, (90, 90, 90)); cv.line(x0, y0, x0, y1, (90, 90, 90))
    kps = [r["kp"] for r in sweep_res]
    lk0, lk1 = math.log(min(kps)), math.log(max(kps))
    sx = lambda kp: x0 + (math.log(kp) - lk0) / max(1e-9, lk1 - lk0) * (x1 - x0)
    sy = lambda d: y1 - min(d, 25.0) / 25.0 * (y1 - y0)
    tol = sy(5.0)
    for x in range(x0, x1, 6):
        cv.dot(x, tol, (90, 90, 60))
    if kp_min:
        X = sx(max(min(kp_min, max(kps)), min(kps)))
        for y in range(y0, y1, 6):
            cv.dot(X, y, (90, 140, 220))
    prev = None
    for r in sweep_res:
        d = 25.0 if r["fell"] else max(abs(v) for v in r["sag_deg"])
        p = (sx(r["kp"]), sy(d))
        if prev:
            cv.line(prev[0], prev[1], p[0], p[1], (180, 180, 180))
        cv.dot(p[0], p[1], (80, 210, 120) if holds(r) else (230, 70, 70), 4)
        prev = p
    # right: trunk pitch error (sum of joint errors, +-10 deg full scale) after a push
    x0, x1, y0, y1 = 620, 880, 40, 380
    ym = (y0 + y1) / 2
    cv.line(x0, ym, x1, ym, (90, 90, 90)); cv.line(x0, y0, x0, y1, (90, 90, 90))
    cols = [(230, 70, 70), (240, 180, 60), (80, 210, 120), (90, 160, 240)]
    for (kp, tr), col in zip(traces, cols):
        if not tr:
            continue
        tmax = 2.5
        pts = [(x0 + t / tmax * (x1 - x0), ym - max(-1, min(1, sum(e) / math.radians(10))) * (y1 - y0) / 2) for t, e in tr]
        for a, b in zip(pts, pts[1:]):
            cv.line(a[0], a[1], b[0], b[1], col, 1)
    write_png(path, W, H, cv.px)


# ---------------------------------------------------------------- self-test
def self_test():
    ok = 0
    checks = []

    def check(name, cond):
        nonlocal ok
        checks.append((name, bool(cond)))
        ok += bool(cond)

    M = mass_matrix(POSE)
    check("mass matrix symmetric", all(abs(M[i][j] - M[j][i]) < 1e-12 for i in range(3) for j in range(3)))
    check("mass matrix positive definite", sym_eigs(M)[0] > 0)
    # gravity torque equals numeric dV/dq
    h = 1e-6
    gnum = []
    for k in range(3):
        qp = list(POSE); qm = list(POSE); qp[k] += h; qm[k] -= h
        gnum.append((potential(qp) - potential(qm)) / (2 * h))
    check("gravity torque = dV/dq", max(abs(a - b) for a, b in zip(gnum, gravity_torque(POSE))) < 1e-5)
    # energy conserved without control (short passive drop, fine step)
    q, qd = list(POSE), [0.0, 0.0, 0.3]
    E0 = 0.5 * sum(qd[r] * M[r][c] * qd[c] for r in range(3) for c in range(3)) + potential(q)
    dt = 1e-4
    for _ in range(2000):
        Mq = mass_matrix(q)
        acc = solve(Mq, [-g - c for g, c in zip(gravity_torque(q), coriolis(q, qd))])
        qd = [v + a * dt for v, a in zip(qd, acc)]
        q = [p + v * dt for p, v in zip(q, qd)]
    Mq = mass_matrix(q)
    E1 = 0.5 * sum(qd[r] * Mq[r][c] * qd[c] for r in range(3) for c in range(3)) + potential(q)
    check("passive energy drift < 0.5%% (%.4f J)" % (E1 - E0), abs(E1 - E0) < 0.005 * abs(E0))
    kmin = kp_min_analytic()
    check("upright pose is gravity-unstable (kp_min > 0)", kmin > 1.0)
    below = simulate(0.6 * kmin, delay_ms=0, t_end=3.0)
    check("kp = 0.6 kp_min falls", below["fell"])
    above = simulate(1.6 * kmin, delay_ms=0, t_end=3.0)
    check("kp = 1.6 kp_min does not fall", not above["fell"])
    stiff = simulate(300, delay_ms=5, t_end=2.0)
    check("kp 300 / 5 ms holds the pose (sag < 5 deg)", holds(stiff))
    pred = predicted_sag(300)
    sim = simulate(300, 0, t_end=3.0)
    err = max(abs(math.degrees(p) - d) for p, d in zip(pred, sim["sag_deg"]))
    check("simulated sag matches linear prediction (max diff %.2f deg)" % err, not sim["fell"] and err < 0.3)
    ff = simulate(300, 0, t_end=3.0, gravity_ff=True)
    check("gravity feed-forward cancels sag", max(abs(x) for x in ff["sag_deg"]) < 0.05)
    lagged = simulate(300, delay_ms=20, push=0.3, t_end=2.5)
    check("20 ms delay at kp 300 is caught (fell or tipped)", lagged["fell"] or lagged["tipped_at"] is not None)
    diag = simulate(300, delay_ms=5, t_end=3.0, damping="diagonal")
    check("diagonal-inertia damping at kp 300 / 5 ms fails where apparent-inertia damping holds",
          (diag["fell"] or diag["tipped_at"] is not None) and holds(stiff))
    weak = simulate(400, delay_ms=0, push=0.0, t_end=1.0, tau_max=[2.0, 2.0, 2.0])
    check("2 N m torque limit cannot hold the pose", weak["fell"] and weak["saturated_ticks"] > 0)
    for name, c in checks:
        print(("PASS " if c else "FAIL ") + name)
    print("self-test %d/%d" % (ok, len(checks)))
    return ok == len(checks)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kp", type=float, help="single run at this gain (N m/rad)")
    ap.add_argument("--delay-ms", type=float, default=5.0)
    ap.add_argument("--push", type=float, default=0.0, help="initial trunk velocity, rad/s")
    ap.add_argument("--gains", default="80,120,150,200,300,500,800")
    ap.add_argument("--png", default=os.path.join(HERE, "previews", "stance_gain_study.png"))
    ap.add_argument("--json", default="")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return 0 if self_test() else 1
    if a.delay_ms < 0 or a.delay_ms > 500 or abs(a.push) > 5:
        print("REJECTED: delay must be 0-500 ms and |push| <= 5 rad/s")
        return 2
    kmin = kp_min_analytic()
    print("pose (deg): " + ", ".join("%s %.1f" % (j, math.degrees(p)) for j, p in zip(JOINTS, POSE)))
    print("gravity holding torque (N m): " + ", ".join("%s %.1f" % (j, t) for j, t in zip(JOINTS, gravity_torque(POSE))))
    print("analytic minimum joint gain kp_min = %.1f N m/rad" % kmin)
    if a.kp is not None:
        if a.kp <= 0:
            print("REJECTED: kp must be > 0")
            return 2
        r = simulate(a.kp, a.delay_ms, a.push)
        r.pop("trace")
        print(json.dumps(r, indent=1))
        return 0 if holds(r) else 1
    kps = [float(x) for x in a.gains.split(",") if x.strip()]
    if not kps or min(kps) <= 0:
        print("REJECTED: gains must be positive")
        return 2
    res = sweep(kps, a.delay_ms, a.push)
    print("%7s %24s %10s %22s  %s" % ("kp", "sag deg (a/k/h)", "peak err", "peak tau N m", "result"))
    for r in res:
        verdict = "FELL" if r["fell"] else ("TIPPED@%.2fs" % r["tipped_at"] if r["tipped_at"] is not None else ("holds" if holds(r) else "sags >5deg"))
        print("%7.0f %24s %10.2f %22s  %s" % (r["kp"], r["sag_deg"], max(r["peak_err_deg"]), r["peak_tau"], verdict))
    good = [r["kp"] for r in res if holds(r)]
    pick = good[0] if good else None
    print("lowest swept gain that holds within 5 deg: %s" % pick)
    if pick:
        print("largest delay (ms) that survives a 0.3 rad/s push at kp %.0f: %s" % (pick, max_delay(pick)))
    traces = []
    for kp in (kmin * 0.8, 150.0, 200.0, 300.0):
        traces.append((kp, simulate(kp, a.delay_ms, 0.4, 2.5, record=True)["trace"]))
    if a.png:
        os.makedirs(os.path.dirname(a.png) or ".", exist_ok=True)
        render(a.png, res, traces, kp_min=kmin)
        print("wrote " + a.png)
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"kp_min": kmin, "sweep": [{k: v for k, v in r.items() if k != "trace"} for r in res]}, f, indent=1)
        print("wrote " + a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
