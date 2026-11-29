#!/usr/bin/env python3
"""13 — Sagittal leg kinematics (FK / IK / swing trajectory) — SIM ONLY
Planar 3-joint leg model (hip pitch, knee, ankle pitch) for Asimov-1:
  * fk(): joint angles -> ankle position relative to the hip + foot pitch
  * ik(): ankle target (+ desired foot pitch) -> joint angles, closed form,
          checked FAIL-CLOSED against data/joints.json (out-of-range or
          unreachable targets raise, never clamp)
  * swing(): samples a cycloid swing-foot path at the 50 Hz control rate
          (step length / height / duration are USER inputs, as in tool 04),
          solves IK every tick, verifies FK round-trip, reports peak joint
          speeds; squat(): knee angle vs hip height sweep
  * --png: stick-figure preview of the swing + knee-angle trace
          (stdlib zlib PNG writer, no matplotlib)

Honest limits: THIGH_M / SHANK_M / ANKLE_H_M are PROPOSAL values scaled
from the published 1.2 m height, not Menlo CAD dimensions. Hip roll/yaw
and ankle roll are ignored (sagittal plane only). Menlo publishes no
joint-speed limits, so peak speeds are reported, not judged. Nothing
here commands hardware.
Conventions: x forward, z down from hip; hip +flexes leg forward,
knee + flexes (0 = straight), ankle + = toes up.
Stdlib only. Usage:
  13_leg_kinematics.py --ik 0.05 0.48 [--side l]
  13_leg_kinematics.py --swing --step-length 0.15 --step-height 0.05 --step-duration 0.6 [--png out.png]
  13_leg_kinematics.py --squat
"""
import argparse, json, math, os, struct, sys, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THIGH_M, SHANK_M, ANKLE_H_M = 0.26, 0.26, 0.05  # PROPOSAL (scaled from 1.2 m height)
CONTROL_HZ = 50

def load_limits(path=os.path.join(ROOT, "data", "joints.json")):
    with open(path) as f:
        return json.load(f)["limits_deg"]

def check(limits, side, angles):
    out = {}
    for j, v in zip(("hip", "knee", "ankle"), angles):
        name = f"{j}_{side}"
        if name not in limits:
            raise ValueError(f"unknown joint {name} (fail-closed)")
        lo, hi = limits[name]
        if not (lo <= v <= hi) or math.isnan(v):
            raise ValueError(f"{name}={v:.2f} deg outside PROPOSAL range [{lo},{hi}] (fail-closed)")
        out[name] = round(v, 4)
    return out

def fk(hip, knee, ankle):
    """Degrees in -> (x, z) of the ankle joint rel. hip (m), foot pitch (deg)."""
    h, k = math.radians(hip), math.radians(knee)
    x = THIGH_M * math.sin(h) + SHANK_M * math.sin(h - k)
    z = THIGH_M * math.cos(h) + SHANK_M * math.cos(h - k)
    foot_pitch = -(hip - knee) + ankle  # shank angle cancelled by ankle -> flat foot when 0
    return x, z, foot_pitch

def ik(x, z, foot_pitch=0.0, side="l", limits=None):
    """Ankle target (x, z down) -> (hip, knee, ankle) deg, knee-forward branch."""
    limits = limits if limits is not None else load_limits()
    d2 = x * x + z * z
    c = (d2 - THIGH_M ** 2 - SHANK_M ** 2) / (2 * THIGH_M * SHANK_M)
    if c > 1 + 1e-12 or c < -1 - 1e-12:
        raise ValueError(f"target ({x:.3f},{z:.3f}) unreachable: |r|={math.sqrt(d2):.3f} m (fail-closed)")
    c = max(-1.0, min(1.0, c))
    k = math.acos(c)  # knee flexion >= 0
    h = math.atan2(x, z) + math.atan2(SHANK_M * math.sin(k), THIGH_M + SHANK_M * math.cos(k))
    hip, knee = math.degrees(h), math.degrees(k)
    ankle = foot_pitch + (hip - knee)
    angles = (hip, knee, ankle)
    check(limits, side, angles)
    return angles

def swing(step_length=0.15, step_height=0.05, step_duration=0.6, hip_height=0.52, side="l"):
    if not (0.02 <= step_length <= 0.30): raise ValueError("step_length must be 0.02..0.30 m")
    if not (0.0 <= step_height <= 0.15): raise ValueError("step_height must be 0..0.15 m")
    if not (0.3 <= step_duration <= 2.0): raise ValueError("step_duration must be 0.3..2.0 s")
    limits = load_limits()
    zh = hip_height - ANKLE_H_M  # ankle-joint depth below hip with foot on ground
    n = max(2, int(round(step_duration * CONTROL_HZ)))
    rows, max_err = [], 0.0
    for i in range(n + 1):
        s = i / n
        ph = 2 * math.pi * s
        x = -step_length + 2 * step_length * (ph - math.sin(ph)) / (2 * math.pi)  # cycloid -L..+L (stride 2L)
        z = zh - step_height * (1 - math.cos(ph)) / 2
        a = ik(x, z, 0.0, side, limits)
        fx, fz, fp = fk(*a)
        max_err = max(max_err, abs(fx - x), abs(fz - z), abs(fp) * 1e-3)
        rows.append({"t": round(i / CONTROL_HZ, 4), "x": x, "z": z, "q": a})
    peak = [0.0, 0.0, 0.0]
    for r0, r1 in zip(rows, rows[1:]):
        for j in range(3):
            peak[j] = max(peak[j], abs(r1["q"][j] - r0["q"][j]) * CONTROL_HZ)
    return {"label": "SIM ONLY", "side": side, "ticks": len(rows), "control_hz": CONTROL_HZ,
            "fk_roundtrip_max_err_m": max_err,
            "peak_speed_deg_s": dict(zip(("hip", "knee", "ankle"), (round(p, 1) for p in peak))),
            "knee_range_deg": [round(min(r["q"][1] for r in rows), 2), round(max(r["q"][1] for r in rows), 2)],
            "note": "Menlo publishes no joint-speed limits; speeds are reported, not judged. Link lengths are PROPOSAL.",
            "rows": rows}

def squat(hmin=0.30, hmax=None, n=12, side="l"):
    limits = load_limits()
    hmax = hmax or (THIGH_M + SHANK_M + ANKLE_H_M - 0.002)
    out = []
    for i in range(n + 1):
        h = hmax - (hmax - hmin) * i / n
        try:
            a = ik(0.0, h - ANKLE_H_M, 0.0, side, limits)
            out.append({"hip_height_m": round(h, 3), "hip": round(a[0], 2), "knee": round(a[1], 2), "ankle": round(a[2], 2)})
        except ValueError as e:
            out.append({"hip_height_m": round(h, 3), "rejected": str(e)})
    return out

# ---------- tiny PNG renderer ----------
def write_png(path, res, W=640, H=360):
    img = bytearray(b"\x1e\x22\x28" * (W * H))
    def px(x, y, c):
        if 0 <= x < W and 0 <= y < H: img[(y * W + x) * 3:(y * W + x) * 3 + 3] = c
    def line(x0, y0, x1, y1, c, w=1):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(steps + 1):
            t = i / steps; x = round(x0 + (x1 - x0) * t); y = round(y0 + (y1 - y0) * t)
            for dx in range(-(w // 2), w // 2 + 1):
                for dy in range(-(w // 2), w // 2 + 1): px(x + dx, y + dy, c)
    S, ox, oy = 500, 180, 40  # left panel: stick figures (hip at ox,oy)
    rows = res["rows"]
    zg = oy + int((rows[0]["z"] + ANKLE_H_M) * S)
    line(20, zg, 340, zg, b"\x55\x5c\x66")
    for k, r in enumerate(rows[::max(1, len(rows) // 8)]):
        h, kn, an = r["q"]
        kx = ox + THIGH_M * math.sin(math.radians(h)) * S; kz = oy + THIGH_M * math.cos(math.radians(h)) * S
        ax, az = ox + r["x"] * S, oy + r["z"] * S
        c = bytes((min(255, 90 + k * 16), 160, max(0, 230 - k * 16)))
        line(ox, oy, kx, kz, c, 3); line(kx, kz, ax, az, c, 3)
        line(ax, az, ax, az + ANKLE_H_M * S, c, 1); line(ax - 0.04 * S, az + ANKLE_H_M * S, ax + 0.08 * S, az + ANKLE_H_M * S, c, 2)
    for r in rows: px(int(ox + r["x"] * S), int(oy + (r["z"] + ANKLE_H_M) * S), b"\xf0\x8a\x24")
    # right panel: joint angle traces
    x0, x1, y0, y1 = 370, 620, 40, 320
    line(x0, y1, x1, y1, b"\x55\x5c\x66"); line(x0, y0, x0, y1, b"\x55\x5c\x66")
    cols = (b"\x5a\x9b\xe0", b"\xf0\x8a\x24", b"\x4c\xb8\x7a")
    lo, hi = -60.0, 90.0
    for j in range(3):
        pts = [(x0 + (x1 - x0) * i / (len(rows) - 1), y1 - (y1 - y0) * (r["q"][j] - lo) / (hi - lo)) for i, r in enumerate(rows)]
        for a, b in zip(pts, pts[1:]): line(a[0], a[1], b[0], b[1], cols[j], 2)
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

def self_test():
    lim = load_limits(); n = 0
    # 1 FK/IK round trip over a grid of reachable, in-limit targets
    worst = 0.0
    for x in (-0.10, -0.05, 0.0, 0.05, 0.10):
        for z in (0.45, 0.47, 0.49):
            a = ik(x, z, 0.0, "l", lim); fx, fz, fp = fk(*a)
            worst = max(worst, abs(fx - x), abs(fz - z), abs(fp))
    assert worst < 1e-9, worst; n += 1
    # 2 straight leg
    a = ik(0.0, THIGH_M + SHANK_M, 0.0, "l", lim); assert abs(a[1]) < 1e-3 and abs(a[0]) < 1e-3; n += 1
    # 3 unreachable -> rejected
    try: ik(0.0, 0.60, 0.0, "l", lim); assert False
    except ValueError as e: assert "unreachable" in str(e)
    n += 1
    # 4 out-of-limit (deep crouch needs knee > 130) -> rejected, not clamped
    try: ik(0.0, 0.12, 0.0, "l", lim); assert False
    except ValueError as e: assert "fail-closed" in str(e)
    n += 1
    # 5 unknown side -> rejected
    try: ik(0.0, 0.4, 0.0, "x", lim); assert False
    except ValueError: pass
    n += 1
    # 6 swing trajectory at 50 Hz, all ticks solved, round trip exact
    r = swing(0.15, 0.05, 0.6); assert r["ticks"] == 31 and r["fk_roundtrip_max_err_m"] < 1e-9; n += 1
    # 7 foot clears ground at mid-swing by the requested height
    mid = r["rows"][15]; assert abs((r["rows"][0]["z"] - mid["z"]) - 0.05) < 1e-9; n += 1
    # 8 squat sweep monotone knee flexion
    sq = [s for s in squat() if "knee" in s]; assert all(b["knee"] >= a["knee"] for a, b in zip(sq, sq[1:])); n += 1
    print(f"13 self-test: {n}/{n} passed; swing peak knee {r['peak_speed_deg_s']['knee']} deg/s (SIM ONLY)")
    return 0

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--self-test", action="store_true"); p.add_argument("--side", default="l")
    p.add_argument("--ik", nargs=2, type=float, metavar=("X", "Z")); p.add_argument("--fk", nargs=3, type=float)
    p.add_argument("--swing", action="store_true"); p.add_argument("--squat", action="store_true")
    p.add_argument("--step-length", type=float, default=0.15); p.add_argument("--step-height", type=float, default=0.05)
    p.add_argument("--step-duration", type=float, default=0.6); p.add_argument("--png")
    a = p.parse_args()
    if a.self_test: return self_test()
    try:
        if a.fk:
            x, z, fp = fk(*a.fk); print(json.dumps({"label": "SIM ONLY", "x_m": round(x, 4), "z_m": round(z, 4), "foot_pitch_deg": round(fp, 3)}))
        elif a.ik:
            q = ik(a.ik[0], a.ik[1], 0.0, a.side); print(json.dumps({"label": "SIM ONLY", "ok": True, "hip": round(q[0], 3), "knee": round(q[1], 3), "ankle": round(q[2], 3)}))
        elif a.squat:
            print(json.dumps({"label": "SIM ONLY", "sweep": squat(side=a.side)}, indent=1))
        else:
            r = swing(a.step_length, a.step_height, a.step_duration, side=a.side)
            if a.png: write_png(a.png, r)
            r = {k: v for k, v in r.items() if k != "rows"}; print(json.dumps(r, indent=1))
    except ValueError as e:
        print(json.dumps({"ok": False, "error": str(e)})); return 1
    return 0

if __name__ == "__main__": sys.exit(main())
