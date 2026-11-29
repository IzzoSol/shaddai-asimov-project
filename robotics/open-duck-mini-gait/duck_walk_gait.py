#!/usr/bin/env python3
"""Small-biped walking gait for an Open-Duck-Mini-sized robot (stdlib only, CPU, SIM ONLY).

Original code. Plans a walk for a ~0.4 m biped and checks it before anything is
rendered or simulated:
  1. per-leg analytic IK for a simplified 5-DoF leg (hip yaw, hip roll, hip pitch,
     knee, ankle pitch) with FK; every planned sample goes through an FK round trip.
     The ankle pitch keeps the sole level in the sagittal plane; there is no ankle
     roll joint, so the sole rolls with the hip roll (reported and limited).
  2. footstep planner: walk in place, forward/backward, turn, or a mix
     (mid-frame advance + yaw per step, closing step at the end, foot-collision check)
  3. LIPM (cart-table) CoM pattern from a ZMP reference by preview control with
     integral action (Riccati by iteration), rolled out on x and y at 100 Hz
  4. swing trajectories: cycloid horizontal + yaw blend, raised-cosine lift
  5. expressive head/antenna track synced to the gait phase: head yaw looks into
     the turn, neck bobs once per step, antennae wiggle once per stride and flick
     after each touchdown of their side's foot
  6. fail-closed checks: reach, leg and head joint limits, joint speeds, sole roll,
     foot collision, and the planned ZMP inside the stance foot (single support) or
     the two-foot hull (double support). Violations are listed and fail the plan;
     nothing is clamped.
  7. PNG preview (top-down footprints/CoM/ZMP, lateral trace, joint traces) and an
     optional JSON timeline.

ALL dimensions, masses, joint ranges and speed limits below are APPROXIMATE guesses
for a robot of this size, not measured or official values. Kinematics + LIPM only.
Nothing here runs on hardware or sends anything to a robot.

  python3 duck_walk_gait.py                      # forward walk + PNG
  python3 duck_walk_gait.py --mode inplace
  python3 duck_walk_gait.py --mode turn --json turn.json
  python3 duck_walk_gait.py --step-len 0.03 --turn-deg 10 --steps 8
  python3 duck_walk_gait.py --self-test
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib

# --- APPROXIMATE Open-Duck-Mini-scale parameters (guesses, not measured) ---
G = 9.81
THIGH, SHIN = 0.085, 0.085   # m, hip-pitch->knee, knee->ankle
ANKLE_H = 0.030              # m, ankle axis above the sole
HIP_Y = 0.050                # m, hip joints either side of the pelvis centre
HIP_Z = 0.180                # m, hip axis height above flat ground (crouched walk)
COM_H = 0.200                # m, constant CoM height for the LIPM
FOOT_L, FOOT_W = 0.090, 0.045  # m, sole size; ankle assumed above the sole centre
WIDTH = 2 * HIP_Y            # m, nominal foot spacing (centre to centre)
MAX_STEP = 0.06              # m, mid-frame advance per step (|forward/back|)
MAX_TURN = math.radians(20)  # rad, yaw per step
MIN_GAP = 0.004              # m, swing sole must stay this far outside the stance sole
SOLE_ROLL_MAX = math.radians(15)  # rad, stance sole roll we accept on flat ground
DT = 0.01                    # s, 100 Hz
LEG_J = ("hip_yaw", "hip_roll", "hip_pitch", "knee", "ankle")
LIM = {"hip_yaw": (-0.6, 0.6), "hip_roll": (-0.45, 0.45), "hip_pitch": (-1.3, 1.3),
       "knee": (0.05, 2.2), "ankle": (-1.3, 1.3)}          # rad
HEAD_J = ("neck_pitch", "head_yaw", "antenna_l", "antenna_r")
HEAD_LIM = {"neck_pitch": (-0.6, 0.6), "head_yaw": (-1.2, 1.2),
            "antenna_l": (-1.0, 1.0), "antenna_r": (-1.0, 1.0)}  # rad
QD_MAX = 10.0                # rad/s, assumed hobby-servo speed limit (all joints)
OTHER = {"L": "R", "R": "L"}
SGN = {"L": 1, "R": -1}

MODES = {"forward": dict(step_len=0.04, turn_deg=0.0), "inplace": dict(step_len=0.0, turn_deg=0.0),
         "turn": dict(step_len=0.0, turn_deg=15.0), "arc": dict(step_len=0.03, turn_deg=10.0)}


class IKError(ValueError):
    pass


def rot(x, y, a):
    c, s = math.cos(a), math.sin(a)
    return (c * x - s * y, s * x + c * y)


# ---------------- leg kinematics (hip frame: x fwd, y left, z up) ----------------
def fk(q):
    """Ankle position in the hip frame and sole pitch for q = (yaw, roll, pitch, knee, ankle)."""
    yw, r, p, k, a = q
    sx = THIGH * math.sin(p) + SHIN * math.sin(p - k)
    sz = -THIGH * math.cos(p) - SHIN * math.cos(p - k)
    x1, y1, z1 = sx, -sz * math.sin(r), sz * math.cos(r)
    x, y = rot(x1, y1, yw)
    return (x, y, z1), p - k + a


def ik(pos, yaw, check_limits=True):
    """Ankle target (hip frame) + sole yaw relative to the pelvis -> joint angles (knee forward)."""
    x, y, z = pos
    x1, y1 = rot(x, y, -yaw)
    if z > -1e-6:
        raise IKError("workspace: ankle not below the hip")
    r = math.atan2(y1, -z)
    L = math.hypot(y1, z)
    D = (x1 * x1 + L * L - THIGH ** 2 - SHIN ** 2) / (2 * THIGH * SHIN)
    if D > 1.0:
        raise IKError(f"workspace: ankle out of reach ({math.hypot(x1, L) * 1000:.1f} mm > {(THIGH + SHIN) * 1000:.0f} mm)")
    if D < -1.0:
        raise IKError("workspace: ankle too close to the hip")
    k = math.acos(D)
    p = math.atan2(x1, L) + math.atan2(SHIN * math.sin(k), THIGH + SHIN * math.cos(k))
    q = (yaw, r, p, k, k - p)
    if check_limits:
        for n, v in zip(LEG_J, q):
            lo, hi = LIM[n]
            if not lo <= v <= hi:
                raise IKError(f"joint limit: {n} {math.degrees(v):.1f} deg outside [{math.degrees(lo):.0f}, {math.degrees(hi):.0f}]")
    return q


# ---------------- footsteps ----------------
def foot_at(mid, side, width=WIDTH):
    ox, oy = rot(0.0, SGN[side] * width / 2, mid[2])
    return (mid[0] + ox, mid[1] + oy, mid[2])


def plan_footsteps(n_steps, step_len, turn, width=WIDTH, first=None):
    """Returns [(swing_side, from_pose, to_pose)], poses (x, y, yaw). Fail-closed on bad commands."""
    if not 1 <= n_steps <= 200:
        raise ValueError("steps must be 1..200")
    if abs(step_len) > MAX_STEP + 1e-12:
        raise ValueError(f"step length {step_len:.3f} m exceeds {MAX_STEP} m")
    if abs(turn) > MAX_TURN + 1e-12:
        raise ValueError(f"turn {math.degrees(turn):.1f} deg/step exceeds {math.degrees(MAX_TURN):.0f}")
    if not 0.07 <= width <= 0.14:
        raise ValueError("foot width outside 0.07..0.14 m")
    side = first or ("R" if turn < 0 else "L")   # step with the foot on the turning side first
    mid = (0.0, 0.0, 0.0)
    feet = {s: foot_at(mid, s, width) for s in "LR"}
    steps = []
    for _ in range(n_steps):
        dx, dy = rot(step_len, 0.0, mid[2] + turn / 2)
        mid = (mid[0] + dx, mid[1] + dy, mid[2] + turn)
        tgt = foot_at(mid, side, width)
        steps.append((side, feet[side], tgt))
        feet[side] = tgt
        side = OTHER[side]
    tgt = foot_at(mid, side, width)
    if max(abs(a - b) for a, b in zip(tgt, feet[side])) > 1e-9:
        steps.append((side, feet[side], tgt))    # closing step
    return steps


def corners(f):
    out = []
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        ox, oy = rot(sx * FOOT_L / 2, sy * FOOT_W / 2, f[2])
        out.append((f[0] + ox, f[1] + oy))
    return out


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]   # counter-clockwise


def slack(poly, p):
    """Signed distance from p to the boundary of CCW convex poly (positive inside)."""
    best = float("inf")
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
        ex, ey = bx - ax, by - ay
        best = min(best, (ex * (p[1] - ay) - ey * (p[0] - ax)) / math.hypot(ex, ey))
    return best


# ---------------- LIPM preview control ----------------
def preview_gains(zc=COM_H, dt=DT, horizon=0.8, Qe=1.0, R=1e-6, iters=20000, tol=1e-12):
    A = [[1, dt, dt * dt / 2], [0, 1, dt], [0, 0, 1]]
    B = [dt ** 3 / 6, dt * dt / 2, dt]
    C = [1, 0, -zc / G]
    CA = [sum(C[i] * A[i][j] for i in range(3)) for j in range(3)]
    At = [[1] + CA] + [[0] + A[i] for i in range(3)]
    Bt = [sum(C[i] * B[i] for i in range(3))] + B
    P = [[Qe if i == j == 0 else 0.0 for j in range(4)] for i in range(4)]
    for _ in range(iters):
        PB = [sum(P[i][j] * Bt[j] for j in range(4)) for i in range(4)]
        s = R + sum(Bt[i] * PB[i] for i in range(4))
        v = [sum(PB[i] * At[i][j] for i in range(4)) for j in range(4)]
        PA = [[sum(P[i][m] * At[m][j] for m in range(4)) for j in range(4)] for i in range(4)]
        Pn = [[(Qe if i == j == 0 else 0.0) + sum(At[m][i] * PA[m][j] for m in range(4)) - v[i] * v[j] / s
               for j in range(4)] for i in range(4)]
        d = max(abs(Pn[i][j] - P[i][j]) for i in range(4) for j in range(4))
        P = Pn
        if d < tol * max(1.0, abs(P[0][0])):
            break
    PB = [sum(P[i][j] * Bt[j] for j in range(4)) for i in range(4)]
    s = R + sum(Bt[i] * PB[i] for i in range(4))
    K = [sum(PB[i] * At[i][j] for i in range(4)) / s for j in range(4)]
    Ac = [[At[i][j] - Bt[i] * K[j] for j in range(4)] for i in range(4)]
    X = [-sum(Ac[m][i] * P[m][0] for m in range(4)) for i in range(4)]
    Gd = [-K[0]]
    for _ in range(1, max(1, int(round(horizon / dt)))):
        Gd.append(sum(Bt[i] * X[i] for i in range(4)) / s)
        X = [sum(Ac[m][i] * X[m] for m in range(4)) for i in range(4)]
    return {"A": A, "B": B, "C": C, "Gi": K[0], "Gx": K[1:], "Gd": Gd}


def rollout(pref, g, x0):
    A, B, C, Gi, Gx, Gd = g["A"], g["B"], g["C"], g["Gi"], g["Gx"], g["Gd"]
    x, es, n, out = [x0, 0.0, 0.0], 0.0, len(pref), []
    for k in range(n):
        p = sum(C[i] * x[i] for i in range(3))
        out.append((x[0], x[1], p))
        es += p - pref[k]
        u = -Gi * es - sum(Gx[i] * x[i] for i in range(3)) - sum(Gd[j] * pref[min(k + 1 + j, n - 1)] for j in range(len(Gd)))
        x = [sum(A[i][j] * x[j] for j in range(3)) + B[i] * u for i in range(3)]
    return out


# ---------------- planner ----------------
def schedule(steps, t_ss, t_ds, clearance, t_start=0.5, t_end=0.8):
    feet = {s: foot_at((0, 0, 0), s) for s in "LR"}
    mid = lambda: ((feet["L"][0] + feet["R"][0]) / 2, (feet["L"][1] + feet["R"][1]) / 2)
    ticks, z = [], mid()
    def emit(dur, zfrom, zto, i, swing=None, kind="ds", u0=0.0, u1=0.0, td=None):
        n = max(1, int(round(dur / DT)))
        for j in range(n):
            tau = j / n
            f = dict(feet)
            lift = {"L": 0.0, "R": 0.0}
            if swing:
                side, a, b = swing
                s = tau - math.sin(2 * math.pi * tau) / (2 * math.pi)
                f[side] = tuple(a[m] + (b[m] - a[m]) * s for m in range(3))
                lift[side] = clearance * (1 - math.cos(2 * math.pi * tau)) / 2
            ticks.append({"zref": (zfrom[0] + (zto[0] - zfrom[0]) * tau, zfrom[1] + (zto[1] - zfrom[1]) * tau),
                          "feet": f, "lift": lift, "kind": kind, "step": i, "u": u0 + (u1 - u0) * tau,
                          "stance": [s for s in "LR" if not (swing and s == swing[0])],
                          "td": td if j == 0 else None})
    emit(t_start, z, z, -1)
    u_ds = t_ds / (t_ds + t_ss)
    td = None
    for i, (side, a, b) in enumerate(steps):
        st = feet[OTHER[side]][:2]
        emit(t_ds, z, st, i, kind="ds", u0=0.0, u1=u_ds, td=td)
        emit(t_ss, st, st, i, swing=(side, a, b), kind="ss", u0=u_ds, u1=1.0)
        feet[side] = b
        z, td = st, side
    m = mid()
    emit(t_ds, z, m, len(steps), td=td)
    emit(t_end, m, m, len(steps))
    return ticks


def plan(n_steps=8, step_len=0.04, turn=0.0, t_ss=0.30, t_ds=0.10, clearance=0.025, horizon=0.8, width=WIDTH):
    if not (0.1 <= t_ss <= 2.0 and 0.02 <= t_ds <= 1.0):
        raise ValueError("timing outside t_ss 0.1..2 s / t_ds 0.02..1 s")
    if not 0.0 <= clearance <= 0.06:
        raise ValueError("clearance outside 0..0.06 m")
    steps = plan_footsteps(n_steps, step_len, turn, width)
    ticks = schedule(steps, t_ss, t_ds, clearance)
    g = preview_gains(horizon=horizon)
    rx = rollout([t["zref"][0] for t in ticks], g, 0.0)
    ry = rollout([t["zref"][1] for t in ticks], g, 0.0)
    fails, rows = [], []
    def fail(k, msg):
        if len(fails) < 2000: fails.append((round(k * DT, 2), msg))
    theta = [(t["feet"]["L"][2] + t["feet"]["R"][2]) / 2 for t in ticks]
    n = len(ticks)
    lead = int(round(0.5 / DT))
    walk_on = [t["step"] >= 0 and t["step"] < len(steps) for t in ticks]
    k_on = walk_on.index(True) if any(walk_on) else 0
    k_off = n - 1 - walk_on[::-1].index(True) if any(walk_on) else 0
    ramp = 0.3 / DT
    last_td = {"L": None, "R": None}
    max_rt = max_zerr = peak_qd = peak_hqd = max_roll = 0.0
    min_ss = min_ds = float("inf")
    prev_q = prev_h = None
    for k, t in enumerate(ticks):
        cx, cy = rx[k][0], ry[k][0]
        zmp = (rx[k][2], ry[k][2])
        max_zerr = max(max_zerr, math.dist(zmp, t["zref"]))
        if t["kind"] == "ss":
            sl = slack(hull(corners(t["feet"][t["stance"][0]])), zmp); min_ss = min(min_ss, sl)
            sw, sf = OTHER[t["stance"][0]], t["feet"][t["stance"][0]]
            gap = min(SGN[sw] * rot(px - sf[0], py - sf[1], -sf[2])[1] for px, py in corners(t["feet"][sw])) - FOOT_W / 2
            if gap < MIN_GAP: fail(k, f"foot collision: swing sole {gap * 1000:.1f} mm from stance sole")
        else:
            sl = slack(hull(corners(t["feet"]["L"]) + corners(t["feet"]["R"])), zmp); min_ds = min(min_ds, sl)
        if sl < 0: fail(k, f"ZMP {-sl * 1000:.1f} mm outside support ({t['kind']})")
        th = theta[k]
        q = {}
        for s in "LR":
            hx, hy = rot(0.0, SGN[s] * HIP_Y, th)
            f = t["feet"][s]
            d = rot(f[0] - (cx + hx), f[1] - (cy + hy), -th)
            target = (d[0], d[1], t["lift"][s] + ANKLE_H - HIP_Z)
            try:
                qs = ik(target, f[2] - th)
            except IKError as e:
                fail(k, f"{s}: {e}"); q[s] = None; continue
            (fx, fy, fz), pitch = fk(qs)
            max_rt = max(max_rt, math.dist((fx, fy, fz), target), abs(pitch))
            if s in t["stance"]:
                max_roll = max(max_roll, abs(qs[1]))
                if abs(qs[1]) > SOLE_ROLL_MAX: fail(k, f"{s}: stance sole roll {math.degrees(qs[1]):.1f} deg")
            q[s] = qs
        # expressive head / antenna track
        amp = min(1.0, max(0.0, (k - k_on) / ramp), max(0.0, (k_off - k) / ramp)) if any(walk_on) else 0.0
        amp = 0.5 - 0.5 * math.cos(math.pi * amp)
        if t["td"]: last_td[t["td"]] = k
        stp = max(0, min(t["step"], len(steps) - 1))
        phi = ((stp % 2) + t["u"]) / 2 if walk_on[k] else 0.0
        def flick(side):
            if last_td[side] is None: return 0.0
            sg = (k - last_td[side]) * DT / 0.12
            return 0.3 * sg * math.exp(1 - sg)
        w = 0.25 * amp * math.sin(2 * math.pi * phi)
        h = (0.10 + 0.06 * amp * math.sin(2 * math.pi * t["u"]) if walk_on[k] else 0.10,
             1.5 * (theta[min(k + lead, n - 1)] - th), w + flick("L"), -w + flick("R"))
        for nm, v in zip(HEAD_J, h):
            lo, hi = HEAD_LIM[nm]
            if not lo <= v <= hi: fail(k, f"head joint limit: {nm} {math.degrees(v):.1f} deg")
        if prev_h:
            v = max(abs(a - b) / DT for a, b in zip(h, prev_h)); peak_hqd = max(peak_hqd, v)
            if v > QD_MAX: fail(k, f"head joint speed {v:.1f} rad/s > {QD_MAX}")
        if prev_q and all(q.values()) and all(prev_q.values()):
            v = max(abs(a - b) / DT for s in "LR" for a, b in zip(q[s], prev_q[s])); peak_qd = max(peak_qd, v)
            if v > QD_MAX: fail(k, f"leg joint speed {v:.1f} rad/s > {QD_MAX}")
        prev_q, prev_h = q, h
        rows.append({"t": round(k * DT, 3), "com": (cx, cy), "zmp": zmp, "zref": t["zref"], "yaw": th,
                     "feet": t["feet"], "lift": t["lift"], "stance": t["stance"], "kind": t["kind"],
                     "q": q, "head": h, "phase": phi, "td": t["td"]})
    fm = ((steps[-1][2][0] + ticks[-1]["feet"][OTHER[steps[-1][0]]][0]) / 2,
          (steps[-1][2][1] + ticks[-1]["feet"][OTHER[steps[-1][0]]][1]) / 2)
    return {"ok": not fails, "fails": fails, "rows": rows, "steps": steps, "ticks": n,
            "params": {"steps": n_steps, "step_len_m": step_len, "turn_rad": turn, "t_ss_s": t_ss, "t_ds_s": t_ds,
                       "clearance_m": clearance, "preview_horizon_s": horizon, "width_m": width, "com_h_m": COM_H},
            "n_footsteps": len(steps), "duration_s": round(n * DT, 2), "max_zmp_track_err_m": max_zerr,
            "min_ss_slack_m": min_ss, "min_ds_slack_m": min_ds, "fk_roundtrip_max_err": max_rt,
            "peak_leg_qd_rad_s": peak_qd, "peak_head_qd_rad_s": peak_hqd, "max_stance_roll_rad": max_roll,
            "final_yaw_rad": theta[-1], "final_com_to_mid_m": math.dist((rx[-1][0], ry[-1][0]), fm)}


# ---------------- PNG preview (minimal stdlib writer) ----------------
def write_png(path, res, W=800, H=600):
    img = bytearray(b"\x1b\x1f\x26" * (W * H))
    def px(x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H: img[(y * W + x) * 3:(y * W + x) * 3 + 3] = c
    def line(x0, y0, x1, y1, c, w=1):
        m = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(m + 1):
            t = i / m
            for d in range(-(w // 2), w // 2 + 1):
                px(x0 + (x1 - x0) * t + d, y0 + (y1 - y0) * t, c); px(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + d, c)
    def box(x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1): px(x, y, c)
    rows = res["rows"]
    col = {"L": b"\x5a\x9b\xe0", "R": b"\xf0\x8a\x24"}
    poses = [foot_at((0, 0, 0), s) for s in "LR"] + [s[2] for s in res["steps"]]
    xs = [p[0] for p in poses] + [r["com"][0] for r in rows]
    ys = [p[1] for p in poses] + [r["com"][1] for r in rows]
    x_lo, x_hi, y_lo, y_hi = min(xs) - 0.08, max(xs) + 0.08, min(ys) - 0.06, max(ys) + 0.06
    S = min((W - 40) / (x_hi - x_lo), 220 / (y_hi - y_lo))
    T = lambda x, y: (20 + (x - x_lo) * S, 235 - (y - y_lo) * S)
    sides = ["L", "R"] + [s[0] for s in res["steps"]]
    for side, p in zip(sides, poses):
        c = corners(p)
        for i in range(4):
            a, b = T(*c[i]), T(*c[(i + 1) % 4]); line(a[0], a[1], b[0], b[1], col[side])
    for key, c, w in (("zmp", b"\xf0\xd0\x40", 1), ("com", b"\xf2\xf2\xf2", 2)):
        for k in range(len(rows) - 1):
            a, b = T(*rows[k][key]), T(*rows[k + 1][key]); line(a[0], a[1], b[0], b[1], c, w)
    tt = lambda k: 20 + (W - 40) * k / (len(rows) - 1)
    # lateral trace (body frame): ZMP ref grey, ZMP yellow, CoM white; support bars
    def lat(r, key):
        return rot(r[key][0], r[key][1], -r["yaw"])[1]
    y0, y1 = 255, 345
    yy = lambda v: (y0 + y1) / 2 - v / 0.08 * (y1 - y0) / 2
    line(20, yy(0), W - 20, yy(0), b"\x33\x38\x40")
    for k, r in enumerate(rows[:-1]):
        for s, gy in (("L", 350), ("R", 358)):
            if s in r["stance"]: box(tt(k), gy, tt(k + 1), gy + 5, col[s])
    for key, c, w in (("zref", b"\x70\x70\x70", 1), ("zmp", b"\xf0\xd0\x40", 1), ("com", b"\xf2\xf2\xf2", 2)):
        for k in range(len(rows) - 1):
            line(tt(k), yy(lat(rows[k], key)), tt(k + 1), yy(lat(rows[k + 1], key)), c, w)
    # left-leg joints: yaw purple, roll green, pitch blue, knee orange, ankle red
    y0, y1 = 375, 500
    yy = lambda v: y1 - (v + 1.0) / 2.6 * (y1 - y0)   # -1.0..1.6 rad
    line(20, yy(0), W - 20, yy(0), b"\x33\x38\x40")
    for j, c in enumerate((b"\xc0\x80\xf0", b"\x4c\xb8\x7a", b"\x5a\x9b\xe0", b"\xf0\x8a\x24", b"\xd0\x60\x70")):
        for k in range(len(rows) - 1):
            a, b = rows[k]["q"].get("L"), rows[k + 1]["q"].get("L")
            if a and b: line(tt(k), yy(a[j]), tt(k + 1), yy(b[j]), c, 2 if j in (2, 3) else 1)
    # head / antenna track: neck pitch white, head yaw purple, antenna L blue, antenna R orange
    y0, y1 = 515, 590
    yy = lambda v: (y0 + y1) / 2 - v / 0.45 * (y1 - y0) / 2
    line(20, yy(0), W - 20, yy(0), b"\x33\x38\x40")
    for j, c in enumerate((b"\xf2\xf2\xf2", b"\xc0\x80\xf0", b"\x5a\x9b\xe0", b"\xf0\x8a\x24")):
        for k in range(len(rows) - 1):
            line(tt(k), yy(rows[k]["head"][j]), tt(k + 1), yy(rows[k + 1]["head"][j]), c)
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------- self-test ----------------
def self_test():
    n = 0
    def ok(cond, msg):
        nonlocal n
        if not cond:
            print("FAIL:", msg); sys.exit(1)
        n += 1; print(" ok", msg)
    # 1. IK -> FK over a grid of ankle targets and sole yaws
    worst = 0.0
    for x in (-0.05, 0.0, 0.04):
        for y in (-0.03, 0.0, 0.03):
            for z in (-0.15, -0.12, -0.09):
                for yw in (-0.4, 0.0, 0.3):
                    q = ik((x, y, z), yw, check_limits=False)
                    p, pitch = fk(q)
                    worst = max(worst, math.dist(p, (x, y, z)), abs(pitch))
    ok(worst < 1e-12, f"IK->FK round trip on 81 targets, err {worst:.1e}")
    # 2. FK -> IK joint round trip
    worst = 0.0
    for yw in (-0.5, 0.2):
        for r in (-0.3, 0.0, 0.25):
            for p in (-0.4, 0.3, 0.9):
                for k in (0.3, 1.0, 1.8):
                    q = (yw, r, p, k, k - p)
                    worst = max(worst, max(abs(a - b) for a, b in zip(ik(fk(q)[0], yw, False), q)))
    ok(worst < 1e-9, f"FK->IK joint round trip, err {worst:.1e} rad")
    # 3/4. reach and joint limits fail closed
    try: ik((0.0, 0.0, -0.20), 0.0); ok(False, "reach")
    except IKError as e: ok("reach" in str(e), "unreachable ankle rejected")
    try: ik((0.0, 0.0, -0.14), 0.9); ok(False, "limit")
    except IKError as e: ok("hip_yaw" in str(e), "hip yaw beyond limit rejected")
    # 5. footstep planner geometry
    s = plan_footsteps(6, 0.04, 0.0)
    ok(len(s) == 7 and abs(s[-1][2][0] - 0.24) < 1e-12 and abs(s[-2][2][0] - 0.24) < 1e-12, "forward plan: 6 steps + closing, feet end side by side at 0.24 m")
    s = plan_footsteps(6, 0.0, math.radians(15))
    ok(s[0][0] == "L" and abs(s[-1][2][2] - math.radians(90)) < 1e-12, "turn plan: left foot first, ends at 90 deg")
    try: plan_footsteps(4, 0.09, 0.0); ok(False, "stride")
    except ValueError: ok(True, "too-long step rejected")
    # 6. preview control tracks a ZMP step
    g = preview_gains()
    out = rollout([0.0] * 50 + [0.05] * 200, g, 0.0)
    ok(abs(out[-1][0] - 0.05) < 1e-4 and max(abs(o[2] - r) for o, r in zip(out[100:], [0.05] * 150)) < 1e-3,
       f"preview control settles on a 50 mm ZMP step (CoM {out[-1][0] * 1000:.2f} mm)")
    # 7-9. default modes pass
    for mode in ("forward", "inplace", "turn"):
        m = MODES[mode]
        r = plan(step_len=m["step_len"], turn=math.radians(m["turn_deg"]))
        ok(r["ok"], f"{mode}: {r['ticks']} ticks, min SS slack {r['min_ss_slack_m'] * 1000:.1f} mm, 0 violations"
           if r["ok"] else f"{mode}: {r['fails'][:3]}")
    ok(abs(r["final_yaw_rad"] - math.radians(120)) < 1e-9, "turn: pelvis yaw ends at 8 x 15 = 120 deg")
    # 10. stance sole does not slide; sole pitch stays level
    r = plan(step_len=0.03, turn=math.radians(10))
    slide = max(math.dist(a["feet"][s][:2], b["feet"][s][:2]) for a, b in zip(r["rows"], r["rows"][1:])
                for s in "LR" if s in a["stance"] and s in b["stance"])
    ok(r["ok"] and slide < 1e-12, "arc walk passes, stance feet never slide")
    # 11. antenna flick follows each touchdown of its side
    good = True
    for k, row in enumerate(r["rows"]):
        if row["td"]:
            j = 2 if row["td"] == "L" else 3
            win = [rr["head"][j] for rr in r["rows"][k:k + 30]]
            peak = max(range(len(win)), key=lambda i: win[i])
            good &= 5 <= peak <= 20
    ok(good, "antenna flick peaks 0.05-0.20 s after its foot touches down")
    # 12. failures are caught: short preview horizon, fast stepping
    r = plan(horizon=0.05)
    ok(not r["ok"] and any("ZMP" in f[1] for f in r["fails"]), f"0.05 s preview horizon caught ({len(r['fails'])} violations)")
    r = plan(step_len=0.06, t_ss=0.12, t_ds=0.03)
    ok(not r["ok"] and any("speed" in f[1] for f in r["fails"]), f"too-fast 0.06 m steps at 0.12 s caught ({len(r['fails'])} violations)")
    print(f"self-test passed: {n}/{n}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=sorted(MODES), default="forward")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--step-len", type=float, default=None, help="m, mid-frame advance per step")
    ap.add_argument("--turn-deg", type=float, default=None, help="deg of yaw per step")
    ap.add_argument("--t-ss", type=float, default=0.30)
    ap.add_argument("--t-ds", type=float, default=0.10)
    ap.add_argument("--clearance", type=float, default=0.025)
    ap.add_argument("--horizon", type=float, default=0.8)
    ap.add_argument("--png", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "previews", "duck_walk_gait.png"))
    ap.add_argument("--json", default="")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    m = MODES[a.mode]
    sl = a.step_len if a.step_len is not None else m["step_len"]
    td = a.turn_deg if a.turn_deg is not None else m["turn_deg"]
    try:
        r = plan(a.steps, sl, math.radians(td), a.t_ss, a.t_ds, a.clearance, a.horizon)
    except ValueError as e:
        print("rejected:", e); return 2
    print("SIM ONLY - approximate Open-Duck-Mini-scale dimensions (guesses)")
    print(f"{a.mode}: {r['n_footsteps']} footsteps, {r['duration_s']} s / {r['ticks']} ticks @ {1 / DT:.0f} Hz")
    print(f"  ZMP tracking err max {r['max_zmp_track_err_m'] * 1000:.1f} mm; slack min SS {r['min_ss_slack_m'] * 1000:.1f} mm, DS {r['min_ds_slack_m'] * 1000:.1f} mm")
    print(f"  FK round trip {r['fk_roundtrip_max_err']:.1e}; peak leg {r['peak_leg_qd_rad_s']:.2f} rad/s, head {r['peak_head_qd_rad_s']:.2f} rad/s; "
          f"max stance sole roll {math.degrees(r['max_stance_roll_rad']):.1f} deg")
    print(f"  final yaw {math.degrees(r['final_yaw_rad']):.1f} deg, CoM to mid-feet {r['final_com_to_mid_m'] * 1000:.2f} mm")
    for t, msg in r["fails"][:8]:
        print(f"  FAIL t={t}: {msg}")
    print("PLAN OK" if r["ok"] else f"PLAN FAILED ({len(r['fails'])} violations)")
    if a.png:
        os.makedirs(os.path.dirname(os.path.abspath(a.png)), exist_ok=True)
        write_png(a.png, r); print("wrote", a.png)
    if a.json:
        with open(a.json, "w") as f:
            json.dump({k: v for k, v in r.items() if k != "rows"} | {"timeline": [
                {"t": x["t"], "com": x["com"], "zmp": x["zmp"], "yaw": x["yaw"], "q": x["q"], "head": dict(zip(HEAD_J, x["head"]))}
                for x in r["rows"]], "leg_joints": LEG_J}, f)
        print("wrote", a.json)
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
