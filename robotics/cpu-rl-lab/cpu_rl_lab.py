#!/usr/bin/env python3
"""cpu-rl-lab: our own small CPU stand-in for the GPU robot-learning workflow (SIM ONLY, original code, MIT).

N planar 2-link arms (vecenv.py) are stepped together with auto-reset, manager-style observations /
rewards / terminations and per-reset domain randomization of link mass and joint friction. Our numpy PPO
(ppo.py) trains a reach-and-settle policy to seedlings planted in plot rows. This is NOT Isaac Lab and runs
no Isaac code; it only mirrors the workflow shape on a CPU so the loop can be tested here.

  python3 cpu_rl_lab.py --self-test
  python3 cpu_rl_lab.py --png previews/cpu_rl_lab.png --json out.json
"""
import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")   # small matrices: BLAS threads only add contention
import argparse, json, math, struct, sys, time, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vecenv as E
import ppo as P

TRAIN_DR = dict(mass=(0.8, 1.2), friction=(0.5, 2.0))
ROBUST = {  # evaluation settings: name -> randomizer ranges
    "nominal (no DR)": dict(mass=(1, 1), friction=(1, 1)),
    "train DR": TRAIN_DR,
    "wide DR": dict(mass=(0.5, 1.5), friction=(0.0, 4.0)),
    "heavy tip x2": dict(mass=(2.0, 2.0), friction=(1, 1)),
}


# --------------------------------------------------------------------------- training
def collect(env, ag, obs, T):
    N, od = env.n, env.obs_dim
    O = np.zeros((T, N, od)); A = np.zeros((T, N, env.act_dim)); LP = np.zeros((T, N)); V = np.zeros((T, N))
    R = np.zeros((T, N)); D = np.zeros((T, N)); NV = np.zeros((T, N)); eps = []
    for t in range(T):
        ag.norm.update(obs)
        a, lp, v = ag.act(obs)
        O[t], A[t], LP[t], V[t] = obs, a, lp, v
        obs, r, term, trunc, info = env.step(a)
        r = r.copy()
        if info:
            idx, tr = info["done_idx"], trunc[info["done_idx"]]
            if tr.any():   # time out is not failure: bootstrap with V(final obs)
                r[idx[tr]] += ag.gamma * ag.value(info["final_obs"][tr])
            eps += list(zip(info["ep_return"], info["success"]))
        R[t], D[t], NV[t] = r, term | trunc, ag.value(obs)
    return obs, (O, A, LP, V, R, D, NV), eps


def train(iters=300, n_envs=64, horizon=64, seed=1, lr=3e-3, lr_end=3e-4, verbose=True, log_every=10):
    env = E.VecReachEnv(n_envs, seed=seed, randomizer=E.Randomizer(**TRAIN_DR))
    ag = P.PPO(env.obs_dim, env.act_dim, seed=seed, lr=lr, gamma=0.98, lam=0.95, epochs=5, minibatches=4)
    obs, curve, t0 = env.observe(), [], time.time()
    window = []
    for it in range(iters):
        f = it / max(1, iters - 1)
        ag.opt_pi.lr = ag.opt_vf.lr = lr + f * (lr_end - lr)
        obs, (O, A, LP, V, R, D, NV), eps = collect(env, ag, obs, horizon)
        adv, ret = P.gae(R, V, NV, D, ag.gamma, ag.lam)
        st = ag.update(O.reshape(-1, env.obs_dim), A.reshape(-1, env.act_dim), LP.ravel(), adv.ravel(), ret.ravel())
        window = (window + eps)[-256:]
        steps = (it + 1) * n_envs * horizon
        if window:
            curve.append((steps, float(np.mean([e[0] for e in window])), float(np.mean([e[1] for e in window]))))
        if verbose and (it + 1) % log_every == 0:
            print(f"  iter {it + 1:4d}  steps {steps:8d}  return {curve[-1][1]:7.2f}  success {curve[-1][2]:.2f}"
                  f"  vloss {st[1]:.2f}  clipfrac {st[2]:.2f}  std {np.exp(ag.log_std).round(2)}  {time.time() - t0:5.1f}s",
                  flush=True)
    return ag, curve, time.time() - t0


# --------------------------------------------------------------------------- controllers
def random_ctrl(rng):
    return lambda env, obs: rng.uniform(-1, 1, (env.n, 2))


def ik(target, q_now):
    """Both elbow solutions of the 2R arm; pick the one closest to the current joint angles."""
    x, y = target[:, 0], target[:, 1]
    c2 = np.clip((x ** 2 + y ** 2 - E.L1 ** 2 - E.L2 ** 2) / (2 * E.L1 * E.L2), -1, 1)
    sols = []
    for sgn in (1, -1):
        q2 = sgn * np.arccos(c2)
        q1 = np.arctan2(y, x) - np.arctan2(E.L2 * np.sin(q2), E.L1 + E.L2 * np.cos(q2))
        sols.append(np.stack([q1, q2], 1))
    wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi
    d = [np.abs(wrap(s - q_now)).sum(1) for s in sols]
    q = np.where((d[0] <= d[1])[:, None], sols[0], sols[1])
    return q_now + wrap(q - q_now)


def scripted_ctrl(kp=(10.0, 6.0), kd=(3.0, 1.2)):
    """IK + joint PD expert (knows the nominal arm, not the randomized one). Gains picked from a 5-point
    sweep on eval seed 7 (not the reported seeds): (6,6)/(1.2,.6) 0.63 ... (10,6)/(3,1.2) 1.00 success."""
    kp, kd = np.array(kp), np.array(kd)
    def f(env, obs):
        qs = ik(env.target, env.dyn.q)
        return (kp * (qs - env.dyn.q) - kd * env.dyn.qd) / env.dyn.tau_max
    return f


def policy_ctrl(ag):
    return lambda env, obs: ag.act(obs, deterministic=True)[0]


def evaluate(ctrl, n_eps=256, seed=123, dr=None, targets="grid", n_envs=64, keep_traj=0):
    """Runs exactly n_eps episodes (fixed horizon) and returns success rate, mean return, median final dist."""
    env = E.VecReachEnv(n_envs, seed=seed, randomizer=E.Randomizer(**(dr or ROBUST["nominal (no DR)"])), targets=targets)
    obs, res, trajs, cur = env.observe(), [], [], [[] for _ in range(min(keep_traj, n_envs))]
    tgt0 = env.target[:len(cur)].copy()
    while len(res) < n_eps:
        for i in range(len(cur)):
            if cur[i] is not None:
                cur[i].append(env.dyn.ee()[i].copy())
        obs, r, term, trunc, info = env.step(ctrl(env, obs))
        if info:
            for k, i in enumerate(info["done_idx"]):
                res.append((info["ep_return"][k], info["success"][k], info["final_dist"][k]))
                if i < len(cur) and cur[i] is not None:
                    trajs.append((tgt0[i], np.array(cur[i]), bool(info["success"][k])))
                    cur[i] = None
    res = np.array(res[:n_eps])
    return {"success": float(res[:, 1].mean()), "return": float(res[:, 0].mean()),
            "median_final_dist_mm": float(np.median(res[:, 2]) * 1000), "trajs": trajs}


# --------------------------------------------------------------------------- throughput
def throughput(ns=(1, 16, 64, 256, 1024), steps=200, ag=None):
    out = {}
    for n in ns:
        env = E.VecReachEnv(n, seed=0, randomizer=E.Randomizer(**TRAIN_DR))
        a = np.zeros((n, 2)); obs = env.observe()
        k = max(20, steps if n <= 256 else steps // 4)
        t0 = time.perf_counter()
        for _ in range(k):
            obs, *_ = env.step(a if ag is None else ag.act(obs)[0])
        out[n] = n * k / (time.perf_counter() - t0)
    return out


# --------------------------------------------------------------------------- MuJoCo cross-check (optional)
def mjcf_arm(m1=1.0, m2=0.8):
    I1, I2 = m1 * E.L1 ** 2 / 12, m2 * E.L2 ** 2 / 12
    return f"""<mujoco><option timestep="0.001" gravity="0 0 0" integrator="RK4"/>
<worldbody><body name="l1"><joint name="j1" type="hinge" axis="0 0 1"/>
<inertial pos="{E.L1 / 2} 0 0" mass="{m1}" diaginertia="1e-6 {I1} {I1}"/>
<body name="l2" pos="{E.L1} 0 0"><joint name="j2" type="hinge" axis="0 0 1"/>
<inertial pos="{E.L2 / 2} 0 0" mass="{m2}" diaginertia="1e-6 {I2} {I2}"/></body></body></worldbody>
<actuator><motor joint="j1"/><motor joint="j2"/></actuator></mujoco>"""


def mujoco_crosscheck(seconds=1.0, seed=5):
    """Same torque sequence (piecewise constant every 20 ms) on our numpy arm (friction off, 1 ms Euler) and
    on MuJoCo (RK4, 1 ms). Returns max joint-angle difference (rad) or None if mujoco is missing."""
    try:
        import mujoco
    except Exception:
        return None
    rng = np.random.default_rng(seed)
    m = mujoco.MjModel.from_xml_string(mjcf_arm()); d = mujoco.MjData(m)
    dyn = E.ArmDynamics(1, b=0.0, c=0.0, dt=0.001, substeps=20)
    q0 = np.array([0.3, 1.1]); d.qpos[:] = q0; dyn.q[0] = q0
    err = 0.0
    for _ in range(int(seconds / 0.02)):
        u = rng.uniform(-1, 1, 2)
        d.ctrl[:] = u * dyn.tau_max
        for _ in range(20):
            mujoco.mj_step(m, d)
        dyn.step(u[None])
        err = max(err, float(np.abs(d.qpos - dyn.q[0]).max()))
    return err


# --------------------------------------------------------------------------- tiny PNG writer (no matplotlib)
GLYPH = dict(zip("0123456789.-% :/()=+X", "75557 26227 71747 71717 55711 74717 74757 71111 75757 75717 00002 "
                 "00700 51245 00000 02020 11244 24442 21112 07070 02720 55255".split()))
GLYPH.update(zip("ABCDEFGHIJKLMNOPQRSTUVWYZ", "25755 65656 74447 65556 74647 74644 74557 55755 72227 11157 55655 "
                 "44447 57755 65555 75557 75744 75571 65655 74717 72222 55557 55552 55775 55222 71247".split()))


def text(img, x, y, s, col, sc=2):
    for ch in s.upper():
        rows = [int(c) for c in GLYPH.get(ch, GLYPH[" "])]
        for r, bits in enumerate(rows):
            for c in range(3):
                if bits >> (2 - c) & 1:
                    img[y + r * sc:y + (r + 1) * sc, x + c * sc:x + (c + 1) * sc] = col
        x += 4 * sc


def line(img, x0, y0, x1, y1, col, th=2):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    xs, ys = np.linspace(x0, x1, n).round().astype(int), np.linspace(y0, y1, n).round().astype(int)
    H, W = img.shape[:2]
    for dx in range(th):
        for dy in range(th):
            img[np.clip(ys + dy, 0, H - 1), np.clip(xs + dx, 0, W - 1)] = col


def rect(img, x0, y0, x1, y1, col):
    img[max(0, int(min(y0, y1))):max(0, int(max(y0, y1))), max(0, int(min(x0, x1))):max(0, int(max(x0, x1)))] = col


def write_png(path, img):
    H, W = img.shape[:2]
    raw = b"".join(b"\x00" + img[y].astype(np.uint8).tobytes() for y in range(H))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
                ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b""))


def frame(img, x0, y0, w, h, title):
    img[y0:y0 + h, x0:x0 + w] = (250, 250, 246)
    img[y0, x0:x0 + w] = img[y0 + h - 1, x0:x0 + w] = (150, 150, 150)
    img[y0:y0 + h, x0] = img[y0:y0 + h, x0 + w - 1] = (150, 150, 150)
    text(img, x0 + 6, y0 + 6, title, (30, 30, 30))


BLUE, ORANGE, GREEN, GREY, RED = (40, 110, 220), (220, 120, 30), (40, 150, 70), (120, 120, 120), (200, 50, 50)


def render(path, curve, base, robust, trajs):
    W, H = 1200, 720
    img = np.full((H, W, 3), 255, np.uint8)
    text(img, 12, 10, "CPU-RL-LAB: NUMPY PPO ON 64 BATCHED 2-LINK ARMS - SEEDLING REACH (SIM ONLY)", (20, 20, 20), 3)
    # learning curve: success vs steps
    x0, y0, w, h = 12, 50, 580, 320
    frame(img, x0, y0, w, h, "TRAIN SUCCESS (BLUE, LINES AT 50/100%) + RETURN (ORANGE)")
    s = np.array(curve)
    X = lambda v: x0 + 8 + v / s[-1, 0] * (w - 16)
    Ys = lambda v: y0 + h - 8 - v * (h - 40)
    rmin, rmax = s[:, 1].min(), s[:, 1].max()
    Yr = lambda v: y0 + h - 8 - (v - rmin) / (rmax - rmin + 1e-9) * (h - 40)
    for i in range(len(s) - 1):
        line(img, X(s[i, 0]), Yr(s[i, 1]), X(s[i + 1, 0]), Yr(s[i + 1, 1]), ORANGE)
        line(img, X(s[i, 0]), Ys(s[i, 2]), X(s[i + 1, 0]), Ys(s[i + 1, 2]), BLUE)
    for lvl in (0.5, 1.0):
        img[int(Ys(lvl)), x0 + 8:x0 + w - 8:4] = GREY
    text(img, x0 + w - 150, y0 + h - 24, f"{s[-1, 0] / 1e6:.2f}M STEPS", (30, 30, 30))
    # bars: baselines and robustness
    x0b, wb = 610, 578
    frame(img, x0b, y0, wb, h, "HELD-OUT SUCCESS: POLICY / SCRIPTED IK-PD / RANDOM")
    groups = list(robust.keys())
    gw = (wb - 30) / len(groups)
    for gi, g in enumerate(groups):
        for k, (key, col) in enumerate((("policy", BLUE), ("scripted", GREEN), ("random", GREY))):
            v = robust[g][key]["success"]
            bx = x0b + 15 + gi * gw + 10 + k * (gw - 20) / 3
            rect(img, bx, y0 + h - 40, bx + (gw - 20) / 3 - 4, y0 + h - 40 - v * (h - 90), col)
            text(img, int(bx), int(y0 + h - 52 - v * (h - 90)), f"{round(v * 100)}", (30, 30, 30), 2)
        text(img, int(x0b + 15 + gi * gw + 8), y0 + h - 30, g.replace(" (NO DR)", "").replace("(", "").replace(")", "")[:14], (30, 30, 30), 2)
    # top-down rollouts
    y1, h1 = 385, 325
    for pi, (name, tl) in enumerate(trajs.items()):
        xp = 12 + pi * 395
        frame(img, xp, y1, 385, h1, f"{name} ROLLOUTS (TOP-DOWN PLOT)")
        sub = img[y1 + 22:y1 + h1 - 2, xp + 2:xp + 383]        # draw in a view so lines clip at the frame
        cx, cy, sc = 190, (h1 - 24) // 2, 160
        Px = lambda p: (cx + p[0] * sc, cy - p[1] * sc)
        for p in E.SEEDLINGS:
            u, v = Px(p); rect(sub, u - 2, v - 2, u + 3, v + 3, (90, 160, 90))
        rect(sub, cx - 5, cy - 5, cx + 5, cy + 5, (60, 60, 60))
        for tgt, tr, ok in tl[:8]:
            col = BLUE if ok else RED
            for i in range(len(tr) - 1):
                a, b = Px(tr[i]), Px(tr[i + 1])
                line(sub, a[0], a[1], b[0], b[1], col, 1)
            u, v = Px(tgt); rect(sub, u - 4, v - 4, u + 5, v + 5, (20, 120, 20))
    write_png(path, img)


# --------------------------------------------------------------------------- run
def run(args):
    ag, curve, t_train = train(args.iters, args.n_envs, args.horizon, args.seed)
    ctrls = {"policy": policy_ctrl(ag), "scripted": scripted_ctrl(), "random": random_ctrl(np.random.default_rng(9))}
    robust, trajs = {}, {}
    for g, dr in ROBUST.items():
        robust[g] = {}
        for k, c in ctrls.items():
            r = evaluate(c, n_eps=args.eval_eps, seed=1000, dr=dr, targets="jitter", keep_traj=8 if g == "train DR" else 0)
            if g == "train DR":
                trajs[k.upper()] = r["trajs"]
            r.pop("trajs")
            robust[g][k] = r
    grid = {k: evaluate(c, n_eps=args.eval_eps, seed=2000, dr=TRAIN_DR, targets="grid") for k, c in ctrls.items()}
    for v in grid.values():
        v.pop("trajs")
    tp_env = throughput()
    tp_pol = throughput(ns=(1, 64, 256), ag=ag)
    mj = mujoco_crosscheck()
    out = {"train_seconds": t_train, "train_steps": curve[-1][0], "curve": curve, "robust_heldout": robust,
           "grid_targets_trainDR": grid, "env_steps_per_s": tp_env, "env_plus_policy_steps_per_s": tp_pol,
           "mujoco_max_joint_err_rad": mj}
    return ag, out, trajs


def report(out):
    L = [f"train: {out['train_steps']} env steps in {out['train_seconds']:.1f} s "
         f"({out['train_steps'] / out['train_seconds']:.0f} steps/s incl. PPO updates)",
         "learning curve (env steps: mean return / success of the last 256 finished episodes):"]
    c = out["curve"]
    for i in sorted(set([0, len(c) // 8, len(c) // 4, len(c) // 2, 3 * len(c) // 4, len(c) - 1])):
        L.append(f"  {c[i][0]:8d}: return {c[i][1]:7.2f}  success {c[i][2]:.2f}")
    L.append("held-out off-grid seedlings, 256 episodes each: success / mean return / median final dist (mm)")
    for g, d in out["robust_heldout"].items():
        L.append(f"  {g:16s} " + "  ".join(f"{k} {v['success']:.2f}/{v['return']:6.1f}/{v['median_final_dist_mm']:5.0f}"
                                          for k, v in d.items()))
    L.append("grid seedlings, train DR: " + "  ".join(f"{k} {v['success']:.2f}" for k, v in out["grid_targets_trainDR"].items()))
    L.append("CPU env steps/s (N envs, zero action): " + "  ".join(f"N={n}: {v:,.0f}" for n, v in out["env_steps_per_s"].items()))
    L.append("CPU env+policy steps/s (sampling): " + "  ".join(f"N={n}: {v:,.0f}" for n, v in out["env_plus_policy_steps_per_s"].items()))
    mj = out["mujoco_max_joint_err_rad"]
    L.append("dynamics vs MuJoCo (friction off, same torques, 1 s): " +
             ("mujoco not installed" if mj is None else f"max joint-angle diff {mj:.2e} rad"))
    return "\n".join(L)


# --------------------------------------------------------------------------- self-test
def self_test(verbose=True):
    rng = np.random.default_rng(0)
    res = []
    def ck(name, ok, info=""):
        res.append(ok)
        if verbose:
            print(f"  [{'ok' if ok else 'FAIL'}] {name} {info}")
    # 1 vectorized env == single envs stepped one by one
    N = 6
    vec = E.VecReachEnv(N, seed=3, randomizer=E.Randomizer(**TRAIN_DR))
    singles = []
    for i in range(N):
        s = E.VecReachEnv(1, seed=99); s.dyn.q[:] = vec.dyn.q[i]; s.dyn.qd[:] = vec.dyn.qd[i]
        s.dyn.m[:] = vec.dyn.m[i]; s.dyn.b[:] = vec.dyn.b[i]; s.dyn.c[:] = vec.dyn.c[i]; s.target[:] = vec.target[i]
        singles.append(s)
    acts = rng.uniform(-1, 1, (50, N, 2)); err = 0
    for a in acts:
        ov, rv, *_ = vec.step(a)
        for i, s in enumerate(singles):
            o1, r1, *_ = s.step(a[i:i + 1])
            err = max(err, np.abs(o1[0] - ov[i]).max(), abs(r1[0] - rv[i]))
    ck("vectorized env == single-env stepping", err < 1e-12, f"max diff {err:.1e}")
    # 2 auto-reset + final obs
    env = E.VecReachEnv(4, seed=1, max_steps=5)
    for _ in range(4):
        env.step(np.zeros((4, 2)))
    obs, r, term, trunc, info = env.step(np.zeros((4, 2)))
    ck("auto-reset on time out", trunc.all() and (env.t == 0).all() and info["final_obs"].shape == (4, 10))
    # 3 energy: no friction, no torque -> kinetic energy conserved
    d = E.ArmDynamics(3, b=0, c=0, dt=0.0005, substeps=1); d.q[:] = rng.normal(size=(3, 2)); d.qd[:] = rng.normal(size=(3, 2))
    def ke():
        a, bb, dd = d.mass_terms(d.q); c2 = np.cos(d.q[:, 1])
        return 0.5 * ((a + 2 * bb * c2) * d.qd[:, 0] ** 2 + 2 * (dd + bb * c2) * d.qd[:, 0] * d.qd[:, 1] + dd * d.qd[:, 1] ** 2)
    k0 = ke()
    for _ in range(2000):
        d.step(np.zeros((3, 2)))
    ck("free arm conserves kinetic energy", np.abs(ke() / k0 - 1).max() < 0.01, f"drift {np.abs(ke() / k0 - 1).max():.1e}")
    # 4 GAE vs hand computation
    rew = np.array([[1.0], [0.0], [2.0]]); val = np.array([[0.5], [0.2], [0.1]]); nv = np.array([[0.2], [0.1], [9.0]])
    done = np.array([[0.0], [0.0], [1.0]]); g, l = 0.9, 0.8
    d2 = 2.0 - 0.1; d1 = 0.0 + g * 0.1 - 0.2; d0 = 1.0 + g * 0.2 - 0.5
    hand = [d0 + g * l * (d1 + g * l * d2), d1 + g * l * d2, d2]
    adv, _ = P.gae(rew, val, nv, done, g, l)
    ck("GAE matches hand computation", np.allclose(adv[:, 0], hand), f"{adv[:, 0].round(4)}")
    # 5 PPO loss gradient vs finite difference
    n = 7; mu = rng.normal(size=(n, 2)); ls = np.array([-0.3, 0.2]); a = mu + rng.normal(size=(n, 2)) * 0.7
    lo = P.logp_gauss(a, mu, ls) + rng.normal(0, 0.1, n); adv = rng.normal(size=n)
    _, gmu, gls, _ = P.ppo_policy_loss(mu, ls, a, lo, adv, 0.2, 0.01)
    eps, fd = 1e-6, np.zeros_like(mu)
    for idx in np.ndindex(mu.shape):
        m1, m2 = mu.copy(), mu.copy(); m1[idx] += eps; m2[idx] -= eps
        fd[idx] = (P.ppo_policy_loss(m1, ls, a, lo, adv, 0.2, 0.01)[0] - P.ppo_policy_loss(m2, ls, a, lo, adv, 0.2, 0.01)[0]) / (2 * eps)
    fdl = np.array([(P.ppo_policy_loss(mu, ls + eps * e, a, lo, adv, 0.2, 0.01)[0] -
                     P.ppo_policy_loss(mu, ls - eps * e, a, lo, adv, 0.2, 0.01)[0]) / (2 * eps) for e in np.eye(2)])
    e5 = max(np.abs(fd - gmu).max(), np.abs(fdl - gls).max())
    ck("PPO clipped-loss gradient == finite difference", e5 < 1e-6, f"max diff {e5:.1e}")
    # 6 MLP backprop vs finite difference
    net = P.MLP([3, 5, 2], rng); x = rng.normal(size=(4, 3)); w = rng.normal(size=(4, 2))
    net.forward(x); grads = net.backward(w); W = net.W[0]; i, j = 1, 2
    W[i, j] += eps; lp = (net.forward(x) * w).sum(); W[i, j] -= 2 * eps; lm = (net.forward(x) * w).sum(); W[i, j] += eps
    ck("MLP backprop == finite difference", abs((lp - lm) / (2 * eps) - grads[0][i, j]) < 1e-6)
    # 7 scripted IK reaches the seedlings on the nominal arm
    ok_ik = np.allclose(E.VecReachEnv(1).dyn.ee(ik(E.SEEDLINGS, np.zeros((len(E.SEEDLINGS), 2)))), E.SEEDLINGS, atol=1e-9)
    ck("IK solution lands on every grid seedling", ok_ik)
    # 8 domain randomization actually varies mass / friction
    env = E.VecReachEnv(64, seed=0, randomizer=E.Randomizer((0.5, 1.5), (0.0, 4.0)))
    ck("domain randomization draws per-env mass/friction", env.dyn.m.std(0).min() > 0.1 and env.dyn.b.std() > 0.02)
    # 9 short training improves return
    _, curve, _ = train(iters=40, n_envs=32, horizon=64, seed=2, verbose=False)
    ck("40 PPO iterations improve return", curve[-1][1] > curve[0][1] + 10, f"{curve[0][1]:.1f} -> {curve[-1][1]:.1f}")
    # 10 MuJoCo agrees with our arm dynamics (skipped if missing)
    mj = mujoco_crosscheck()
    ck("numpy arm dynamics == MuJoCo (friction off)", mj is None or mj < 5e-3, "skipped" if mj is None else f"{mj:.1e} rad")
    n_ok = sum(res)
    print(f"self-test: {n_ok}/{len(res)} passed")
    return n_ok == len(res)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--iters", type=int, default=300)
    ap.add_argument("--n-envs", type=int, default=64)
    ap.add_argument("--horizon", type=int, default=64)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--eval-eps", type=int, default=256)
    ap.add_argument("--png")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if a.self_test:
        return 0 if self_test() else 1
    ag, out, trajs = run(a)
    print(report(out))
    if a.png:
        render(a.png, out["curve"], None, out["robust_heldout"], trajs)
        print("wrote", a.png)
    if a.json:
        with open(a.json, "w") as f:
            json.dump(out, f, indent=1, default=float)
    return 0


if __name__ == "__main__":
    sys.exit(main())
