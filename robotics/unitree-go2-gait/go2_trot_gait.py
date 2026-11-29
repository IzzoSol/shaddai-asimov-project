#!/usr/bin/env python3
"""Go2-sized quadruped gait generator (stdlib only, CPU, SIM ONLY).

Plans foot and joint trajectories for a small quadruped with Unitree Go2-like
proportions, kinematics only:
  1. per-leg 3-DoF analytic IK (hip abduction, thigh pitch, calf pitch,
     knee-back branch) and FK; every planned sample is checked by an
     FK round trip
  2. gait phase scheduler (trot or lateral-sequence walk) with a duty factor
  3. Raibert-style foot placement: touchdown = nominal foot under the hip at
     the predicted touchdown time + hip velocity * stance_time / 2
     (hip velocity includes the yaw-rate term, so turning works)
  4. swing trajectories: cycloid horizontal blend, raised-cosine lift
  5. walk gait: smooth body sway away from the swinging leg, and a static
     stability margin check (CoM projection inside the stance-foot polygon);
     trot: reports the CoM distance to the diagonal support line
  6. fail-closed checks: unreachable targets and joint-range or joint-speed
     violations are REPORTED and fail the plan; nothing is clamped
  7. PNG preview (top-down footfalls + body path, gait diagram, FL joint
     traces) and an optional JSON timeline.

Link lengths, hip offsets and joint limits below are APPROXIMATE Go2-scale
guesses, not measured or official values. Nothing here runs on hardware or
sends anything to a robot.

  python3 go2_trot_gait.py                         # default trot + PNG
  python3 go2_trot_gait.py --gait walk --vx 0.15
  python3 go2_trot_gait.py --vx 0.4 --wz 0.5 --json out.json
  python3 go2_trot_gait.py --self-test
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib

# --- APPROXIMATE Go2-scale parameters (guesses, not measured) ---
HIP_X, HIP_Y = 0.1934, 0.0465     # m, abduction joint offsets from body centre
L1, L2, L3 = 0.0955, 0.213, 0.213  # m, abduction offset, thigh, calf
BODY_H = 0.28                      # m, default hip height above flat ground
LIM = {"abd": (-0.84, 0.84), "thigh": (-1.5, 3.4), "calf": (-2.7, -0.85)}  # rad
QD_MAX = 30.0                      # rad/s, assumed joint speed limit
DT = 0.005                         # s, 200 Hz
LEGS = ("FL", "FR", "RL", "RR")
HIP = {"FL": (HIP_X, HIP_Y), "FR": (HIP_X, -HIP_Y), "RL": (-HIP_X, HIP_Y), "RR": (-HIP_X, -HIP_Y)}
SIDE = {"FL": 1, "FR": -1, "RL": 1, "RR": -1}
GAITS = {  # phase offsets (fraction of a cycle at which each leg's stance begins)
    "trot": {"FL": 0.0, "RR": 0.0, "FR": 0.5, "RL": 0.5},
    "walk": {"RL": 0.0, "FL": 0.25, "RR": 0.5, "FR": 0.75},
}


class IKError(ValueError):
    pass


# ---------------- leg kinematics (hip frame: x fwd, y left, z up) ----------------
def fk(q, side):
    a, t, c = q
    px = -L2 * math.sin(t) - L3 * math.sin(t + c)
    pz = -L2 * math.cos(t) - L3 * math.cos(t + c)
    y0 = side * L1
    return (px, y0 * math.cos(a) - pz * math.sin(a), y0 * math.sin(a) + pz * math.cos(a))


def ik(p, side, check_limits=True):
    x, y, z = p
    r2 = y * y + z * z
    if r2 < L1 * L1 + 1e-12:
        raise IKError("workspace: foot inside the abduction offset cylinder")
    L = math.sqrt(r2 - L1 * L1)
    a = math.atan2(z, y) - math.atan2(-L, side * L1)
    a = (a + math.pi) % (2 * math.pi) - math.pi
    D = (x * x + L * L - L2 * L2 - L3 * L3) / (2 * L2 * L3)
    if D > 1.0 or D < -1.0:
        raise IKError(f"workspace: foot out of reach (cos knee = {D:.3f})")
    c = -math.acos(D)
    t = math.atan2(-x, L) - math.atan2(L3 * math.sin(c), L2 + L3 * math.cos(c))
    q = (a, t, c)
    if check_limits:
        for name, v in zip(("abd", "thigh", "calf"), q):
            lo, hi = LIM[name]
            if not lo <= v <= hi:
                raise IKError(f"joint limit: {name} {math.degrees(v):.1f} deg outside [{math.degrees(lo):.0f}, {math.degrees(hi):.0f}]")
    return q


# ---------------- gait helpers ----------------
def leg_phase(gait, leg, t, freq, duty):
    """Return (in_stance, fraction through the current stance or swing)."""
    ph = (t * freq - GAITS[gait][leg]) % 1.0
    if ph < duty:
        return True, ph / duty
    return False, (ph - duty) / (1.0 - duty)


def swing_point(p0, p1, s, clearance):
    w = s - math.sin(2 * math.pi * s) / (2 * math.pi)  # cycloid: zero speed at both ends
    return (p0[0] + (p1[0] - p0[0]) * w, p0[1] + (p1[1] - p0[1]) * w,
            p0[2] + (p1[2] - p0[2]) * w + clearance * 0.5 * (1 - math.cos(2 * math.pi * s)))


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def cr(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def poly_margin(poly, p):
    """Signed distance from p to the polygon edge (positive = inside, CCW hull)."""
    if len(poly) < 3:
        return -float("inf")
    m = float("inf")
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        m = min(m, (ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / math.hypot(ex, ey))
    return m


def line_dist(a, b, p):
    ex, ey = b[0] - a[0], b[1] - a[1]
    return abs(ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / math.hypot(ex, ey)


def sway_offset(t, freq, duty, amp):
    """Walk only: Hann-weighted blend of -amp*hip_i, centred on each leg's swing."""
    ox = oy = 0.0
    for leg, off in GAITS["walk"].items():
        mid = off + duty + (1 - duty) / 2
        d = ((t * freq - mid + 0.5) % 1.0) - 0.5     # cycles from swing midpoint
        if abs(d) < 0.25:
            w = math.cos(2 * math.pi * d) ** 2        # partition of unity for 4 legs 0.25 apart
            ox -= amp * w * HIP[leg][0]; oy -= amp * w * (HIP[leg][1] + SIDE[leg] * L1)
    return ox, oy


# ---------------- planner ----------------
def plan(gait="trot", vx=0.4, vy=0.0, wz=0.0, freq=2.0, duty=None, clearance=0.07,
         height=BODY_H, cycles=4, ramp=0.5, sway=0.45, min_margin=0.005):
    duty = {"trot": 0.5, "walk": 0.8}[gait] if duty is None else duty
    if gait not in GAITS: raise ValueError("fail-closed: unknown gait")
    if gait == "trot" and not 0.4 <= duty <= 0.7: raise ValueError("fail-closed: trot duty must be 0.4..0.7")
    if gait == "walk" and not 0.75 <= duty <= 0.95: raise ValueError("fail-closed: walk duty must be 0.75..0.95 (one leg in swing at a time)")
    if not 0.5 <= freq <= 4.0: raise ValueError("fail-closed: freq must be 0.5..4 Hz")
    if math.hypot(vx, vy) > 1.5 or abs(wz) > 2.0: raise ValueError("fail-closed: velocity command out of range")
    if not 0.02 <= clearance <= 0.15: raise ValueError("fail-closed: clearance must be 0.02..0.15 m")
    if not 0.18 <= height <= 0.36: raise ValueError("fail-closed: height must be 0.18..0.36 m")
    if not 1 <= cycles <= 50: raise ValueError("fail-closed: cycles must be 1..50")
    T = 1.0 / freq; Tst = duty * T; Tsw = T - Tst
    n = int(round(cycles * T / DT))
    bx = by = yaw = 0.0
    def nominal(leg, x, y, th):  # foot under the thigh, body frame -> world
        hx, hy = HIP[leg][0], HIP[leg][1] + SIDE[leg] * L1
        return (x + hx * math.cos(th) - hy * math.sin(th), y + hx * math.sin(th) + hy * math.cos(th), 0.0)
    foot = {l: nominal(l, 0, 0, 0) for l in LEGS}
    sw = {}  # leg -> dict(p0, t0, t1)
    rows, fails, footfalls, q_prev = [], [], [], {}
    peak_qd, max_rt_err, min_static, max_diag = 0.0, 0.0, float("inf"), 0.0
    td_hip = {l: [] for l in LEGS}; lo_hip = {l: [] for l in LEGS}
    for k in range(n + 1):
        t = k * DT
        g = 0.5 - 0.5 * math.cos(math.pi * min(1.0, t / ramp)) if ramp > 0 else 1.0
        cvx, cvy, cwz = vx * g, vy * g, wz * g
        sx, sy = sway_offset(t, freq, duty, sway) if gait == "walk" else (0.0, 0.0)
        cx = bx + sx * math.cos(yaw) - sy * math.sin(yaw); cy = by + sx * math.sin(yaw) + sy * math.cos(yaw)
        row = {"t": round(t, 4), "body": (bx, by, yaw), "com": (cx, cy), "q": {}, "foot": {}, "stance": {}}
        stance_pts = []; touched = set()
        for leg in LEGS:
            st, frac = leg_phase(gait, leg, t, freq, duty)
            if st:
                if leg in sw:  # touchdown
                    s = sw.pop(leg); foot[leg] = s["p1"]; footfalls.append((leg, foot[leg][0], foot[leg][1], t)); touched.add(leg)
                stance_pts.append(foot[leg][:2])
            else:
                if leg not in sw:  # liftoff (or swinging at t=0)
                    t1 = t + (1.0 - frac) * Tsw
                    sw[leg] = {"p0": foot[leg], "t0": t, "t1": t1, "p1": foot[leg]}
                s = sw[leg]
                rem = max(0.0, s["t1"] - t)  # predict hip pose at touchdown with the current command
                pyaw = yaw + cwz * rem
                pvx, pvy = (cvx * math.cos(yaw) - cvy * math.sin(yaw), cvx * math.sin(yaw) + cvy * math.cos(yaw))
                nom = nominal(leg, bx + pvx * rem, by + pvy * rem, pyaw)
                hx, hy = HIP[leg][0], HIP[leg][1] + SIDE[leg] * L1
                rx, ry = hx * math.cos(pyaw) - hy * math.sin(pyaw), hx * math.sin(pyaw) + hy * math.cos(pyaw)
                vhx, vhy = pvx - cwz * ry, pvy + cwz * rx
                s["p1"] = (nom[0] + vhx * Tst / 2, nom[1] + vhy * Tst / 2, 0.0)
                u = 1.0 if s["t1"] <= s["t0"] else min(1.0, (t - s["t0"]) / (s["t1"] - s["t0"]))
                foot[leg] = swing_point(s["p0"], s["p1"], u, clearance)
            # world -> hip frame (body has no roll/pitch; CoM sway moves the body)
            dx, dy = foot[leg][0] - cx, foot[leg][1] - cy
            bxl = dx * math.cos(yaw) + dy * math.sin(yaw); byl = -dx * math.sin(yaw) + dy * math.cos(yaw)
            p = (bxl - HIP[leg][0], byl - HIP[leg][1], foot[leg][2] - height)
            row["foot"][leg] = p; row["stance"][leg] = st
            if leg in touched:
                td_hip[leg].append((t, p[0]))
            try:
                q = ik(p, SIDE[leg])
            except IKError as e:
                fails.append((round(t, 3), leg, str(e))); row["q"][leg] = None; q_prev.pop(leg, None); continue
            f = fk(q, SIDE[leg]); max_rt_err = max(max_rt_err, math.dist(f, p))
            if leg in q_prev:
                qd = max(abs(a - b) / DT for a, b in zip(q, q_prev[leg]))
                peak_qd = max(peak_qd, qd)
                if qd > QD_MAX: fails.append((round(t, 3), leg, f"joint speed {qd:.1f} rad/s > {QD_MAX}"))
            q_prev[leg] = q; row["q"][leg] = q
        for leg in LEGS:  # record hip-frame x at the last stance tick before liftoff
            st_next, _ = leg_phase(gait, leg, t + DT, freq, duty)
            if row["stance"][leg] and not st_next: lo_hip[leg].append((t, row["foot"][leg][0]))
        if gait == "walk":
            m = poly_margin(hull(stance_pts), (cx, cy)); row["static_margin"] = m
            if t > ramp: min_static = min(min_static, m)
        elif len(stance_pts) == 2:
            d = line_dist(stance_pts[0], stance_pts[1], (cx, cy)); row["diag_dist"] = d
            if t > ramp + T: max_diag = max(max_diag, d)  # steady state only
        rows.append(row)
        bx += (cvx * math.cos(yaw) - cvy * math.sin(yaw)) * DT
        by += (cvx * math.sin(yaw) + cvy * math.cos(yaw)) * DT
        yaw += cwz * DT
    static_ok = gait != "walk" or min_static >= min_margin
    if not static_ok: fails.append((None, None, f"static margin {min_static * 1000:.1f} mm < {min_margin * 1000:.0f} mm"))
    return {"ok": not fails, "fails": fails, "rows": rows, "footfalls": footfalls, "ticks": len(rows),
            "params": {"gait": gait, "vx": vx, "vy": vy, "wz": wz, "freq_hz": freq, "duty": duty,
                       "clearance_m": clearance, "height_m": height, "cycles": cycles, "stance_s": Tst, "swing_s": Tsw},
            "fk_roundtrip_max_err_m": max_rt_err, "peak_joint_speed_rad_s": peak_qd,
            "min_static_margin_m": None if gait != "walk" else min_static,
            "max_com_to_diagonal_m": None if gait != "trot" else max_diag,
            "touchdown_hip_x": td_hip, "liftoff_hip_x": lo_hip, "n_footfalls": len(footfalls)}


# ---------------- PNG preview (minimal stdlib writer) ----------------
def write_png(path, res, W=800, H=520):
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
    col = {"FL": b"\x5a\x9b\xe0", "FR": b"\x4c\xb8\x7a", "RL": b"\xe0\xb0\x40", "RR": b"\xd0\x60\x70"}
    rows = res["rows"]
    xs = [r["body"][0] for r in rows] + [f[1] for f in res["footfalls"]]
    ys = [r["body"][1] for r in rows] + [f[2] for f in res["footfalls"]]
    x_lo, x_hi, y_lo, y_hi = min(xs) - 0.3, max(xs) + 0.3, min(ys) - 0.2, max(ys) + 0.2
    S = min((W - 40) / (x_hi - x_lo), 200 / (y_hi - y_lo))
    T = lambda x, y: (20 + (x - x_lo) * S, 220 - (y - y_lo) * S)
    for k in range(len(rows) - 1):
        a, b = T(*rows[k]["com"]), T(*rows[k + 1]["com"]); line(a[0], a[1], b[0], b[1], b"\xf2\xf2\xf2", 2)
    for (leg, fx, fy, _) in res["footfalls"]:
        x, y = T(fx, fy); box(x - 3, y - 3, x + 3, y + 3, col[leg])
    # gait diagram
    gy = {"FL": 240, "FR": 252, "RL": 264, "RR": 276}
    tt = lambda k: 20 + (W - 40) * k / (len(rows) - 1)
    for k, r in enumerate(rows[:-1]):
        for leg in LEGS:
            if r["stance"][leg]: box(tt(k), gy[leg], tt(k + 1), gy[leg] + 8, col[leg])
    # FL joint traces
    y0, y1 = 300, 505
    line(20, y1, W - 20, y1, b"\x55\x5c\x66"); line(20, y0, 20, y1, b"\x55\x5c\x66")
    yy = lambda v: y1 - (v + 2.8) / 4.2 * (y1 - y0)   # -2.8..1.4 rad
    line(20, yy(0), W - 20, yy(0), b"\x33\x38\x40")
    for j, c in enumerate((b"\xc0\x80\xf0", b"\x5a\x9b\xe0", b"\xf0\x8a\x24")):
        for k in range(len(rows) - 1):
            a, b = rows[k]["q"]["FL"], rows[k + 1]["q"]["FL"]
            if a and b: line(tt(k), yy(a[j]), tt(k + 1), yy(b[j]), c, 2 if j else 1)
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------- self-test ----------------
def self_test():
    n = 0
    # 1. FK -> IK round trip over a grid of joint angles (foot below the hip), both sides
    worst = 0.0
    for side in (1, -1):
        for a in (-0.6, -0.2, 0.0, 0.3, 0.7):
            for t in (-0.8, 0.0, 0.7, 1.5, 2.5):
                for c in (-2.5, -1.8, -1.2, -0.9):
                    if L2 * math.cos(t) + L3 * math.cos(t + c) <= 0.02:
                        continue  # foot above the hip in the leg plane: outside the IK's branch
                    q = ik(fk((a, t, c), side), side, check_limits=False)
                    worst = max(worst, max(abs(x - y) for x, y in zip(q, (a, t, c))))
    assert worst < 1e-9, worst; n += 1
    # 2. stand pose: foot under the thigh at BODY_H is reachable and inside limits
    q = ik((0.0, L1, -BODY_H), 1); assert abs(q[0]) < 1e-12 and q[2] < 0; n += 1
    # 3. fail-closed IK: out of reach, inside offset cylinder, abduction past limit
    for p, side, msg in (((0.0, L1, -0.5), 1, "out of reach"), ((0.0, 0.01, -0.02), 1, "cylinder"),
                         ((0.0, 0.33, -0.12), 1, "joint limit")):
        try: ik(p, side); assert False, p
        except IKError as e: assert msg in str(e), (msg, str(e))
    n += 1
    # 4. scheduler: trot diagonal pairs share contact state; contact fraction == duty
    cnt = 0
    for k in range(1000):
        t = k / 1000 / 2.0
        s = {l: leg_phase("trot", l, t, 2.0, 0.5)[0] for l in LEGS}
        assert s["FL"] == s["RR"] and s["FR"] == s["RL"] and s["FL"] != s["FR"]; cnt += s["FL"]
    assert cnt == 500; n += 1
    # 5. walk: never more than one leg in swing
    for k in range(1000):
        assert sum(not leg_phase("walk", l, k / 1000, 1.0, 0.8)[0] for l in LEGS) <= 1
    n += 1
    # 6. swing trajectory endpoints and apex
    p = swing_point((0, 0, 0), (0.1, 0.02, 0), 0.5, 0.07)
    assert swing_point((0, 0, 0), (0.1, 0, 0), 1.0, 0.07) == (0.1, 0.0, 0.0) and abs(p[2] - 0.07) < 1e-12 and abs(p[0] - 0.05) < 1e-12; n += 1
    # 7. default trot plan: no failures, FK round trip exact
    r = plan()
    assert r["ok"], r["fails"][:3]
    assert r["fk_roundtrip_max_err_m"] < 1e-9; n += 1
    # 8. Raibert placement: in steady state, touchdown at +v*Tst/2 and liftoff at -v*Tst/2 (hip frame)
    half = 0.4 * r["params"]["stance_s"] / 2
    for leg in LEGS:
        td = [x for (t, x) in r["touchdown_hip_x"][leg] if t > 1.0]; lo = [x for (t, x) in r["liftoff_hip_x"][leg] if t > 1.0]
        assert td and lo and all(abs(x - half) < 2e-3 for x in td) and all(abs(x + half) < 3e-3 for x in lo), (leg, td, lo, half)
    n += 1
    # 9. trot: steady-state CoM offset from the diagonal support line matches the
    #    geometric prediction (feet land half a stance stride ahead of the hips)
    wy = HIP_Y + L1; pred = half * wy / math.hypot(HIP_X, wy)
    assert abs(r["max_com_to_diagonal_m"] - pred) < 1e-3, (r["max_com_to_diagonal_m"], pred); n += 1
    # 10. walk with sway: statically stable at every tick after the ramp; without sway it is not
    w = plan(gait="walk", vx=0.15, freq=0.8)
    assert w["ok"] and w["min_static_margin_m"] > 0.005, (w["fails"][:3], w["min_static_margin_m"])
    w0 = plan(gait="walk", vx=0.15, freq=0.8, sway=0.0)
    assert not w0["ok"] and w0["min_static_margin_m"] < 0.005; n += 1
    # 11. turning trot works and the body really turns
    tr = plan(vx=0.3, wz=0.6, cycles=6)
    assert tr["ok"], tr["fails"][:3]; assert tr["rows"][-1]["body"][2] > 1.0; n += 1
    # 12. fail-closed inputs
    for kw in ({"vx": 3.0}, {"duty": 0.9}, {"gait": "walk", "duty": 0.6}, {"freq": 10}, {"height": 0.5}):
        try: plan(**kw); assert False, kw
        except ValueError as e: assert "fail-closed" in str(e)
    n += 1
    # 13. a too-long stride (slow cycle, fast command) is caught as workspace/limit failures
    bad = plan(vx=1.2, freq=0.6)
    assert not bad["ok"] and any("workspace" in f[2] or "joint limit" in f[2] for f in bad["fails"]); n += 1
    print(f"SELF-TEST: {n}/{n} passed")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gait", choices=sorted(GAITS), default="trot")
    ap.add_argument("--vx", type=float, default=0.4)
    ap.add_argument("--vy", type=float, default=0.0)
    ap.add_argument("--wz", type=float, default=0.0)
    ap.add_argument("--freq", type=float, default=None, help="gait cycles per second (trot 2.0, walk 0.8)")
    ap.add_argument("--duty", type=float, default=None)
    ap.add_argument("--clearance", type=float, default=0.07)
    ap.add_argument("--height", type=float, default=BODY_H)
    ap.add_argument("--cycles", type=int, default=4)
    ap.add_argument("--png", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "previews", "go2_trot_gait.png"))
    ap.add_argument("--json")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    freq = a.freq if a.freq is not None else (2.0 if a.gait == "trot" else 0.8)
    try:
        r = plan(a.gait, a.vx, a.vy, a.wz, freq, a.duty, a.clearance, a.height, a.cycles)
    except ValueError as e:
        print(f"REJECTED: {e}"); return 2
    summary = {k: v for k, v in r.items() if k not in ("rows", "footfalls", "touchdown_hip_x", "liftoff_hip_x")}
    summary["fails"] = r["fails"][:10]; summary["n_fails"] = len(r["fails"])
    print(json.dumps(summary, indent=1, default=lambda o: round(o, 6)))
    if a.png:
        os.makedirs(os.path.dirname(a.png) or ".", exist_ok=True); write_png(a.png, r); print("PNG:", a.png)
    if a.json:
        with open(a.json, "w") as f: json.dump({k: v for k, v in r.items()}, f)
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
