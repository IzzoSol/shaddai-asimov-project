#!/usr/bin/env python3
"""LeRobot-style dataset export + CPU behavior-cloning policy for the SO-ARM100 seedling task (SIM ONLY).

Original code (MIT). Pipeline:
  1. generate varied demos with ../so-arm-grasp/so_arm_grasp.py (kinematic grasp physics sim)
  2. export them in a LeRobot v2-style folder layout (meta/info.json, meta/episodes.jsonl,
     meta/tasks.jsonl, meta/stats.json, data/chunk-000/episode_NNNNNN.jsonl) and validate it
  3. train a small numpy MLP (state + task context + time -> next joint/gripper target),
     using only successful demos
  4. roll the policy out closed-loop on held-out layouts and score grasp / place with the
     same tolerances the demo sim uses; compare against a "replay the nearest demo" baseline
Needs numpy only. Parquet is written instead of JSONL only if pyarrow is installed.
"""
import argparse, json, math, os, random, struct, sys, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "so-arm-grasp"))
import so_arm_grasp as sim  # noqa: E402

FPS = sim.REC_HZ
TASK = "Pick the seedling plug and place it in the pot."
HORIZON = 1  # frames of look-ahead in the training target (5 was tried: 1/30, worse)
NAMES = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
TOL = {"plug_h": 0.03, "plug_r": 0.012, "jaw_slack": 0.008, "pot_h": 0.06, "pot_r": 0.035}


# ---------------- demos ----------------
def demos(n, seed, **kw):
    a = argparse.Namespace(episodes=n, seed=seed, speed=1.0, speed_sd=0.25, jitter=0.003, grasp_z_sd=0.004,
                           plug_mass=0.02, mu=0.5, grip_force=1.5, crush=3.0, release_h=0.02, no_vary=False)
    for k, v in kw.items():
        setattr(a, k, v)
    return sim.run(a)


# ---------------- LeRobot-style export ----------------
def export(eps, root):
    os.makedirs(os.path.join(root, "meta"), exist_ok=True)
    os.makedirs(os.path.join(root, "data", "chunk-000"), exist_ok=True)
    try:
        import pyarrow as pa, pyarrow.parquet as pq  # optional
    except ImportError:
        pa = None
    ext = "parquet" if pa else "jsonl"
    allst, allac, idx, metas = [], [], 0, []
    for ei, e in enumerate(eps):
        rows = []
        for fi, f in enumerate(e["frames"]):
            rows.append({"observation.state": f["state"], "action": f["action"],
                         "observation.environment_state": list(e["seed_xy"]) + list(e["pot_xy"]),
                         "timestamp": round(fi / FPS, 6), "frame_index": fi, "episode_index": ei,
                         "index": idx, "task_index": 0, "next.success": bool(e["ok"] and fi == len(e["frames"]) - 1)})
            idx += 1
            allst.append(f["state"]); allac.append(f["action"])
        path = os.path.join(root, "data", "chunk-000", "episode_%06d.%s" % (ei, ext))
        if pa:
            pq.write_table(pa.Table.from_pylist(rows), path)
        else:
            with open(path, "w") as fh:
                fh.writelines(json.dumps(r) + "\n" for r in rows)
        metas.append({"episode_index": ei, "tasks": [TASK], "length": len(rows), "success": bool(e["ok"]),
                      "fail": e["fail"]})
    with open(os.path.join(root, "meta", "episodes.jsonl"), "w") as fh:
        fh.writelines(json.dumps(m) + "\n" for m in metas)
    with open(os.path.join(root, "meta", "tasks.jsonl"), "w") as fh:
        fh.write(json.dumps({"task_index": 0, "task": TASK}) + "\n")
    st, ac = np.array(allst), np.array(allac)
    stats = {k: {"mean": v.mean(0).tolist(), "std": v.std(0).tolist(), "min": v.min(0).tolist(), "max": v.max(0).tolist()}
             for k, v in (("observation.state", st), ("action", ac))}
    with open(os.path.join(root, "meta", "stats.json"), "w") as fh:
        json.dump(stats, fh, indent=1)
    info = {"codebase_version": "v2.0-style (not produced by the lerobot package)", "robot_type": "so100-sim",
            "fps": FPS, "total_episodes": len(eps), "total_frames": idx, "total_tasks": 1, "chunks_size": 1000,
            "total_chunks": 1, "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}." + ext,
            "features": {"observation.state": {"dtype": "float32", "shape": [6], "names": NAMES},
                         "action": {"dtype": "float32", "shape": [6], "names": NAMES},
                         "observation.environment_state": {"dtype": "float32", "shape": [4],
                                                           "names": ["seed_x", "seed_y", "pot_x", "pot_y"]},
                         "timestamp": {"dtype": "float32", "shape": [1]}, "frame_index": {"dtype": "int64", "shape": [1]},
                         "episode_index": {"dtype": "int64", "shape": [1]}, "index": {"dtype": "int64", "shape": [1]},
                         "task_index": {"dtype": "int64", "shape": [1]}, "next.success": {"dtype": "bool", "shape": [1]}}}
    with open(os.path.join(root, "meta", "info.json"), "w") as fh:
        json.dump(info, fh, indent=1)
    return info


def validate(root):
    """Re-read the export and check the layout invariants. Returns list of problems (empty = ok)."""
    bad = []
    info = json.load(open(os.path.join(root, "meta", "info.json")))
    eps = [json.loads(l) for l in open(os.path.join(root, "meta", "episodes.jsonl"))]
    if len(eps) != info["total_episodes"]:
        bad.append("episode count")
    total, nxt = 0, 0
    for m in eps:
        p = os.path.join(root, info["data_path"].format(episode_chunk=0, episode_index=m["episode_index"]))
        if not os.path.exists(p):
            bad.append("missing " + p); continue
        if p.endswith(".jsonl"):
            rows = [json.loads(l) for l in open(p)]
        else:
            import pyarrow.parquet as pq
            rows = pq.read_table(p).to_pylist()
        if len(rows) != m["length"]:
            bad.append("length ep%d" % m["episode_index"])
        for fi, r in enumerate(rows):
            if r["frame_index"] != fi or r["index"] != nxt or r["episode_index"] != m["episode_index"]:
                bad.append("index ep%d f%d" % (m["episode_index"], fi)); break
            if abs(r["timestamp"] - fi / info["fps"]) > 1e-6:
                bad.append("timestamp ep%d" % m["episode_index"]); break
            for k in ("observation.state", "action", "observation.environment_state"):
                if len(r[k]) != info["features"][k]["shape"][0]:
                    bad.append("shape %s" % k); break
            nxt += 1
        total += len(rows)
    if total != info["total_frames"]:
        bad.append("frame total")
    return bad


# ---------------- behavior cloning ----------------
def features(state, env, t):
    s = np.asarray(state, float)
    return np.concatenate([s, np.asarray(env, float) * 5.0, [t / 3.0, math.sin(2 * t), math.cos(2 * t)]])


def dataset(eps):
    X, Y = [], []
    for e in eps:
        if not e["ok"]:
            continue  # learn only from demos that placed the seedling
        env = list(e["seed_xy"]) + list(e["pot_xy"])
        fr = e["frames"]
        for fi, f in enumerate(fr):
            # target = state HORIZON frames ahead (a short action chunk); less noisy than a 1-frame delta
            X.append(features(f["state"], env, fi / FPS))
            Y.append(np.subtract(fr[min(fi + HORIZON, len(fr) - 1)]["state"], f["state"]))
    return np.array(X), np.array(Y)


class MLP:
    def __init__(self, nin, nout, h=96, seed=0):
        r = np.random.default_rng(seed)
        self.W = [r.normal(0, 1 / math.sqrt(nin), (nin, h)), r.normal(0, 1 / math.sqrt(h), (h, h)),
                  r.normal(0, 0.1 / math.sqrt(h), (h, nout))]
        self.b = [np.zeros(h), np.zeros(h), np.zeros(nout)]

    def fwd(self, X):
        h1 = np.tanh(X @ self.W[0] + self.b[0]); h2 = np.tanh(h1 @ self.W[1] + self.b[1])
        return h2 @ self.W[2] + self.b[2], (X, h1, h2)

    def fit(self, X, Y, steps=3000, lr=3e-3, batch=256, seed=0):
        self.xm, self.xs = X.mean(0), X.std(0) + 1e-6
        self.ym, self.ys = Y.mean(0), Y.std(0) + 1e-6
        Xn, Yn = (X - self.xm) / self.xs, (Y - self.ym) / self.ys
        P = self.W + self.b; m = [np.zeros_like(p) for p in P]; v = [np.zeros_like(p) for p in P]
        r = np.random.default_rng(seed); hist = []
        for it in range(1, steps + 1):
            i = r.integers(0, len(Xn), batch)
            out, (x, h1, h2) = self.fwd(Xn[i]); d = 2 * (out - Yn[i]) / out.size
            gW2 = h2.T @ d; gb2 = d.sum(0); d2 = (d @ self.W[2].T) * (1 - h2 ** 2)
            gW1 = h1.T @ d2; gb1 = d2.sum(0); d1 = (d2 @ self.W[1].T) * (1 - h1 ** 2)
            gW0 = x.T @ d1; gb0 = d1.sum(0)
            G = [gW0, gW1, gW2, gb0, gb1, gb2]
            a = lr * (0.1 if it > 0.8 * steps else 1.0)
            for k, (p, g) in enumerate(zip(P, G)):
                m[k] = 0.9 * m[k] + 0.1 * g; v[k] = 0.999 * v[k] + 0.001 * g * g
                p -= a * (m[k] / (1 - 0.9 ** it)) / (np.sqrt(v[k] / (1 - 0.999 ** it)) + 1e-8)
            if it % 50 == 0 or it == 1:
                hist.append(float(np.mean((self.fwd(Xn)[0] - Yn) ** 2)))
        return hist

    def act(self, state, env, t):
        x = (features(state, env, t) - self.xm) / self.xs
        return np.asarray(state) + (self.fwd(x[None])[0][0] * self.ys + self.ym) / HORIZON


def score_traj(states, seed_xy, pot_xy):
    """Grasp/place check on a recorded or rolled-out joint+gripper trajectory (same tolerances as the demo sim)."""
    g = [s[5] for s in states]
    ic = next((i for i in range(1, len(g)) if g[i - 1] < 0.5 <= g[i]), None)
    if ic is None:
        return {"ok": False, "fail": "never_closed"}
    p, _ = sim.fk(states[ic][:5])
    lat = math.hypot(p[0] - seed_xy[0], p[1] - seed_xy[1]); zerr = p[2] - TOL["plug_h"] / 2
    if lat > TOL["jaw_slack"] or abs(zerr) > TOL["plug_h"] / 2 - 0.002:
        return {"ok": False, "fail": "miss", "grasp_lat": lat, "grasp_z": zerr}
    io = next((i for i in range(ic + 1, len(g)) if g[i - 1] >= 0.5 > g[i]), None)
    if io is None:
        return {"ok": False, "fail": "never_released", "grasp_lat": lat, "grasp_z": zerr}
    q = sim.fk(states[io][:5])[0]
    pl = math.hypot(q[0] - pot_xy[0], q[1] - pot_xy[1])
    h = q[2] - TOL["pot_h"]
    ok = pl <= TOL["pot_r"] - TOL["plug_r"] and -0.005 <= h <= 0.06
    return {"ok": ok, "fail": None if ok else "missed_pot", "grasp_lat": lat, "grasp_z": zerr, "place_err": pl,
            "release_h": h, "path": [sim.fk(s[:5])[0] for s in states]}


def rollout(policy, env, T=6.0, start=None):
    s = list(start) if start is not None else sim.ik_any((0.16, 0.0, 0.16)) + [0.0]
    states = [s]
    for k in range(int(T * FPS)):
        a = policy.act(s, env, k / FPS)
        d = np.clip(a - np.asarray(s), -sim.JOINT_SPEED / FPS, sim.JOINT_SPEED / FPS)  # servo speed limit
        s = list(np.asarray(s) + d); s[5] = min(1.0, max(0.0, s[5])); states.append(s)
    return states


def nearest_replay(train, env):
    """Baseline: replay the joint trajectory of the training demo whose layout is closest."""
    ok = [e for e in train if e["ok"]]
    e = min(ok, key=lambda e: sum((a - b) ** 2 for a, b in zip(list(e["seed_xy"]) + list(e["pot_xy"]), env)))
    return [f["state"] for f in e["frames"]]


def layouts(n, seed):
    r = random.Random(seed)
    return [((r.uniform(0.14, 0.22), r.uniform(-0.12, -0.04)), (r.uniform(0.15, 0.22), r.uniform(0.05, 0.12)))
            for _ in range(n)]


# ---------------- preview PNG ----------------
def write_png(path, hist, results, W=820, H=420):
    img = np.zeros((H, W, 3), np.uint8); img[:] = (27, 31, 38)
    def line(x0, y0, x1, y1, c):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        xs = np.linspace(x0, x1, n + 1).round().astype(int); ys = np.linspace(y0, y1, n + 1).round().astype(int)
        k = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H); img[ys[k], xs[k]] = c
    def dot(cx, cy, r, c):
        for y in range(-r, r + 1):
            for x in range(-r, r + 1):
                if x * x + y * y <= r * r and 0 <= int(cy + y) < H and 0 <= int(cx + x) < W:
                    img[int(cy + y), int(cx + x)] = c
    grey, green, red, amber, blue = (85, 92, 102), (76, 184, 122), (208, 80, 80), (224, 176, 64), (90, 150, 220)
    # left: loss curve (log scale)
    x0, y0, w, h = 40, 40, 330, 320
    line(x0, y0 + h, x0 + w, y0 + h, grey); line(x0, y0, x0, y0 + h, grey)
    lh = np.log10(np.maximum(hist, 1e-6)); lo, hi = lh.min(), lh.max()
    pts = [(x0 + w * i / (len(lh) - 1), y0 + h - h * (v - lo) / (hi - lo + 1e-9)) for i, v in enumerate(lh)]
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], blue)
    # right: top-down held-out rollouts
    S, bx, by = 1300, 600, 390
    td = lambda x, y: (bx - y * S, by - x * S)
    dot(bx, by, 6, grey)
    for r in results:
        sx, sy = td(*r["seed_xy"]); px_, py_ = td(*r["pot_xy"])
        for k in range(48):
            a0, a1 = 2 * math.pi * k / 48, 2 * math.pi * (k + 1) / 48
            line(px_ + 0.035 * S * math.cos(a0), py_ + 0.035 * S * math.sin(a0),
                 px_ + 0.035 * S * math.cos(a1), py_ + 0.035 * S * math.sin(a1), grey)
        c = green if r["ok"] else red
        trail = r.get("path") or []
        for a, b in zip(trail, trail[1:]):
            pa_, pb_ = td(a[0], a[1]), td(b[0], b[1]); line(pa_[0], pa_[1], pb_[0], pb_[1], amber if r["ok"] else red)
        dot(sx, sy, 3, c)
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(H))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------- main ----------------
def pipeline(n_train=120, n_test=30, steps=3000, seed=11, out=None, png=None, quiet=False):
    train = demos(n_train, seed)
    info = export(train, out) if out else None
    problems = validate(out) if out else []
    X, Y = dataset(train)
    pol = MLP(X.shape[1], Y.shape[1], seed=seed)
    hist = pol.fit(X, Y, steps=steps, seed=seed)
    res, base = [], []
    for sxy, pxy in layouts(n_test, seed + 1000):
        env = list(sxy) + list(pxy)
        r = score_traj(rollout(pol, env), sxy, pxy); r.update(seed_xy=sxy, pot_xy=pxy); res.append(r)
        b = score_traj(nearest_replay(train, env), sxy, pxy); base.append(b)
    fails = {}
    for r in res:
        if r["fail"]:
            fails[r["fail"]] = fails.get(r["fail"], 0) + 1
    gl = [r["grasp_lat"] for r in res if "grasp_lat" in r]; pe = [r["place_err"] for r in res if "place_err" in r]
    rep = {"train_demos": n_train, "used_demos": sum(e["ok"] for e in train), "frames": int(len(X)),
           "export": (info or {}).get("data_path"), "export_problems": problems,
           "final_mse_norm": hist[-1], "policy_success": sum(r["ok"] for r in res), "test_layouts": n_test,
           "policy_fail_counts": fails, "replay_baseline_success": sum(b["ok"] for b in base),
           "median_grasp_lat_mm": round(1000 * float(np.median(gl)), 2) if gl else None,
           "median_place_err_mm": round(1000 * float(np.median(pe)), 2) if pe else None}
    if png:
        write_png(png, hist, res)
    if not quiet:
        print(json.dumps(rep, indent=1))
    return rep


def self_test():
    import tempfile
    ok = 0; n = 0
    def check(name, cond):
        nonlocal ok, n
        n += 1; ok += bool(cond); print(("PASS " if cond else "FAIL ") + name)
    eps = demos(6, 3)
    with tempfile.TemporaryDirectory() as d:
        info = export(eps, d)
        check("export validates", validate(d) == [])
        check("frame total matches", info["total_frames"] == sum(len(e["frames"]) for e in eps))
        # corrupt one file -> validator must notice
        p = os.path.join(d, info["data_path"].format(episode_chunk=0, episode_index=0))
        lines = open(p).read().splitlines()
        open(p, "w").write("\n".join(lines[:-1]) + "\n")
        check("validator catches truncated episode", validate(d) != [])
    good = [e for e in eps if e["ok"]]
    e = good[0]
    sc = score_traj([f["state"] for f in e["frames"]], e["seed_xy"], e["pot_xy"])
    check("scorer passes a successful demo", sc["ok"])
    shifted = [list(s) for s in [f["state"] for f in e["frames"]]]
    for s in shifted:
        s[0] += 0.15  # yaw the whole demo away from the seedling
    check("scorer rejects a shifted demo", not score_traj(shifted, e["seed_xy"], e["pot_xy"])["ok"])
    X, Y = dataset(eps)
    check("dataset uses only successful demos", len(X) == sum(len(e["frames"]) for e in good))
    m = MLP(X.shape[1], Y.shape[1]); h = m.fit(X, Y, steps=400)
    check("training loss drops >5x", h[-1] < h[0] / 5)
    s = rollout(m, list(e["seed_xy"]) + list(e["pot_xy"]), T=1.0)
    sp = max(abs(b - a) for s0, s1 in zip(s, s[1:]) for a, b in zip(s0[:5], s1[:5])) * FPS
    check("rollout respects joint speed limit", sp <= sim.JOINT_SPEED + 1e-9)
    print("%d/%d passed" % (ok, n))
    return ok == n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--train", type=int, default=120); ap.add_argument("--test", type=int, default=30)
    ap.add_argument("--steps", type=int, default=3000); ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--out", help="write LeRobot-style dataset folder here"); ap.add_argument("--png")
    ap.add_argument("--min-success", type=float, default=0.3)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return 0 if self_test() else 1
    r = pipeline(a.train, a.test, a.steps, a.seed, a.out, a.png)
    return 0 if not r["export_problems"] and r["policy_success"] >= a.min_success * a.test else 1


if __name__ == "__main__":
    sys.exit(main())
