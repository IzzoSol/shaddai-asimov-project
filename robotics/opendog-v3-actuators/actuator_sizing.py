#!/usr/bin/env python3
"""OpenDog-class actuator + drivetrain sizing tool (stdlib only, CPU, PLANNING TOOL / SIM ONLY).

Sizes the 12 joint actuators of a ~20 kg printable quadruped with BLDC motors on
ODrive-style field-oriented drivers and belt / cycloid reductions:
  1. leg kinematics (abduction, hip pitch, knee pitch; knee-back branch), FK/IK,
     numerical Jacobians; layout adapted from our own robotics/unitree-go2-gait
  2. per-joint torque and speed demand over one periodic trot cycle:
     tau = sum_k m_k J_k^T (a_k - g)  (point-mass leg links, exact for point masses)
         + J_foot^T F_foot            (half-sine vertical ground force in stance,
                                       impulse = m g T / 4 per leg per cycle)
     plus a static crouch case (all four feet, m g / 4 each, low body height)
  3. BLDC motor model: Kv, Kt ~ 8.27 / Kv, phase resistance, current limit,
     continuous current, speed limit at bus voltage incl. I*R drop
  4. reduction sweep: single/two-stage belt and cycloid ratios with efficiency
     (motoring: tau_m = tau_j / (N eta); back-driven: tau_m = tau_j eta / N)
  5. thermal: RMS current over the cycle vs continuous rating, copper loss
     1.5 R Iq^2, steady-state winding temperature from a thermal resistance
  6. battery energy per cycle and runtime estimate (regen off by default)
  7. fail-closed checks per candidate (peak current with headroom, speed at bus
     voltage over the whole cycle, RMS current, winding temperature); a joint
     with no passing candidate fails the run (exit 1); bad inputs exit 2
  8. CSV bill of actuators (no prices), PNG preview, optional JSON.

EVERY robot, motor and reduction number below is an APPROXIMATE GUESS for a
robot of this class, not a measured or official value, and the motor entries
are generic "example class" placeholders, not specific products. Nothing here
talks to hardware. Treat the output as a first-pass plan to check on a bench.

  python3 actuator_sizing.py                  # default sizing, CSV + PNG
  python3 actuator_sizing.py --vx 1.0 --mass 24
  python3 actuator_sizing.py --self-test
"""
import argparse
import csv
import json
import math
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
G = 9.81
# --- APPROXIMATE robot guesses (not measured) ---
ROBOT = {
    "mass_kg": 20.0,          # whole robot incl. battery
    "L1": 0.10, "L2": 0.33, "L3": 0.33,   # m: abduction offset, thigh, shin
    "m_abd_housing": 1.6,     # kg carried by the abduction joint at y = side*L1/2 (hip + knee drives)
    "m_thigh": 0.7, "m_shin": 0.35, "m_foot": 0.10,   # kg point masses: thigh mid, shin mid, foot
}
JOINTS = ("abd", "hip", "knee")
# --- generic EXAMPLE motor classes (approximate guesses, NOT product data) ---
MOTORS = {
    "example-6374-190kv": {"kv": 190, "r_ph": 0.035, "i_max": 60, "i_cont": 30, "rth_k_w": 1.5, "mass_kg": 0.92},
    "example-8308-90kv":  {"kv": 90,  "r_ph": 0.12,  "i_max": 40, "i_cont": 18, "rth_k_w": 2.0, "mass_kg": 0.62},
    "example-5065-270kv": {"kv": 270, "r_ph": 0.030, "i_max": 50, "i_cont": 25, "rth_k_w": 2.5, "mass_kg": 0.42},
}
# --- reduction families (efficiency and printed-part mass are guesses) ---
REDUCTIONS = {
    "belt-1stage": {"ratios": (3, 4, 5), "eff": 0.95, "mass_kg": 0.15},
    "belt-2stage": {"ratios": (8, 10, 12, 16, 20), "eff": 0.90, "mass_kg": 0.35},
    "cycloid": {"ratios": (10, 15, 20, 30), "eff": 0.80, "mass_kg": 0.45},
}
MOD_INDEX = 0.90      # usable fraction of bus voltage for back-EMF (guess)
T_AMB, T_MAX = 30.0, 90.0  # deg C
DRIVER_EFF = 0.95     # driver electrical efficiency (guess)
OVERHEAD_W = 40.0     # compute, sensors, idle drivers (guess)


# ---------------- leg kinematics (hip frame: x fwd, y left, z up) ----------------
def rot_x(p, a):
    x, y, z = p
    return (x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a))


def points(q, side, R=ROBOT):
    """Hip-frame positions of (abd housing, thigh mid, knee, shin mid, foot)."""
    a, t, c = q
    y0 = side * R["L1"]
    knee = (-R["L2"] * math.sin(t), y0, -R["L2"] * math.cos(t))
    foot = (knee[0] - R["L3"] * math.sin(t + c), y0, knee[2] - R["L3"] * math.cos(t + c))
    mid = lambda u, v: tuple((i + j) / 2 for i, j in zip(u, v))
    raw = ((0.0, y0 / 2, 0.0), mid((0, y0, 0), knee), knee, mid(knee, foot), foot)
    return [rot_x(p, a) for p in raw]


def fk(q, side, R=ROBOT):
    return points(q, side, R)[4]


def ik(p, side, R=ROBOT):
    L1, L2, L3 = R["L1"], R["L2"], R["L3"]
    x, y, z = p
    r2 = y * y + z * z
    if r2 < L1 * L1 + 1e-12: raise ValueError("workspace: foot inside the abduction offset cylinder")
    L = math.sqrt(r2 - L1 * L1)
    a = math.atan2(z, y) - math.atan2(-L, side * L1)
    a = (a + math.pi) % (2 * math.pi) - math.pi
    D = (x * x + L * L - L2 * L2 - L3 * L3) / (2 * L2 * L3)
    if not -1.0 <= D <= 1.0: raise ValueError(f"workspace: foot out of reach (cos knee = {D:.3f})")
    c = -math.acos(D)
    t = math.atan2(-x, L) - math.atan2(L3 * math.sin(c), L2 + L3 * math.cos(c))
    return (a, t, c)


def jacobians(q, side, R=ROBOT, h=1e-6):
    """J[k][i] = d(point k)/d(q_i), central differences."""
    out = [[None] * 3 for _ in range(5)]
    for i in range(3):
        qp = list(q); qm = list(q); qp[i] += h; qm[i] -= h
        P, M = points(qp, side, R), points(qm, side, R)
        for k in range(5):
            out[k][i] = tuple((u - v) / (2 * h) for u, v in zip(P[k], M[k]))
    return out


def point_masses(R=ROBOT):
    return (R["m_abd_housing"], R["m_thigh"], 0.0, R["m_shin"], R["m_foot"])


def joint_torque(q, side, accs, f_foot, R=ROBOT):
    """tau_i = sum_k m_k (a_k - g).dp_k/dq_i + f_foot.dp_foot/dq_i (f_foot: force the foot applies to the ground)."""
    J = jacobians(q, side, R); ms = point_masses(R)
    tau = [0.0, 0.0, 0.0]
    for i in range(3):
        s = sum(f * d for f, d in zip(f_foot, J[4][i]))
        for k, m in enumerate(ms):
            if m:
                a = accs[k]
                s += m * (a[0] * J[k][i][0] + a[1] * J[k][i][1] + (a[2] + G) * J[k][i][2])
        tau[i] = s
    return tau


# ---------------- demand: periodic trot cycle + static crouch ----------------
def foot_path(s, vx, T, duty, h, clear, y):
    """Hip-frame foot position at cycle phase s in [0,1): stance first, then swing."""
    Tst, Tsw = duty * T, (1 - duty) * T
    S = vx * Tst
    if s < duty:
        u = s / duty
        return (S / 2 - S * u, y, -h), True, u
    u = (s - duty) / (1 - duty)
    # cubic Hermite in x: -S/2 -> +S/2, end velocities -vx (matches stance, no velocity jump)
    m0 = m1 = -vx * Tsw
    h00, h10, h01, h11 = 2*u**3 - 3*u**2 + 1, u**3 - 2*u**2 + u, -2*u**3 + 3*u**2, u**3 - u**2
    x = h00 * (-S / 2) + h10 * m0 + h01 * (S / 2) + h11 * m1
    return (x, y, -h + clear * math.sin(math.pi * u) ** 2), False, u


def demand(vx=0.6, freq=2.0, duty=0.55, height=0.45, clearance=0.08, crouch=0.30,
           dyn=1.0, n=400, R=ROBOT):
    """Torque/speed traces for one FL-type leg over one trot cycle (all legs equal by symmetry)."""
    if not 0.0 <= vx <= 2.0: raise ValueError("fail-closed: vx must be 0..2 m/s")
    if not 0.5 <= freq <= 4.0: raise ValueError("fail-closed: freq must be 0.5..4 Hz")
    if not 0.4 <= duty <= 0.8: raise ValueError("fail-closed: duty must be 0.4..0.8")
    if not 0.02 <= clearance <= 0.2: raise ValueError("fail-closed: clearance must be 0.02..0.2 m")
    if not 1.0 <= dyn <= 3.0: raise ValueError("fail-closed: dynamic factor must be 1..3")
    reach = R["L2"] + R["L3"]
    for name, hh in (("height", height), ("crouch", crouch)):
        if not 0.25 * reach <= hh <= 0.95 * reach: raise ValueError(f"fail-closed: {name} outside 25..95% of leg reach")
    T = 1.0 / freq; dt = T / n; side = 1; y = R["L1"]
    m = R["mass_kg"]
    peak_fz = dyn * math.pi * m * G / (8 * duty)       # half-sine with impulse m g T / 4
    qs, st, fz = [], [], []
    for k in range(n):
        p, stance, u = foot_path(k / n, vx, T, duty, height, clearance, y)
        q = ik(p, side, R)
        if max(math.dist(fk(q, side, R), p), 0) > 1e-9: raise ValueError("internal: FK round trip")
        qs.append(q); st.append(stance); fz.append(peak_fz * math.sin(math.pi * u) if stance else 0.0)
    pts = [points(q, side, R) for q in qs]
    rows = []
    for k in range(n):  # periodic central differences
        qa, qb = qs[k - 1], qs[(k + 1) % n]
        qd = [(b - a) / (2 * dt) for a, b in zip(qa, qb)]
        accs = [tuple((pts[(k + 1) % n][j][i] - 2 * pts[k][j][i] + pts[k - 1][j][i]) / dt ** 2 for i in range(3)) for j in range(5)]
        tau = joint_torque(qs[k], side, accs, (0.0, 0.0, -fz[k]), R)
        rows.append({"t": k * dt, "q": qs[k], "qd": qd, "tau": tau, "stance": st[k], "fz": fz[k]})
    qc = ik((0.0, y, -crouch), side, R)
    zero = [(0.0, 0.0, 0.0)] * 5
    tau_crouch = joint_torque(qc, side, zero, (0.0, 0.0, -m * G / 4), R)
    impulse = sum(r["fz"] for r in rows) * dt
    return {"rows": rows, "T": T, "dt": dt, "tau_crouch": tau_crouch, "q_crouch": qc,
            "impulse_err": impulse - dyn * m * G * T / 4,
            "params": {"vx": vx, "freq_hz": freq, "duty": duty, "height_m": height, "clearance_m": clearance,
                       "crouch_m": crouch, "dyn_factor": dyn, "mass_kg": m, "peak_fz_n": peak_fz}}


# ---------------- motor + reduction evaluation ----------------
def kt(kv):
    return 8.27 / kv   # N m per A of Iq, ODrive-style convention (= 60/(2 pi Kv) * sqrt(3)/2)


def evaluate(trace, crouch_tau, motor, family, ratio, vbus, headroom, regen=0.0):
    """Check one motor + reduction on one joint's trace [(tau_j, omega_j)]. Returns a result dict."""
    M, Rd = MOTORS[motor], REDUCTIONS[family]
    eta, N, Kt = Rd["eff"], ratio, kt(M["kv"])
    kv_rad = M["kv"] * 2 * math.pi / 60
    fails, i2, e_elec, p_cu_sum = [], 0.0, 0.0, 0.0
    i_peak, w_margin_min = 0.0, float("inf")
    for tau_j, w_j in trace:
        motoring = tau_j * w_j >= 0
        tau_m = tau_j / (N * eta) if motoring else tau_j * eta / N
        w_m = w_j * N
        i = abs(tau_m) / Kt
        i_peak = max(i_peak, i); i2 += i * i
        w_avail = kv_rad * (MOD_INDEX * vbus - i * M["r_ph"])
        w_margin_min = min(w_margin_min, w_avail - abs(w_m))
        p_cu = 1.5 * M["r_ph"] * i * i; p_cu_sum += p_cu
        p = tau_m * w_m + p_cu
        e_elec += p / DRIVER_EFF if p >= 0 else p * regen * DRIVER_EFF
    n = len(trace)
    i_rms = math.sqrt(i2 / n); p_cu_avg = p_cu_sum / n
    i_crouch = abs(crouch_tau) / (N * eta) / Kt
    t_wind = T_AMB + p_cu_avg * M["rth_k_w"]
    i_peak_all = max(i_peak, i_crouch)
    if i_peak_all * headroom > M["i_max"]:
        fails.append(f"peak current {i_peak_all:.1f} A x{headroom} headroom > {M['i_max']} A limit")
    if w_margin_min < 0:
        fails.append(f"speed: short by {-w_margin_min:.0f} rad/s (motor side) at {vbus} V bus")
    if i_rms > M["i_cont"]:
        fails.append(f"RMS current {i_rms:.1f} A > {M['i_cont']} A continuous")
    if t_wind > T_MAX:
        fails.append(f"winding {t_wind:.0f} C > {T_MAX:.0f} C")
    return {"motor": motor, "reduction": family, "ratio": N, "eff": eta, "ok": not fails, "fails": fails,
            "i_peak_a": i_peak_all, "i_rms_a": i_rms, "i_crouch_a": i_crouch, "speed_margin_rad_s": w_margin_min,
            "p_cu_avg_w": p_cu_avg, "winding_c": t_wind, "e_cycle_j": e_elec / n,  # mean power (W) when / n
            "mass_kg": M["mass_kg"] + Rd["mass_kg"],
            "stall_torque_out_nm": M["i_max"] * Kt * N * eta}


def size(d, vbus=22.0, headroom=1.3, regen=0.0, capacity_ah=8.0, v_nom=22.2, usable=0.8):
    if not 12.0 <= vbus <= 60.0: raise ValueError("fail-closed: vbus must be 12..60 V")
    if not 1.0 <= headroom <= 3.0: raise ValueError("fail-closed: headroom must be 1..3")
    if not 0.0 <= regen <= 1.0: raise ValueError("fail-closed: regen must be 0..1")
    if not 0.5 <= capacity_ah <= 100: raise ValueError("fail-closed: capacity must be 0.5..100 Ah")
    out = {}
    for j, name in enumerate(JOINTS):
        trace = [(r["tau"][j], r["qd"][j]) for r in d["rows"]]
        cands = [evaluate(trace, d["tau_crouch"][j], m, f, N, vbus, headroom, regen)
                 for m in MOTORS for f in REDUCTIONS for N in REDUCTIONS[f]["ratios"]]
        ok = [c for c in cands if c["ok"]]
        best = min(ok, key=lambda c: (round(c["mass_kg"], 3), c["e_cycle_j"])) if ok else None
        out[name] = {"candidates": cands, "chosen": best,
                     "peak_tau_nm": max(max(abs(t) for t, _ in trace), abs(d["tau_crouch"][j])),
                     "rms_tau_nm": math.sqrt(sum(t * t for t, _ in trace) / len(trace)),
                     "peak_speed_rad_s": max(abs(w) for _, w in trace),
                     "crouch_tau_nm": d["tau_crouch"][j]}
    ok = all(v["chosen"] for v in out.values())
    batt = None
    if ok:
        p_act = 4 * sum(v["chosen"]["e_cycle_j"] for v in out.values())   # mean W, 4 legs
        p_tot = p_act + OVERHEAD_W
        wh = capacity_ah * v_nom * usable
        batt = {"actuator_mean_w": p_act, "overhead_w": OVERHEAD_W, "total_mean_w": p_tot,
                "usable_wh": wh, "runtime_min": 60 * wh / p_tot,
                "cost_of_transport": p_tot / (d["params"]["mass_kg"] * G * max(d["params"]["vx"], 1e-9))}
    return {"ok": ok, "joints": out, "battery": batt,
            "settings": {"vbus": vbus, "headroom": headroom, "regen": regen, "capacity_ah": capacity_ah, "v_nom": v_nom}}


def write_csv(path, s):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["# PLANNING ESTIMATE - approximate guesses, example motor classes (not products), no prices"])
        w.writerow(["joint", "qty", "motor_class_example", "reduction", "ratio", "eff_guess", "peak_joint_torque_nm",
                    "out_torque_at_i_max_nm", "peak_current_a", "rms_current_a", "winding_c_est", "speed_margin_rad_s",
                    "actuator_mass_kg_guess"])
        for j in JOINTS:
            v = s["joints"][j]; c = v["chosen"]
            if not c:
                w.writerow([j, 4, "NONE PASSES", "", "", "", f"{v['peak_tau_nm']:.1f}"] + [""] * 6); continue
            w.writerow([j, 4, c["motor"], c["reduction"], c["ratio"], c["eff"], f"{v['peak_tau_nm']:.1f}",
                        f"{c['stall_torque_out_nm']:.1f}", f"{c['i_peak_a']:.1f}", f"{c['i_rms_a']:.1f}",
                        f"{c['winding_c']:.0f}", f"{c['speed_margin_rad_s']:.0f}", f"{c['mass_kg']:.2f}"])


# ---------------- PNG preview (minimal stdlib writer, same approach as our gait tools) ----------------
def write_png(path, d, s, W=820, H=560):
    img = bytearray(b"\x1b\x1f\x26" * (W * H))
    def px(x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H: img[(y * W + x) * 3:(y * W + x) * 3 + 3] = c
    def line(x0, y0, x1, y1, c, w=1):
        m = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(m + 1):
            t = i / m
            for e in range(-(w // 2), w // 2 + 1):
                px(x0 + (x1 - x0) * t + e, y0 + (y1 - y0) * t, c); px(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + e, c)
    def box(x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1): px(x, y, c)
    col = (b"\xc0\x80\xf0", b"\x5a\x9b\xe0", b"\xf0\x8a\x24")
    rows = d["rows"]; n = len(rows)
    tt = lambda k: 20 + (W - 40) * k / (n - 1)
    for k, r in enumerate(rows[:-1]):   # stance band
        if r["stance"]: box(tt(k), 14, tt(k + 1), 18, b"\x55\x5c\x66")
    for (y0, y1, key, j_scale) in ((24, 214, "tau", None), (230, 380, "qd", None)):
        vals = [abs(r[key][j]) for r in rows for j in range(3)] + ([abs(t) for t in d["tau_crouch"]] if key == "tau" else [])
        sc = max(vals) or 1.0
        mid = (y0 + y1) / 2; yy = lambda v: mid - v / sc * (y1 - y0) / 2
        line(20, y0, 20, y1, b"\x55\x5c\x66"); line(20, mid, W - 20, mid, b"\x33\x38\x40")
        for j in range(3):
            for k in range(n - 1):
                line(tt(k), yy(rows[k][key][j]), tt(k + 1), yy(rows[k + 1][key][j]), col[j], 2)
            if key == "tau":
                line(W - 34, yy(d["tau_crouch"][j]), W - 20, yy(d["tau_crouch"][j]), col[j], 3)
    # pass/fail grid: rows = joints, columns = motor x reduction x ratio candidates
    cands = s["joints"]["abd"]["candidates"]; nc = len(cands); cw = (W - 40) / nc
    for j, name in enumerate(JOINTS):
        y = 400 + j * 50
        box(6, y, 14, y + 38, col[j])
        for i, c in enumerate(s["joints"][name]["candidates"]):
            x = 20 + i * cw
            box(x + 1, y, x + cw - 2, y + 38, b"\x4c\xb8\x7a" if c["ok"] else b"\xa0\x40\x48")
            if s["joints"][name]["chosen"] is c:
                line(x, y - 2, x + cw - 1, y - 2, b"\xf2\xf2\xf2", 2); line(x, y + 40, x + cw - 1, y + 40, b"\xf2\xf2\xf2", 2)
    for i in range(1, nc):  # family separators
        if cands[i]["motor"] != cands[i - 1]["motor"]: line(20 + i * cw - 1, 392, 20 + i * cw - 1, 550, b"\xf2\xf2\xf2")
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, dd): return struct.pack(">I", len(dd)) + t + dd + struct.pack(">I", zlib.crc32(t + dd) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------- self-test ----------------
def self_test():
    n = 0
    # 1. FK -> IK round trip over a joint grid, both sides
    worst = 0.0
    for side in (1, -1):
        for a in (-0.5, 0.0, 0.4):
            for t in (-0.6, 0.0, 0.6, 1.2):
                for c in (-2.4, -1.6, -0.9, -0.4):
                    if ROBOT["L2"] * math.cos(t) + ROBOT["L3"] * math.cos(t + c) <= 0.02: continue
                    q = ik(fk((a, t, c), side), side)
                    worst = max(worst, max(abs(x - y) for x, y in zip(q, (a, t, c))))
    assert worst < 1e-9, worst; n += 1
    # 2. foot-force torque = virtual work: tau . dq == F . dp for a small move
    q = ik((0.03, 0.1, -0.4), 1); F = (5.0, -3.0, -60.0)
    tau = joint_torque(q, 1, [(0, 0, -G)] * 5, F)          # a = -g cancels gravity -> foot force only
    dq = (1e-6, -2e-6, 1.5e-6); p0 = fk(q, 1); p1 = fk(tuple(a + b for a, b in zip(q, dq)), 1)
    assert abs(sum(t * x for t, x in zip(tau, dq)) - sum(f * (b - a) for f, a, b in zip(F, p0, p1))) < 1e-9; n += 1
    # 3. gravity torque = gradient of potential energy of the point masses
    tau = joint_torque(q, 1, [(0, 0, 0)] * 5, (0, 0, 0))
    U = lambda qq: G * sum(m * p[2] for m, p in zip(point_masses(), points(qq, 1)))
    for i in range(3):
        qp = list(q); qm = list(q); qp[i] += 1e-6; qm[i] -= 1e-6
        assert abs(tau[i] - (U(qp) - U(qm)) / 2e-6) < 1e-5, i
    n += 1
    # 4. foot straight below the hip pitch axis: hip torque from vertical force is ~0, knee is not
    q = ik((0.0, ROBOT["L1"], -0.45), 1)
    tau = joint_torque(q, 1, [(0, 0, -G)] * 5, (0, 0, -100.0))
    assert abs(tau[1]) < 1e-6 and abs(tau[2]) > 10; n += 1
    # 5. half-sine stance force carries exactly m g T / 4 per leg per cycle
    d = demand(); assert abs(d["impulse_err"]) < 1e-4 * d["params"]["mass_kg"] * G * d["T"] / 4; n += 1
    # 6. swing path continuous with stance (no position/velocity jump at lift-off/touchdown)
    T, duty = 0.5, 0.55
    e = 1e-7
    for s0 in (duty, 1.0):
        a = foot_path(s0 - e, 0.6, T, duty, 0.45, 0.08, 0.1)[0]; b = foot_path((s0 + e) % 1.0, 0.6, T, duty, 0.45, 0.08, 0.1)[0]
        assert math.dist(a, b) < 1e-6, (s0, a, b)
    n += 1
    # 7. Kt ~ 8.27 / Kv
    assert abs(kt(100) - 0.0827) < 1e-4; n += 1
    # 8. efficiency direction: motoring needs more motor current than back-driven for the same |tau|
    m1 = evaluate([(10.0, 1.0)], 0.0, "example-6374-190kv", "cycloid", 20, 22.0, 1.0)
    m2 = evaluate([(10.0, -1.0)], 0.0, "example-6374-190kv", "cycloid", 20, 22.0, 1.0)
    assert abs(m1["i_peak_a"] / m2["i_peak_a"] - 1 / 0.8 ** 2) < 1e-9; n += 1
    # 9. fail-closed: speed beyond bus-voltage limit, peak current, RMS current all caught
    r = evaluate([(0.1, 30.0)], 0.0, "example-8308-90kv", "cycloid", 30, 22.0, 1.3)
    assert not r["ok"] and any("speed" in f for f in r["fails"]); n += 1
    r = evaluate([(80.0, 0.0)], 0.0, "example-5065-270kv", "belt-1stage", 3, 22.0, 1.3)
    assert any("peak current" in f for f in r["fails"]) and any("RMS" in f for f in r["fails"]); n += 1
    # 10. default plan: every joint gets a passing actuator, battery estimate positive
    s = size(d)
    assert s["ok"] and s["battery"]["runtime_min"] > 0, [(j, s["joints"][j]["chosen"]) for j in JOINTS]; n += 1
    # 11. heavier robot never needs less knee torque
    d2 = demand(R=dict(ROBOT, mass_kg=30.0))
    assert size(d2)["joints"]["knee"]["peak_tau_nm"] > s["joints"]["knee"]["peak_tau_nm"]; n += 1
    # 12. bad inputs rejected
    for kw in ({"vx": 5.0}, {"duty": 0.2}, {"height": 0.9}, {"crouch": 0.05}):
        try: demand(**kw); assert False, kw
        except ValueError as ex: assert "fail-closed" in str(ex)
    n += 1
    print(f"SELF-TEST: {n}/{n} passed")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mass", type=float, default=ROBOT["mass_kg"])
    ap.add_argument("--vx", type=float, default=0.6)
    ap.add_argument("--freq", type=float, default=2.0)
    ap.add_argument("--duty", type=float, default=0.55)
    ap.add_argument("--height", type=float, default=0.45)
    ap.add_argument("--crouch", type=float, default=0.30)
    ap.add_argument("--clearance", type=float, default=0.08)
    ap.add_argument("--dyn", type=float, default=1.0, help="multiplier on stance ground force (bumps, jumps)")
    ap.add_argument("--vbus", type=float, default=22.0, help="sagged bus voltage for the speed check")
    ap.add_argument("--headroom", type=float, default=1.3, help="peak current x headroom must be <= current limit")
    ap.add_argument("--regen", type=float, default=0.0, help="fraction of back-driven power recovered")
    ap.add_argument("--capacity-ah", type=float, default=8.0)
    ap.add_argument("--csv", default=os.path.join(HERE, "previews", "opendog_v3_actuators.csv"))
    ap.add_argument("--png", default=os.path.join(HERE, "previews", "opendog_v3_actuators.png"))
    ap.add_argument("--json")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test: return self_test()
    if not 5.0 <= a.mass <= 60.0: print("REJECTED: fail-closed: mass must be 5..60 kg"); return 2
    try:
        d = demand(a.vx, a.freq, a.duty, a.height, a.clearance, a.crouch, a.dyn, R=dict(ROBOT, mass_kg=a.mass))
        s = size(d, a.vbus, a.headroom, a.regen, a.capacity_ah)
    except ValueError as e:
        print(f"REJECTED: {e}"); return 2
    print("PLANNING ESTIMATE ONLY - approximate guesses, example motor classes")
    print(json.dumps(d["params"], default=lambda o: round(o, 4)))
    for j in JOINTS:
        v = s["joints"][j]; c = v["chosen"]
        npass = sum(x["ok"] for x in v["candidates"])
        print(f"{j:5s} peak {v['peak_tau_nm']:5.1f} N m (crouch {abs(v['crouch_tau_nm']):4.1f}), rms {v['rms_tau_nm']:5.1f} N m, "
              f"peak {v['peak_speed_rad_s']:4.1f} rad/s, {npass}/{len(v['candidates'])} candidates pass")
        if c:
            print(f"      -> {c['motor']} + {c['reduction']} {c['ratio']}:1  Ipk {c['i_peak_a']:.1f} A, Irms {c['i_rms_a']:.1f} A, "
                  f"winding ~{c['winding_c']:.0f} C, speed margin {c['speed_margin_rad_s']:.0f} rad/s, {c['mass_kg']:.2f} kg")
        else:
            best = min(v["candidates"], key=lambda x: (len(x["fails"]), x["i_peak_a"]))
            print("      -> NONE PASSES, e.g.", best["motor"], best["reduction"], best["ratio"], best["fails"])
    if s["battery"]:
        b = s["battery"]
        print(f"battery: mean {b['total_mean_w']:.0f} W (actuators {b['actuator_mean_w']:.0f} W + {b['overhead_w']:.0f} W), "
              f"{b['usable_wh']:.0f} Wh usable -> ~{b['runtime_min']:.0f} min trotting, CoT {b['cost_of_transport']:.2f}")
    for p in (a.csv, a.png):
        if p: os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    if a.csv: write_csv(a.csv, s); print("CSV:", a.csv)
    if a.png: write_png(a.png, d, s); print("PNG:", a.png)
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"demand": {k: v for k, v in d.items() if k != "rows"}, "sizing": s}, f, default=str)
    print("RESULT:", "OK" if s["ok"] else "FAIL (a joint has no passing actuator)")
    return 0 if s["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
