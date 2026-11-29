#!/usr/bin/env python3
"""G1-sized walking pattern generator (stdlib only, CPU, SIM ONLY).

Plans a straight walk for a humanoid with Unitree G1-like proportions:
  1. footstep plan (alternating feet, fail-closed stride/width limits)
  2. ZMP reference (centre of the stance foot in single support, linear
     hand-over between feet in double support)
  3. cart-table (linear inverted pendulum) preview control with integral
     action: discrete Riccati solved by iteration, preview gains over a
     horizon, jerk input, CoM/ZMP rolled out at 100 Hz for x and y
  4. cycloid swing-foot height profile
  5. checks: every single-support ZMP sample must lie inside the stance
     foot rectangle (shrunk by a margin); failures are reported, not hidden
  6. PNG preview (top-down footprints/ZMP/CoM + lateral time trace) and an
     optional JSON timeline.

Body numbers below are APPROXIMATE public-spec-scale guesses for a ~1.3 m
humanoid, not measured G1 values. This plans kinematics only; it does not
run on hardware and sends nothing to any robot.

  python3 g1_walk_pattern.py                # default 8-step walk + PNG
  python3 g1_walk_pattern.py --steps 10 --stride 0.25 --json out.json
  python3 g1_walk_pattern.py --self-test
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib

G = 9.81
# --- APPROXIMATE G1-scale parameters (proposal, not measured) ---
COM_H = 0.66          # m, constant CoM height for the LIPM
FOOT_L = 0.20         # m, sole length
FOOT_W = 0.08         # m, sole width
HIP_W = 0.20          # m, nominal lateral foot spacing (centre to centre)
MAX_STRIDE = 0.35     # m, reject longer steps
MIN_WIDTH, MAX_WIDTH = 0.12, 0.32
DT = 0.01             # s, 100 Hz


# ---------------- tiny matrix helpers (lists of lists) ----------------
def mm(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]

def mt(A):
    return [list(r) for r in zip(*A)]

def madd(A, B, s=1.0):
    return [[A[i][j] + s * B[i][j] for j in range(len(A[0]))] for i in range(len(A))]


# ---------------- footstep plan ----------------
def plan_footsteps(steps, stride, width, t_ss, t_ds, first="r"):
    """Return list of footprints (x, y, side) and phase list.
    The robot starts in double support with feet at x=0, ends with feet together."""
    if steps < 1:
        raise ValueError("fail-closed: need at least 1 step")
    if not (0.0 < stride <= MAX_STRIDE):
        raise ValueError(f"fail-closed: stride {stride} m outside (0, {MAX_STRIDE}]")
    if not (MIN_WIDTH <= width <= MAX_WIDTH):
        raise ValueError(f"fail-closed: width {width} m outside [{MIN_WIDTH}, {MAX_WIDTH}]")
    if t_ss < 0.2 or t_ds < 0.02:
        raise ValueError("fail-closed: phase times too short (t_ss>=0.2, t_ds>=0.02)")
    hw = width / 2
    feet = {"l": (0.0, hw), "r": (0.0, -hw)}
    prints = [(0.0, hw, "l"), (0.0, -hw, "r")]
    swing = first
    seq = []  # (stance_side, swing_side, swing_from, swing_to)
    for k in range(steps):
        stance = "l" if swing == "r" else "r"
        last = (k == steps - 1)
        sx = feet[stance][0] if last else feet[stance][0] + stride
        # first step is half stride so feet leapfrog evenly
        if k == 0 and not last:
            sx = feet[stance][0] + stride / 2
        if last:
            sx = feet[stance][0]  # close feet together
        to = (sx, hw if swing == "l" else -hw)
        seq.append((stance, swing, feet[swing], to))
        feet[swing] = to
        prints.append((to[0], to[1], swing))
        swing = stance
    return prints, seq


def zmp_reference(seq, width, t_ss, t_ds, t_start=2.0, t_end=1.2):
    """ZMP ref sampled at DT. Returns (t, px, py, phase, stance_xy, swing_info)."""
    hw = width / 2
    out = []
    t = 0.0
    feet = {"l": (0.0, hw), "r": (0.0, -hw)}
    mid0 = (0.0, 0.0)
    def emit(dur, f):
        nonlocal t
        n = int(round(dur / DT))
        for i in range(n):
            s = i / n
            out.append((t,) + f(s))
            t += DT
    # initial stand, then shift into first stance foot (double support)
    # stand still longer than the preview horizon so the first weight shift
    # enters the preview window gradually instead of as a t=0 jolt
    both = lambda: (feet["l"], feet["r"])
    emit(t_start - 0.4, lambda s, f=both(): (mid0[0], mid0[1], "ds", f, None))
    first_stance = feet[seq[0][0]]
    emit(0.4, lambda s, f=both(): (mid0[0] + (first_stance[0] - mid0[0]) * s,
                                    mid0[1] + (first_stance[1] - mid0[1]) * s, "ds", f, None))
    for k, (stance, swing, frm, to) in enumerate(seq):
        st = feet[stance]
        emit(t_ss, lambda s, st=st, frm=frm, to=to, sw=swing: (st[0], st[1], "ss", (st[0], st[1]), (sw, frm, to, s)))
        feet[swing] = to
        if k < len(seq) - 1:
            nxt = feet[seq[k + 1][0]]
            emit(t_ds, lambda s, a=st, b=nxt, f=both(): (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s, "ds", f, None))
    end_mid = ((feet["l"][0] + feet["r"][0]) / 2, 0.0)
    a = feet[seq[-1][0]]
    emit(t_ds * 2, lambda s, f=both(): (a[0] + (end_mid[0] - a[0]) * s, a[1] + (end_mid[1] - a[1]) * s, "ds", f, None))
    emit(t_end, lambda s, f=both(): (end_mid[0], end_mid[1], "ds", f, None))
    return out, end_mid


def hull(pts):
    """Convex hull (monotone chain), counter-clockwise."""
    pts = sorted(set(pts))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def hull_slack(poly, p):
    """Signed distance from p to the polygon edges (positive = inside)."""
    best = 1e9
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        best = min(best, (ex * (p[1] - a[1]) - ey * (p[0] - a[0])) / math.hypot(ex, ey))
    return best


def corners(f):
    return [(f[0] + sx * FOOT_L / 2, f[1] + sy * FOOT_W / 2) for sx in (-1, 1) for sy in (-1, 1)]


# ---------------- preview controller ----------------
def preview_gains(zc=COM_H, dt=DT, horizon=1.6, Qe=1.0, R=1e-6, iters=40000, tol=1e-10):
    """Cart-table preview control with integral action.
    State x=[c, cd, cdd], input jerk u, output p = c - zc/g*cdd.
    Augmented state [e_int; dx] -> DARE by fixed-point iteration."""
    A = [[1, dt, dt * dt / 2], [0, 1, dt], [0, 0, 1]]
    B = [[dt ** 3 / 6], [dt * dt / 2], [dt]]
    C = [[1, 0, -zc / G]]
    CA = mm(C, A); CB = mm(C, B)[0][0]
    # augmented (4x4): [e; dx]
    At = [[1] + CA[0]] + [[0] + A[i] for i in range(3)]
    Bt = [[CB]] + B
    It = [[1], [0], [0], [0]]
    Q = [[Qe, 0, 0, 0]] + [[0, 0, 0, 0] for _ in range(3)]
    P = [row[:] for row in Q]
    conv = False
    for n in range(iters):
        BtP = mm(mt(Bt), P)
        S = R + mm(BtP, Bt)[0][0]
        K = [[v / S for v in mm(BtP, At)[0]]]  # 1x4
        Pn = mm(mt(At), mm(P, At))
        Pn = madd(Pn, mm(mt(mm(BtP, At)), K), -1.0)
        Pn = madd(Pn, Q)
        d = max(abs(Pn[i][j] - P[i][j]) for i in range(4) for j in range(4))
        P = Pn
        if d < tol * max(1.0, abs(P[0][0])):
            conv = True
            break
    BtP = mm(mt(Bt), P)
    S = R + mm(BtP, Bt)[0][0]
    K = [v / S for v in mm(BtP, At)[0]]
    Gi, Gx = K[0], K[1:]
    # preview gains
    Ac = madd(At, mm(Bt, [K]), -1.0)
    X = [[-v[0]] for v in mm(mt(Ac), mm(P, It))]
    Np = int(round(horizon / dt))
    Gd = [-Gi]
    for _ in range(1, Np):
        Gd.append(mm(mt(Bt), X)[0][0] / S)
        X = mm(mt(Ac), X)
    return {"A": A, "B": B, "C": C[0], "Gi": Gi, "Gx": Gx, "Gd": Gd, "converged": conv, "iters": n + 1}


def rollout(pref, gains, x0=0.0):
    """Run preview control on one axis. pref: list of ZMP refs. Returns com, zmp, jerk."""
    A, B, C = gains["A"], [b[0] for b in gains["B"]], gains["C"]
    Gi, Gx, Gd = gains["Gi"], gains["Gx"], gains["Gd"]
    N, Np = len(pref), len(gains["Gd"])
    x = [x0, 0.0, 0.0]
    p_prev = x0
    e_sum = 0.0
    com, zmp, jerk = [], [], []
    for k in range(N):
        p = C[0] * x[0] + C[1] * x[1] + C[2] * x[2]
        e_sum += p - pref[k]
        # u = -Gi*sum(e) - Gx*x - sum_{j=1..Np} Gd(j)*pref(k+j)
        u = -Gi * e_sum - sum(Gx[i] * x[i] for i in range(3))
        for j in range(1, Np + 1):
            u -= Gd[j - 1] * pref[min(k + j, N - 1)]
        com.append(x[0]); zmp.append(p); jerk.append(u)
        x = [sum(A[i][m] * x[m] for m in range(3)) + B[i] * u for i in range(3)]
    return com, zmp, jerk


def swing_height(s, clearance):
    """Cycloid-like height profile, zero velocity at lift-off and touch-down."""
    return clearance * 0.5 * (1 - math.cos(2 * math.pi * s))


def plan(steps=8, stride=0.20, width=HIP_W, t_ss=0.6, t_ds=0.15, clearance=0.06,
         margin=0.01, zc=COM_H, horizon=1.6):
    prints, seq = plan_footsteps(steps, stride, width, t_ss, t_ds)
    ref, end_mid = zmp_reference(seq, width, t_ss, t_ds)
    gains = preview_gains(zc=zc, horizon=horizon)
    if not gains["converged"]:
        raise RuntimeError("Riccati iteration did not converge")
    px = [r[1] for r in ref]; py = [r[2] for r in ref]
    cx, zx, jx = rollout(px, gains)
    cy, zy, jy = rollout(py, gains)
    violations, worst_track, worst_inside, ds_viol, ds_slack = [], 0.0, 1e9, [], 1e9
    hx, hy = FOOT_L / 2 - margin, FOOT_W / 2 - margin
    rows = []
    for k, r in enumerate(ref):
        t, rx, ry, ph, st, sw = r
        worst_track = max(worst_track, math.hypot(zx[k] - rx, zy[k] - ry))
        row = {"t": round(t, 3), "phase": ph, "zmp_ref": [rx, ry], "zmp": [zx[k], zy[k]], "com": [cx[k], cy[k]]}
        if ph == "ds":
            sl = hull_slack(hull(corners(st[0]) + corners(st[1])), (zx[k], zy[k]))
            ds_slack = min(ds_slack, sl)
            if sl < 0:
                ds_viol.append(round(t, 3))
        if ph == "ss":
            dx, dy = abs(zx[k] - st[0]), abs(zy[k] - st[1])
            slack = min(hx - dx, hy - dy)
            worst_inside = min(worst_inside, slack)
            if slack < 0:
                violations.append(round(t, 3))
            side, frm, to, s = sw
            row["swing"] = {"side": side, "x": frm[0] + (to[0] - frm[0]) * (s - math.sin(2 * math.pi * s) / (2 * math.pi)),
                            "y": to[1], "z": swing_height(s, clearance)}
        rows.append(row)
    com_speed = max(math.hypot(cx[k + 1] - cx[k], cy[k + 1] - cy[k]) / DT for k in range(len(cx) - 1))
    return {
        "params": {"steps": steps, "stride_m": stride, "width_m": width, "t_ss": t_ss, "t_ds": t_ds,
                   "com_h_m": zc, "foot_lw_m": [FOOT_L, FOOT_W], "margin_m": margin, "dt": DT,
                   "note": "APPROXIMATE G1-scale numbers, sim only"},
        "riccati_iters": gains["iters"],
        "footprints": prints,
        "duration_s": round(len(ref) * DT, 2),
        "ticks": len(ref),
        "zmp_track_max_err_m": worst_track,
        "ss_min_slack_m": worst_inside,
        "ss_violations": violations,
        "ds_min_slack_m": ds_slack,
        "ds_violations": ds_viol,
        "final_com": [cx[-1], cy[-1]],
        "final_target": list(end_mid),
        "peak_com_speed_mps": com_speed,
        "peak_jerk": max(max(map(abs, jx)), max(map(abs, jy))),
        "rows": rows,
        "ok": not violations and not ds_viol,
    }


# ---------------- PNG ----------------
def write_png(path, res, W=760, H=420):
    img = bytearray(b"\x1b\x1f\x26" * (W * H))
    def px(x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H:
            img[(y * W + x) * 3:(y * W + x) * 3 + 3] = c
    def line(x0, y0, x1, y1, c, w=1):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            t = i / n
            for d in range(-(w // 2), w // 2 + 1):
                px(x0 + (x1 - x0) * t + d, y0 + (y1 - y0) * t, c)
                px(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + d, c)
    def rect(x0, y0, x1, y1, c):
        line(x0, y0, x1, y0, c); line(x1, y0, x1, y1, c); line(x1, y1, x0, y1, c); line(x0, y1, x0, y0, c)
    rows = res["rows"]
    xmax = max(f[0] for f in res["footprints"]) + FOOT_L
    # top panel: top-down, x right, y up
    S = min((W - 60) / (xmax + FOOT_L), 600)
    ox, oy = 30 + FOOT_L / 2 * S, 120
    T = lambda x, y: (ox + x * S, oy - y * S)
    for (fx, fy, side) in res["footprints"]:
        a = T(fx - FOOT_L / 2, fy + FOOT_W / 2); b = T(fx + FOOT_L / 2, fy - FOOT_W / 2)
        rect(a[0], a[1], b[0], b[1], b"\x5a\x9b\xe0" if side == "l" else b"\x4c\xb8\x7a")
    for k in range(len(rows) - 1):
        r0, r1 = rows[k], rows[k + 1]
        a, b = T(*r0["zmp_ref"]), T(*r1["zmp_ref"]); line(a[0], a[1], b[0], b[1], b"\x66\x6e\x7a")
        a, b = T(*r0["zmp"]), T(*r1["zmp"]); line(a[0], a[1], b[0], b[1], b"\xf0\x8a\x24")
        a, b = T(*r0["com"]), T(*r1["com"]); line(a[0], a[1], b[0], b[1], b"\xf2\xf2\xf2", 2)
    # bottom panel: lateral y vs time
    x0, x1, y0, y1 = 30, W - 20, 240, 400
    line(x0, y1, x1, y1, b"\x55\x5c\x66"); line(x0, y0, x0, y1, b"\x55\x5c\x66")
    ym = (y0 + y1) / 2; line(x0, ym, x1, ym, b"\x33\x38\x40")
    span = res["params"]["width_m"] * 0.7
    tt = lambda k: x0 + (x1 - x0) * k / (len(rows) - 1)
    yy = lambda v: ym - v / span * (y1 - y0) / 2
    for key, c, w in (("zmp_ref", b"\x66\x6e\x7a", 1), ("zmp", b"\xf0\x8a\x24", 1), ("com", b"\xf2\xf2\xf2", 2)):
        for k in range(len(rows) - 1):
            line(tt(k), yy(rows[k][key][1]), tt(k + 1), yy(rows[k + 1][key][1]), c, w)
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------- self-test ----------------
def self_test():
    n = 0
    g = preview_gains()
    assert g["converged"], "riccati"; n += 1
    # preview gains decay toward zero over the horizon
    assert abs(g["Gd"][-1]) < 1e-2 * abs(g["Gd"][1]), (g["Gd"][1], g["Gd"][-1]); n += 1
    # constant ZMP ref step: CoM settles on the new ZMP with no steady-state error
    ref = [0.0] * 100 + [0.05] * 400
    c, z, _ = rollout(ref, g)
    assert abs(c[-1] - 0.05) < 1e-4 and abs(z[-1] - 0.05) < 1e-4, (c[-1], z[-1]); n += 1
    # output equation consistency p = c - zc/g * cdd (finite-diff check)
    k = 150; cdd = (c[k + 1] - 2 * c[k] + c[k - 1]) / DT ** 2
    assert abs((c[k] - COM_H / G * cdd) - z[k]) < 2e-3; n += 1
    # default walk: ZMP stays inside stance foot in all single-support ticks
    r = plan()
    assert r["ok"] and r["ss_min_slack_m"] > 0, r["ss_violations"][:5]; n += 1
    # double support: ZMP inside the two-foot convex hull, and no start-up jolt
    assert r["ds_min_slack_m"] > 0 and r["zmp_track_max_err_m"] < 0.05, (r["ds_violations"][:5], r["zmp_track_max_err_m"]); n += 1
    # hull helper sanity
    hp = hull(corners((0, 0.1)) + corners((0.2, -0.1)))
    assert hull_slack(hp, (0.1, 0.0)) > 0 and hull_slack(hp, (0.1, 0.2)) < 0; n += 1
    # CoM ends at the final mid-feet point
    assert abs(r["final_com"][0] - r["final_target"][0]) < 5e-3 and abs(r["final_com"][1]) < 5e-3, r["final_com"]; n += 1
    # footprints alternate and the last step closes feet together
    fp = r["footprints"]
    assert [f[2] for f in fp[2:]] == ["r", "l"] * 4 and abs(fp[-1][0] - fp[-2][0]) < 1e-12; n += 1
    # swing foot: zero height at ends, peak = clearance at mid-swing
    assert swing_height(0, 0.06) == 0 and abs(swing_height(0.5, 0.06) - 0.06) < 1e-12; n += 1
    # fail-closed inputs
    for kw in ({"stride": 0.5}, {"width": 0.05}, {"steps": 0}, {"t_ss": 0.05}):
        try:
            plan(**kw); assert False, kw
        except ValueError as e:
            assert "fail-closed" in str(e)
    n += 1
    # too-short preview horizon on a fast gait is detected (violations reported, not hidden)
    bad = plan(stride=0.30, t_ss=0.3, t_ds=0.05, horizon=0.1, margin=0.03)
    assert not bad["ok"] and bad["ss_violations"]; n += 1
    print(f"SELF-TEST: {n}/{n} passed")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--stride", type=float, default=0.20)
    ap.add_argument("--width", type=float, default=HIP_W)
    ap.add_argument("--t-ss", type=float, default=0.6)
    ap.add_argument("--t-ds", type=float, default=0.15)
    ap.add_argument("--clearance", type=float, default=0.06)
    ap.add_argument("--png", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "previews", "g1_walk_pattern.png"))
    ap.add_argument("--json")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    try:
        r = plan(a.steps, a.stride, a.width, a.t_ss, a.t_ds, a.clearance)
    except ValueError as e:
        print(f"REJECTED: {e}"); return 2
    summary = {k: v for k, v in r.items() if k != "rows"}
    print(json.dumps(summary, indent=1, default=lambda o: round(o, 5)))
    if a.png:
        os.makedirs(os.path.dirname(a.png), exist_ok=True); write_png(a.png, r); print("PNG:", a.png)
    if a.json:
        with open(a.json, "w") as f: json.dump(r, f)
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
