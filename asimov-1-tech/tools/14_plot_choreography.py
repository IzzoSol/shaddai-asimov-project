#!/usr/bin/env python3
"""14 — Tree-plot choreography planner (gaze solver + min-jerk timeline) — SIM ONLY
Plans the "Asimov-1 in the plot" show (robotics/asimov1-plot) as data,
before anything is rendered:
  * gaze(): tree / point target -> (waist_yaw, neck_yaw, neck_pitch).
          Neck takes the yaw first; the waist only covers what the neck
          can't. Targets beyond both ranges are REJECTED (fail-closed),
          never clamped, and listed with a reason.
  * plan(): keyframes (gaze holds + a right-arm wave) -> 50 Hz timeline
          with minimum-jerk (quintic) blends. Optional --max-speed: any
          segment whose min-jerk peak speed (1.875*|dq|/T) is too high is
          stretched, so the timeline respects the cap by construction.
          Every sample is re-checked against data/joints.json.
  * --json: timeline export (deg, joints.json names) for the plot runner
  * --png:  top-down plot (trees, robot, gaze rays, rejected targets in
          red) + joint traces, stdlib zlib PNG writer (no matplotlib)

Honest limits: HEAD_Z_M is a PROPOSAL (scaled from the 1.2 m height);
the joints.json ranges are our PROPOSAL, not Menlo's; sign conventions
of joints.json vs the upstream MJCF are not reconciled yet, so the
runner must map names/signs before use. Kinematic only: no balance,
no dynamics, nothing commands hardware.
Stdlib only. Usage:
  14_plot_choreography.py [--max-speed 90] [--json out.json] [--png out.png]
  14_plot_choreography.py --gaze 0.9 0.7 1.45
"""
import argparse, json, math, os, struct, sys, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEAD_Z_M = 1.10  # PROPOSAL: eye height of a 1.2 m robot standing in the plot
CONTROL_HZ = 50
# Same tree layout as robotics/asimov1-plot (x, y, scale); canopy centre z = 1.45*scale
TREES = [(0.9, 0.7, 1.0), (-0.8, 0.9, 0.8), (0.7, -0.9, 0.9), (-1.0, -0.6, 1.1)]
SHOW_JOINTS = ("waist_yaw", "neck_yaw", "neck_pitch", "shoulder_r", "shoulder_roll_r", "elbow_r")

def load_limits(path=os.path.join(ROOT, "data", "joints.json")):
    with open(path) as f:
        return json.load(f)["limits_deg"]

def check_pose(limits, pose):
    for name, v in pose.items():
        if name not in limits:
            raise ValueError(f"unknown joint {name} (fail-closed)")
        lo, hi = limits[name]
        if math.isnan(v) or not (lo - 1e-9 <= v <= hi + 1e-9):
            raise ValueError(f"{name}={v:.2f} deg outside PROPOSAL range [{lo},{hi}] (fail-closed)")
    return pose

def gaze(x, y, z, limits=None, margin=5.0):
    """Point in robot frame (x fwd, y left, z up, m) -> waist/neck angles (deg)."""
    limits = limits if limits is not None else load_limits()
    yaw = math.degrees(math.atan2(y, x))
    pitch = math.degrees(math.atan2(z - HEAD_Z_M, math.hypot(x, y)))  # + = look up
    nlo, nhi = limits["neck_yaw"]; wlo, whi = limits["waist_yaw"]
    neck = max(nlo + margin, min(nhi - margin, yaw))  # neck first, keeping a margin
    waist = yaw - neck
    if not (wlo <= waist <= whi):  # margin can't be kept: use the full neck range
        neck = max(nlo, min(nhi, yaw)); waist = yaw - neck
    if not (wlo <= waist <= whi):
        raise ValueError(f"target yaw {yaw:.1f} deg beyond neck+waist reach "
                         f"[{nlo + wlo:.0f},{nhi + whi:.0f}] (fail-closed)")
    pose = {"waist_yaw": round(waist, 4), "neck_yaw": round(neck, 4), "neck_pitch": round(-pitch, 4)}
    return check_pose(limits, pose)  # joints.json neck_pitch: + = look down

def minjerk(s):
    return s * s * s * (10 - 15 * s + 6 * s * s)

def default_keyframes(limits):
    """Look at each tree it can reach, wave in the middle. Returns (keys, rejected)."""
    rest = {j: 0.0 for j in SHOW_JOINTS}
    keys, rejected, t = [(0.0, dict(rest))], [], 0.0
    for i, (x, y, s) in enumerate(TREES):
        try:
            g = gaze(x, y, 1.45 * s, limits)
        except ValueError as e:
            rejected.append({"tree": i, "pos": [x, y], "reason": str(e)}); continue
        pose = dict(keys[-1][1]); pose.update(g)
        t += 1.2; keys.append((t, pose)); t += 0.6; keys.append((t, dict(pose)))  # move, hold
        if i == 0:  # wave while facing the first tree
            for k in range(4):
                p = dict(pose); p.update(shoulder_r=132.0, shoulder_roll_r=20.0, elbow_r=80.0 if k % 2 else 20.0)
                t += 0.8 if k == 0 else 0.4; keys.append((t, p))
            p = dict(pose); p.update(shoulder_r=0.0, shoulder_roll_r=0.0, elbow_r=0.0); t += 0.9; keys.append((t, p))
    t += 1.2; keys.append((t, dict(rest)))
    return keys, rejected

def plan(keys, limits=None, max_speed=None):
    limits = limits if limits is not None else load_limits()
    for _, p in keys: check_pose(limits, p)
    # retime: min-jerk peak speed = 1.875 * |dq| / T
    timed, stretched, t = [(0.0, keys[0][1])], 0, 0.0
    for (ta, pa), (tb, pb) in zip(keys, keys[1:]):
        T = tb - ta
        if T <= 0: raise ValueError("keyframe times must increase")
        if max_speed:
            need = max(1.875 * abs(pb[j] - pa[j]) / max_speed for j in pb)
            if need > T + 1e-12: T, stretched = need, stretched + 1
        t += T; timed.append((t, pb))
    n = int(round(t * CONTROL_HZ)); dt = 1.0 / CONTROL_HZ; rows, seg = [], 0
    for i in range(n + 1):
        ti = min(i * dt, t)
        while seg < len(timed) - 2 and ti > timed[seg + 1][0]: seg += 1
        (ta, pa), (tb, pb) = timed[seg], timed[seg + 1]
        s = minjerk((ti - ta) / (tb - ta))
        pose = {j: pa[j] + (pb[j] - pa[j]) * s for j in SHOW_JOINTS}
        rows.append({"t": round(ti, 4), "q": check_pose(limits, pose)})
    peak = {j: 0.0 for j in SHOW_JOINTS}
    for a, b in zip(rows, rows[1:]):
        for j in SHOW_JOINTS: peak[j] = max(peak[j], abs(b["q"][j] - a["q"][j]) / dt)
    return {"duration_s": round(t, 3), "ticks": len(rows), "stretched_segments": stretched,
            "peak_speed_deg_s": {j: round(v, 2) for j, v in peak.items()}, "rows": rows}

# ---------------- preview ----------------
def write_png(path, res, rejected, W=720, H=360):
    img = bytearray(b"\x1e\x22\x28" * (W * H))
    def px(x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H: img[(y * W + x) * 3:(y * W + x) * 3 + 3] = c
    def line(x0, y0, x1, y1, c, w=1):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(steps + 1):
            u = i / steps
            for dx in range(-(w // 2), w // 2 + 1):
                for dy in range(-(w // 2), w // 2 + 1): px(x0 + (x1 - x0) * u + dx, y0 + (y1 - y0) * u + dy, c)
    def disc(cx, cy, r, c):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r: px(cx + dx, cy + dy, c)
    # left: top-down plot, x forward = up on screen, y left = left on screen
    S, cx, cy = 120, 180, 180
    line(20, cy, 340, cy, b"\x33\x3a\x42"); line(cx, 20, cx, 340, b"\x33\x3a\x42")
    bad = {tuple(r["pos"]) for r in rejected}
    for x, y, s in TREES:
        disc(cx - y * S, cy - x * S, int(0.38 * s * S * 0.5), b"\xd0\x40\x40" if (x, y) in bad else b"\x29\x6b\x33")
    for r in res["rows"][::5]:
        a = math.radians(r["q"]["waist_yaw"] + r["q"]["neck_yaw"])
        line(cx, cy, cx - math.sin(a) * 1.3 * S, cy - math.cos(a) * 1.3 * S, b"\xf0\x8a\x24")
    disc(cx, cy, 8, b"\x5a\x9b\xe0"); line(cx, cy, cx, cy - 22, b"\xff\xff\xff", 3)
    # right: joint traces (-100..160 deg)
    x0, x1, y0, y1 = 370, 700, 30, 330; lo, hi = -100.0, 160.0
    line(x0, y1, x1, y1, b"\x55\x5c\x66"); line(x0, y0, x0, y1, b"\x55\x5c\x66")
    zy = y1 - (y1 - y0) * (0 - lo) / (hi - lo); line(x0, zy, x1, zy, b"\x33\x3a\x42")
    cols = (b"\xb0\x7a\xe0", b"\xf0\x8a\x24", b"\xe0\xd0\x50", b"\x5a\x9b\xe0", b"\x9a\xc8\xf0", b"\x4c\xb8\x7a")
    rows = res["rows"]
    for j, c in zip(SHOW_JOINTS, cols):
        pts = [(x0 + (x1 - x0) * i / (len(rows) - 1), y1 - (y1 - y0) * (r["q"][j] - lo) / (hi - lo)) for i, r in enumerate(rows)]
        for a, b in zip(pts, pts[1:]): line(a[0], a[1], b[0], b[1], c, 2)
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

# ---------------- tests ----------------
def self_test():
    L = load_limits(); ok = 0; total = 0
    def t(name, cond):
        nonlocal ok, total; total += 1; ok += bool(cond); print(f"[{'PASS' if cond else 'FAIL'}] {name}")
    g = gaze(1.0, 0.0, HEAD_Z_M, L)
    t("straight ahead -> all zero", all(abs(v) < 1e-9 for v in g.values()))
    g = gaze(1.0, 1.0, HEAD_Z_M, L)
    t("45 deg left uses neck only", abs(g["neck_yaw"] - 45) < 1e-6 and abs(g["waist_yaw"]) < 1e-6)
    g = gaze(-0.8, 0.9, 1.16, L)
    t("tree behind-left: neck full 90 + waist ~41.6", abs(g["neck_yaw"] - 90) < 1e-6 and 41 < g["waist_yaw"] <= 45)
    g = gaze(0.2, 1.0, HEAD_Z_M, L)
    t("~79 deg left: neck 79, waist 0 (margin kept)", abs(g["waist_yaw"]) < 1e-9)
    g = gaze(0.0, 1.0, HEAD_Z_M, L)
    t("90 deg left: neck 85 + waist 5 (margin kept)", abs(g["neck_yaw"] - 85) < 1e-6 and abs(g["waist_yaw"] - 5) < 1e-6)
    try: gaze(-1.0, -0.6, 1.6, L); t("tree behind-right rejected (fail-closed)", False)
    except ValueError: t("tree behind-right rejected (fail-closed)", True)
    try: gaze(0.3, 0.0, 3.0, L); t("too-steep look-up rejected", False)
    except ValueError: t("too-steep look-up rejected", True)
    t("min-jerk endpoints/midpoint", minjerk(0) == 0 and minjerk(1) == 1 and abs(minjerk(0.5) - 0.5) < 1e-12)
    keys, rej = default_keyframes(L)
    t("default show: 3 trees reachable, 1 rejected", len(rej) == 1 and rej[0]["tree"] == 3)
    r = plan(keys, L)
    t("timeline starts/ends at rest", all(abs(v) < 1e-9 for v in r["rows"][0]["q"].values())
      and all(abs(v) < 1e-9 for v in r["rows"][-1]["q"].values()))
    t("timeline sampled at 50 Hz", abs(r["rows"][1]["t"] - 0.02) < 1e-9 and r["ticks"] == len(r["rows"]))
    cap = 90.0; rc = plan(keys, L, max_speed=cap)
    t("speed cap honoured after retiming", rc["stretched_segments"] > 0
      and max(rc["peak_speed_deg_s"].values()) <= cap * 1.001 and rc["duration_s"] > r["duration_s"])
    # numeric peak of one min-jerk segment matches 1.875*dq/T
    one = plan([(0.0, {j: 0.0 for j in SHOW_JOINTS}), (1.0, dict({j: 0.0 for j in SHOW_JOINTS}, neck_yaw=60.0))], L)
    t("min-jerk peak speed = 1.875*dq/T", abs(one["peak_speed_deg_s"]["neck_yaw"] - 112.5) < 0.5)
    try: plan([(0.0, {"elbow_r": 0.0}), (1.0, {"elbow_r": -30.0})], L); t("out-of-range keyframe rejected", False)
    except ValueError: t("out-of-range keyframe rejected", True)
    print(f"TESTS: {ok}/{total}")
    return 0 if ok == total else 1

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--gaze", nargs=3, type=float, metavar=("X", "Y", "Z"))
    p.add_argument("--max-speed", type=float, help="deg/s cap per joint (retimes segments)")
    p.add_argument("--json"); p.add_argument("--png")
    a = p.parse_args()
    if a.self_test: return self_test()
    L = load_limits()
    if a.gaze:
        try: print(json.dumps(gaze(*a.gaze, limits=L))); return 0
        except ValueError as e: print(json.dumps({"rejected": str(e)})); return 1
    keys, rej = default_keyframes(L)
    res = plan(keys, L, a.max_speed)
    out = {k: v for k, v in res.items() if k != "rows"}; out["keyframes"] = len(keys); out["rejected_targets"] = rej
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"units": "deg", "hz": CONTROL_HZ, "names": "data/joints.json (PROPOSAL; map to MJCF before use)",
                       "sim_only": True, **res}, f)
        out["json"] = a.json
    if a.png: write_png(a.png, res, rej); out["png"] = a.png
    print(json.dumps(out, indent=1)); return 0

if __name__ == "__main__":
    sys.exit(main())
