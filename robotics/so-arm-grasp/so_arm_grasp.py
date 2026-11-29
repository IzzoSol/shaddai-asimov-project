#!/usr/bin/env python3
"""SO-ARM100-scale seedling pick-and-place: grasp physics + varied demos.

SIM ONLY. Original code (MIT). Stdlib only, CPU.

Replaces two shortcuts of the seedling demo with checks:
  * the grasp is no longer "carried at the tool point": every tick the
    seedling plug's inertial + gravity load is compared with what a two-finger
    friction pinch can hold (2 * mu * F_grip), and the grip force must stay
    below a crush limit for the plug;
  * the "policy" is no longer one scripted path: episodes vary seedling/pot
    position, operator speed, waypoint jitter and grasp-height error from a
    seeded RNG, so a dataset has human-like variation and some failures.

Arm: 5-DoF (base yaw, shoulder, elbow, wrist pitch, wrist roll) + gripper.
All dimensions, masses and servo numbers are approximate guesses, not
measured SO-ARM100 values.

Exit codes: 0 ok, 1 a check failed (default run: success rate below
--min-success), 2 bad input.
"""
import argparse, json, math, os, random, struct, sys, zlib

# ---- geometry / mass guesses (m, kg) ----
H_SH = 0.12      # shoulder pivot height above table
L1 = 0.116       # shoulder -> elbow
L2 = 0.135       # elbow -> wrist pitch
L3 = 0.100       # wrist pitch -> jaw centre
M1, M2, M3 = 0.10, 0.09, 0.15   # link point masses at link midpoints (M3 at jaw)
G = 9.81
LIMITS = [(-2.9, 2.9), (-0.3, 3.3), (-2.9, 0.2), (-2.6, 2.6), (-2.9, 2.9)]
JOINT_SPEED = 5.0          # rad/s, assumed servo no-load speed under load
TAU_CONT = 0.9             # N m, assumed continuous torque per joint servo
DT = 0.005                 # sim tick (s)
REC_HZ = 30                # dataset rate


def fk(q):
    """Jaw centre position (x, y, z) and tool pitch for joints q[0..4]."""
    yaw, a1, a2, a3 = q[0], q[1], q[2], q[3]
    t1 = a1; t2 = a1 + a2; t3 = a1 + a2 + a3
    r = L1 * math.cos(t1) + L2 * math.cos(t2) + L3 * math.cos(t3)
    z = H_SH + L1 * math.sin(t1) + L2 * math.sin(t2) + L3 * math.sin(t3)
    return (r * math.cos(yaw), r * math.sin(yaw), z), t3


def ik(p, pitch=-math.pi / 2, roll=0.0):
    """Analytic IK, elbow-up branch. Returns q or None if unreachable."""
    x, y, z = p
    yaw = math.atan2(y, x)
    r = math.hypot(x, y)
    rw = r - L3 * math.cos(pitch); zw = z - H_SH - L3 * math.sin(pitch)
    d2 = rw * rw + zw * zw
    c2 = (d2 - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    if c2 > 1 or c2 < -1:
        return None
    a2 = -math.acos(c2)                       # elbow-up: elbow bends down
    a1 = math.atan2(zw, rw) - math.atan2(L2 * math.sin(a2), L1 + L2 * math.cos(a2))
    a3 = pitch - a1 - a2
    a3 = (a3 + math.pi) % (2 * math.pi) - math.pi
    q = [yaw, a1, a2, a3, roll]
    if any(not (lo <= v <= hi) for v, (lo, hi) in zip(q, LIMITS)):
        return None
    return q


def ik_any(p, strict=False):
    """Prefer a top-down tool; tilt the wrist up to 60 deg if top-down is out of reach."""
    for deg in ([-90] if strict else range(-90, -25, 5)):
        q = ik(p, math.radians(deg))
        if q is not None:
            return q
    return None


def gravity_torque(q, payload):
    """Static torques at shoulder, elbow, wrist pitch (N m) from point masses."""
    t1 = q[1]; t2 = q[1] + q[2]; t3 = t2 + q[3]
    e = (L1 * math.cos(t1),)
    xe = L1 * math.cos(t1); xw = xe + L2 * math.cos(t2); xj = xw + L3 * math.cos(t3)
    m3 = M3 + payload
    sh = G * (M1 * xe / 2 + M2 * (xe + xw) / 2 + m3 * xj)
    el = G * (M2 * (xw - xe) / 2 + m3 * (xj - xe))
    wr = G * m3 * (xj - xw)
    return [abs(sh), abs(el), abs(wr)]


def minjerk(s):
    return s * s * s * (10 - 15 * s + 6 * s * s)


def plan(seed_xy, pot_xy, cfg, rng):
    """Build joint-space segments for one episode. Returns (segments, info) or (None, reason)."""
    sp = cfg["speed"]
    jit = lambda: (rng.gauss(0, cfg["jitter"]), rng.gauss(0, cfg["jitter"]))
    gz_err = rng.gauss(0, cfg["grasp_z_sd"])
    sx, sy = seed_xy; px_, py_ = pot_xy
    jx, jy = jit()
    grasp = (sx + jx, sy + jy, cfg["plug_h"] / 2 + gz_err)
    pj = jit()
    place = (px_ + pj[0], py_ + pj[1], cfg["pot_h"] + cfg["release_h"])
    wps = [("home", (0.16, 0.0, 0.16), 0.0, 1.0),
           ("pregrasp", (grasp[0], grasp[1], grasp[2] + 0.06), 0.0, 1.0),
           ("grasp", grasp, 0.0, 0.7),
           ("close", grasp, 1.0, 0.4),
           ("lift", (grasp[0], grasp[1], grasp[2] + 0.10), 1.0, 0.6),
           ("transport", (place[0], place[1], place[2] + 0.04), 1.0, 1.2),
           ("lower", place, 1.0, 0.5),
           ("release", place, 0.0, 0.3),
           ("retract", (place[0], place[1], place[2] + 0.06), 0.0, 0.6)]
    qs = []
    for name, p, g, dur in wps:
        q = ik_any(p, strict=name in ("grasp", "close"))
        if q is None:
            return None, "unreachable:" + name
        qs.append((name, q, g, dur / sp))
    info = {"grasp": grasp, "place": place, "grasp_z_err": gz_err, "lateral_err": math.hypot(jx, jy)}
    return qs, info


def simulate(seed_xy, pot_xy, cfg, rng):
    segs, info = plan(seed_xy, pot_xy, cfg, rng)
    if segs is None:
        return {"ok": False, "fail": info, "rows": [], "frames": []}
    m = cfg["plug_mass"]; mu = cfg["mu"]; f_grip = cfg["grip_force"]
    # grasp quality: jaw must close around the plug, not the stem/leaves or the tray
    held = abs(info["grasp_z_err"]) <= cfg["plug_h"] / 2 - 0.002 and info["lateral_err"] <= cfg["jaw_slack"]
    rows, frames, fails = [], [], []
    t = 0.0; prev_p = None; prev_v = None; prev_q = None
    carried = False; min_margin = float("inf"); peak_tau = [0, 0, 0]; peak_qd = 0.0
    plug_pos = (seed_xy[0], seed_xy[1], cfg["plug_h"] / 2); release_state = None
    margin = None
    for i in range(1, len(segs)):
        name, q1, g1, dur = segs[i]; q0 = segs[i - 1][1]; g0 = segs[i - 1][2]
        n = max(1, int(round(dur / DT)))
        for k in range(1, n + 1):
            s = minjerk(k / n)
            q = [a + (b - a) * s for a, b in zip(q0, q1)]
            grip = g0 + (g1 - g0) * s
            p, _ = fk(q); t += DT
            v = (0, 0, 0) if prev_p is None else tuple((a - b) / DT for a, b in zip(p, prev_p))
            a = (0, 0, 0) if prev_v is None else tuple((c - d) / DT for c, d in zip(v, prev_v))
            if prev_q is not None:
                peak_qd = max(peak_qd, max(abs(c - d) / DT for c, d in zip(q, prev_q)))
            if name == "close" and k == n:
                carried = held
                if not held:
                    fails.append("miss")
            load = 0.0
            if carried:
                need = m * math.sqrt(a[0] ** 2 + a[1] ** 2 + (a[2] + G) ** 2)
                cap = 2 * mu * f_grip * grip
                margin = cap - need * cfg["safety"]
                if name == "release":
                    # fingers opening: the plug drops once friction can no longer hold it
                    if cap < need:
                        carried = False; release_state = (p, v)
                    margin = None
                else:
                    min_margin = min(min_margin, margin)
                if margin is not None and margin < 0:
                    carried = False; fails.append("slip:" + name); release_state = (p, v)
                load = m; plug_pos = p
            tau = gravity_torque(q, load)
            peak_tau = [max(x, y) for x, y in zip(peak_tau, tau)]
            rows.append({"t": t, "q": q, "grip": grip, "p": p, "carried": carried,
                         "margin": margin if carried else None})
            margin = None
            prev_v = v if prev_p is not None else None; prev_p = p; prev_q = q
    if f_grip > cfg["crush"]:
        fails.append("crush")
    if peak_qd > JOINT_SPEED:
        fails.append("joint_speed")
    if max(peak_tau) > TAU_CONT:
        fails.append("torque")
    land = None
    if release_state:
        (p, v) = release_state
        h = max(0.0, p[2] - cfg["pot_h"] - cfg["plug_h"] / 2)
        # ballistic fall from release point (vz may be non-zero)
        tf = (v[2] + math.sqrt(v[2] ** 2 + 2 * G * h)) / G
        land = (p[0] + v[0] * tf, p[1] + v[1] * tf)
        if math.hypot(land[0] - pot_xy[0], land[1] - pot_xy[1]) > cfg["pot_r"] - cfg["plug_r"]:
            fails.append("missed_pot")
    elif "miss" not in fails:
        fails.append("never_released")
    # dataset frames at REC_HZ: state = joints + gripper, action = state one frame later
    step = max(1, int(round(1 / (REC_HZ * DT))))
    sel = rows[::step]
    for a_, b_ in zip(sel, sel[1:] + sel[-1:]):
        frames.append({"t": round(a_["t"], 4), "state": [round(x, 5) for x in a_["q"] + [a_["grip"]]],
                       "action": [round(x, 5) for x in b_["q"] + [b_["grip"]]]})
    return {"ok": not fails, "fail": ",".join(fails) or None, "rows": rows, "frames": frames,
            "land": land, "min_margin": None if min_margin == float("inf") else min_margin,
            "peak_tau": peak_tau, "peak_qd": peak_qd, "duration": t, "info": info}


def episode_cfg(base, rng, vary):
    c = dict(base)
    if vary:
        c["speed"] = base["speed"] * math.exp(rng.gauss(0, base["speed_sd"]))
    return c


def run(args):
    base = {"speed": args.speed, "speed_sd": args.speed_sd, "jitter": args.jitter, "grasp_z_sd": args.grasp_z_sd,
            "plug_mass": args.plug_mass, "plug_h": 0.03, "plug_r": 0.012, "mu": args.mu,
            "grip_force": args.grip_force, "crush": args.crush, "safety": 1.5, "jaw_slack": 0.008,
            "pot_h": 0.06, "pot_r": 0.035, "release_h": args.release_h}
    rng = random.Random(args.seed)
    eps = []
    for e in range(args.episodes):
        seed_xy = (rng.uniform(0.14, 0.22), rng.uniform(-0.12, -0.04))
        pot_xy = (rng.uniform(0.15, 0.22), rng.uniform(0.05, 0.12))
        c = episode_cfg(base, rng, args.episodes > 1 and not args.no_vary)
        r = simulate(seed_xy, pot_xy, c, rng)
        r.update({"episode": e, "seed_xy": seed_xy, "pot_xy": pot_xy, "speed": c["speed"]})
        eps.append(r)
    return eps


def summary(eps):
    okn = sum(1 for e in eps if e["ok"])
    fails = {}
    for e in eps:
        for f in (e["fail"] or "").split(","):
            if f:
                k = f.split(":")[0]; fails[k] = fails.get(k, 0) + 1
    margins = [e["min_margin"] for e in eps if e.get("min_margin") is not None]
    return {"episodes": len(eps), "success": okn, "rate": okn / max(1, len(eps)), "fail_counts": fails,
            "min_grip_margin_N": min(margins) if margins else None,
            "peak_tau_Nm": max((max(e["peak_tau"]) for e in eps if e.get("peak_tau")), default=None),
            "peak_joint_speed": max((e["peak_qd"] for e in eps if e.get("peak_qd") is not None), default=None)}


def write_png(path, eps, W=800, H=480):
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
    def circ(cx, cy, r, c):
        for k in range(64):
            a0, a1 = 2 * math.pi * k / 64, 2 * math.pi * (k + 1) / 64
            line(cx + r * math.cos(a0), cy + r * math.sin(a0), cx + r * math.cos(a1), cy + r * math.sin(a1), c)
    def dot(cx, cy, r, c):
        for y in range(-r, r + 1):
            for x in range(-r, r + 1):
                if x * x + y * y <= r * r: px(cx + x, cy + y, c)
    grey, green, red, white, amber = b"\x55\x5c\x66", b"\x4c\xb8\x7a", b"\xd0\x50\x50", b"\xf2\xf2\xf2", b"\xe0\xb0\x40"
    # left: top-down (x forward up, y left), 1 m = 1300 px, base at (200, 400)
    S = 1000; bx, by = 210, 400
    tdx = lambda x, y: (bx - y * S, by - x * S)
    dot(bx, by, 6, grey)
    for e in eps:
        c = green if e["ok"] else red
        sx, sy = tdx(*e["seed_xy"]); dot(sx, sy, 3, c)
        ppx, ppy = tdx(*e["pot_xy"]); circ(ppx, ppy, 0.035 * S, grey)
        if e.get("land"):
            lx, ly = tdx(*e["land"]); dot(lx, ly, 2, c); line(sx, sy, lx, ly, b"\x33\x38\x40")
    # right top: side view of episode 0 arm at keyframes
    e0 = next((e for e in eps if e["rows"]), None)
    ox, oy, s2 = 480, 235, 620
    line(430, oy, 780, oy, grey)
    if e0:
        rows = e0["rows"]
        for j in range(0, len(rows), max(1, len(rows) // 8)):
            q = rows[j]["q"]; t1 = q[1]; t2 = t1 + q[2]; t3 = t2 + q[3]
            pts = [(0, H_SH)]
            for L, th in ((L1, t1), (L2, t2), (L3, t3)):
                pts.append((pts[-1][0] + L * math.cos(th), pts[-1][1] + L * math.sin(th)))
            col = amber if rows[j]["carried"] else white
            for a, b in zip(pts, pts[1:]):
                line(ox + a[0] * s2, oy - a[1] * s2, ox + b[0] * s2, oy - b[1] * s2, col, 2)
        # right bottom: grip margin trace (N) for episode 0, 0..cap
        T = rows[-1]["t"]; mx = max([r["margin"] or 0 for r in rows] + [0.1])
        line(430, 450, 780, 450, grey); line(430, 260, 430, 450, grey)
        pv = None
        for r in rows:
            if r["margin"] is not None:
                p = (430 + 350 * r["t"] / T, 450 - 180 * r["margin"] / mx)
                if pv: line(pv[0], pv[1], p[0], p[1], green if r["margin"] > 0 else red, 2)
                pv = p
            else:
                pv = None
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def self_test():
    res = []
    def chk(name, cond): res.append((name, bool(cond)))
    rng = random.Random(1); worst = 0.0; n = 0
    for _ in range(300):
        p = (rng.uniform(0.12, 0.25), rng.uniform(-0.15, 0.15), rng.uniform(0.0, 0.15))
        q = ik(p)
        if q:
            pp, pitch = fk(q); n += 1
            worst = max(worst, math.dist(p, pp), abs(pitch + math.pi / 2))
    chk("ik_fk_roundtrip %.1e on %d" % (worst, n), worst < 1e-9 and n > 200)
    chk("unreachable_returns_none", ik((0.6, 0, 0.1)) is None)
    q = ik((0.2, 0.0, 0.05)); e = 1e-6
    # gravity torque = gradient of potential energy (shoulder)
    def pe(qq):
        t1 = qq[1]; t2 = t1 + qq[2]; t3 = t2 + qq[3]
        z1 = L1 * math.sin(t1); z2 = z1 + L2 * math.sin(t2); z3 = z2 + L3 * math.sin(t3)
        return G * (M1 * z1 / 2 + M2 * (z1 + z2) / 2 + M3 * z3)
    qa = list(q); qb = list(q); qa[1] += e; qb[1] -= e
    chk("gravity_torque_matches_PE_gradient", abs((pe(qa) - pe(qb)) / (2 * e) - gravity_torque(q, 0)[0]) < 1e-6)
    chk("minjerk_endpoints", minjerk(0) == 0 and abs(minjerk(1) - 1) < 1e-12 and abs(minjerk(0.5) - 0.5) < 1e-12)
    base = dict(speed=1.0, speed_sd=0, jitter=0.0, grasp_z_sd=0.0, plug_mass=0.02, plug_h=0.03, plug_r=0.012,
                mu=0.5, grip_force=1.5, crush=3.0, safety=1.5, jaw_slack=0.008, pot_h=0.06, pot_r=0.035, release_h=0.02)
    r = simulate((0.18, -0.08), (0.18, 0.08), base, random.Random(0))
    chk("nominal_episode_succeeds", r["ok"])
    static = 2 * 0.5 * 1.5 - 0.02 * G * 1.5
    chk("grip_margin_below_static %.3f<=%.3f" % (r["min_margin"], static), 0 < r["min_margin"] <= static + 1e-9)
    weak = dict(base, grip_force=0.2)
    chk("weak_grip_slips", "slip" in (simulate((0.18, -0.08), (0.18, 0.08), weak, random.Random(0))["fail"] or ""))
    chk("crush_flagged", "crush" in (simulate((0.18, -0.08), (0.18, 0.08), dict(base, grip_force=4.0), random.Random(0))["fail"] or ""))
    fast = dict(base, speed=6.0)
    rf = simulate((0.18, -0.08), (0.18, 0.08), fast, random.Random(0))
    chk("fast_operator_caught", not rf["ok"])
    high = dict(base, grasp_z_sd=0.0)
    rh = simulate((0.18, -0.08), (0.18, 0.08), dict(high, plug_h=0.03), random.Random(0))
    chk("frames_30hz_state_action_dim7", len(rh["frames"]) > 30 and len(rh["frames"][0]["state"]) == 6 and len(rh["frames"][0]["action"]) == 6)
    for n_, ok in res:
        print(("PASS " if ok else "FAIL ") + n_)
    print("%d/%d" % (sum(ok for _, ok in res), len(res)))
    return all(ok for _, ok in res)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--episodes", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--speed", type=float, default=1.0, help="operator speed scale (1 = nominal)")
    ap.add_argument("--speed-sd", type=float, default=0.25, help="log-normal sd of operator speed")
    ap.add_argument("--jitter", type=float, default=0.003, help="waypoint xy jitter sd (m)")
    ap.add_argument("--grasp-z-sd", type=float, default=0.004, help="grasp height error sd (m)")
    ap.add_argument("--plug-mass", type=float, default=0.02)
    ap.add_argument("--mu", type=float, default=0.5)
    ap.add_argument("--grip-force", type=float, default=1.5, help="per-finger normal force (N)")
    ap.add_argument("--crush", type=float, default=3.0, help="max per-finger force before plug damage (N)")
    ap.add_argument("--release-h", type=float, default=0.02)
    ap.add_argument("--min-success", type=float, default=0.7)
    ap.add_argument("--no-vary", action="store_true")
    ap.add_argument("--png"); ap.add_argument("--jsonl", help="write dataset episodes (one frame per line)")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return 0 if self_test() else 1
    if a.episodes < 1 or a.speed <= 0 or a.mu <= 0 or a.grip_force < 0 or a.plug_mass <= 0:
        print("bad input", file=sys.stderr); return 2
    eps = run(a); s = summary(eps)
    print(json.dumps(s, indent=1))
    for e in eps[:10]:
        print("ep %2d speed %.2f %s%s" % (e["episode"], e["speed"], "OK " if e["ok"] else "FAIL ", e["fail"] or ""))
    if a.png:
        write_png(a.png, eps); print("wrote", a.png)
    if a.jsonl:
        with open(a.jsonl, "w") as f:
            for e in eps:
                for fr in e["frames"]:
                    f.write(json.dumps(dict(fr, episode=e["episode"], success=e["ok"])) + "\n")
        print("wrote", a.jsonl)
    return 0 if s["rate"] >= a.min_success else 1


if __name__ == "__main__":
    sys.exit(main())
