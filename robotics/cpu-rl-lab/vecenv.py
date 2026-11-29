"""Batched CPU environment for cpu-rl-lab: N planar 2-link arms stepped together (numpy, SIM ONLY).

Original code, MIT. Layout mirrors the manager-style GPU RL workflow on a tiny scale:
  ArmDynamics          batched manipulator equations M(q) qdd + C(q, qd) + friction = tau
  ObservationManager   named observation terms -> one (N, obs_dim) array, optional noise
  RewardManager        weighted reward terms, per-term episode sums for logging
  TerminationManager   terminated (failure) vs truncated (time out) flags
  Randomizer           per-env link mass and joint friction scales, re-drawn at every reset
  VecReachEnv          step(actions) -> obs, rew, terminated, truncated, info with auto-reset;
                       info["final_obs"] holds the pre-reset obs for value bootstrapping on time out.

Task: a top-down arm at the end of a plot bed reaches to seedlings planted in rows and settles there.
"""
import numpy as np

# --------------------------------------------------------------------------- plot / seedlings
ROWS_X = (0.30, 0.50, 0.70)                 # seedling rows (m from the arm base)
ROW_Y = np.arange(-0.60, 0.601, 0.15)       # planting spacing along each row
L1, L2 = 0.50, 0.40                          # link lengths (m)
R_MIN, R_MAX = 0.18, 0.86                    # usable reach annulus


def seedling_grid():
    pts = np.array([(x, y) for x in ROWS_X for y in ROW_Y])
    r = np.hypot(pts[:, 0], pts[:, 1])
    return pts[(r > R_MIN) & (r < R_MAX)]


SEEDLINGS = seedling_grid()


# --------------------------------------------------------------------------- dynamics
class ArmDynamics:
    """Batched planar 2R arm in the horizontal plane (no gravity). Uniform rods: com at l/2, I = m l^2 / 12.
    Joint friction = viscous b*qd + Coulomb c*tanh(qd/0.05). Semi-implicit Euler substeps."""

    def __init__(self, n, m1=1.0, m2=0.8, b=0.05, c=0.02, tau_max=(3.0, 1.5), dt=0.005, substeps=4):
        self.n, self.dt, self.substeps = n, dt, substeps
        self.m_nom = np.array([m1, m2])
        self.b_nom, self.c_nom = b, c
        self.tau_max = np.array(tau_max)
        self.m = np.tile(self.m_nom, (n, 1))
        self.b = np.full((n, 2), b)
        self.c = np.full((n, 2), c)
        self.q = np.zeros((n, 2))
        self.qd = np.zeros((n, 2))

    def mass_terms(self, q):
        m1, m2 = self.m[:, 0], self.m[:, 1]
        lc1, lc2 = L1 / 2, L2 / 2
        I1, I2 = m1 * L1 ** 2 / 12, m2 * L2 ** 2 / 12
        a = I1 + I2 + m1 * lc1 ** 2 + m2 * (L1 ** 2 + lc2 ** 2)
        bb = m2 * L1 * lc2
        d = I2 + m2 * lc2 ** 2
        return a, bb, d

    def qdd(self, q, qd, tau):
        a, bb, d = self.mass_terms(q)
        c2, s2 = np.cos(q[:, 1]), np.sin(q[:, 1])
        M11, M12, M22 = a + 2 * bb * c2, d + bb * c2, d
        h1 = -bb * s2 * (2 * qd[:, 0] * qd[:, 1] + qd[:, 1] ** 2)
        h2 = bb * s2 * qd[:, 0] ** 2
        f = self.b * qd + self.c * np.tanh(qd / 0.05)
        r1 = tau[:, 0] - h1 - f[:, 0]
        r2 = tau[:, 1] - h2 - f[:, 1]
        det = M11 * M22 - M12 ** 2
        return np.stack([(M22 * r1 - M12 * r2) / det, (M11 * r2 - M12 * r1) / det], 1)

    def step(self, action):
        tau = np.clip(action, -1, 1) * self.tau_max
        for _ in range(self.substeps):
            self.qd = self.qd + self.dt * self.qdd(self.q, self.qd, tau)
            self.q = self.q + self.dt * self.qd

    def ee(self, q=None):
        q = self.q if q is None else q
        return np.stack([L1 * np.cos(q[:, 0]) + L2 * np.cos(q[:, 0] + q[:, 1]),
                         L1 * np.sin(q[:, 0]) + L2 * np.sin(q[:, 0] + q[:, 1])], 1)

    def ee_vel(self):
        q, qd = self.q, self.qd
        s1, s12 = np.sin(q[:, 0]), np.sin(q[:, 0] + q[:, 1])
        c1, c12 = np.cos(q[:, 0]), np.cos(q[:, 0] + q[:, 1])
        vx = -L1 * s1 * qd[:, 0] - L2 * s12 * (qd[:, 0] + qd[:, 1])
        vy = L1 * c1 * qd[:, 0] + L2 * c12 * (qd[:, 0] + qd[:, 1])
        return np.stack([vx, vy], 1)


# --------------------------------------------------------------------------- managers
class ObservationManager:
    def __init__(self, terms, noise=0.0):
        self.terms, self.noise = terms, noise   # list of (name, fn(env) -> (N, k))

    def compute(self, env):
        o = np.concatenate([fn(env) for _, fn in self.terms], 1)
        if self.noise > 0:
            o = o + env.rng.normal(0, self.noise, o.shape)
        return o


class RewardManager:
    def __init__(self, terms):
        self.terms = terms                     # list of (name, weight, fn(env) -> (N,))
        self.sums = None

    def reset(self, n, idx=None):
        if self.sums is None or idx is None:
            self.sums = {k: np.zeros(n) for k, _, _ in self.terms}
        else:
            for k in self.sums:
                self.sums[k][idx] = 0

    def compute(self, env):
        total = np.zeros(env.n)
        for k, w, fn in self.terms:
            v = w * fn(env)
            self.sums[k] += v
            total += v
        return total


class TerminationManager:
    def __init__(self, terms, max_steps):
        self.terms, self.max_steps = terms, max_steps   # list of (name, fn(env) -> bool (N,))

    def compute(self, env):
        term = np.zeros(env.n, bool)
        for _, fn in self.terms:
            term |= fn(env)
        trunc = (env.t >= self.max_steps) & ~term
        return term, trunc


class Randomizer:
    """Scale ranges; (1, 1) means off. Mass scales per link, friction scales per joint (viscous + Coulomb)."""

    def __init__(self, mass=(0.8, 1.2), friction=(0.5, 2.0)):
        self.mass, self.friction = mass, friction

    def apply(self, env, idx):
        k = len(idx)
        d = env.dyn
        d.m[idx] = d.m_nom * env.rng.uniform(*self.mass, (k, 2))
        fs = env.rng.uniform(*self.friction, (k, 2))
        d.b[idx] = d.b_nom * fs
        d.c[idx] = d.c_nom * fs


# --------------------------------------------------------------------------- env
TOL, VTOL = 0.03, 0.10   # success: within 3 cm of the seedling and ee slower than 0.1 m/s


class VecReachEnv:
    obs_dim, act_dim = 10, 2

    def __init__(self, n=64, seed=0, max_steps=100, randomizer=None, targets="grid", obs_noise=0.0):
        self.n, self.rng, self.max_steps = n, np.random.default_rng(seed), max_steps
        self.dyn = ArmDynamics(n)
        self.rand = randomizer if randomizer is not None else Randomizer((1, 1), (1, 1))
        self.targets_mode = targets
        self.target = np.zeros((n, 2))
        self.t = np.zeros(n, int)
        self.last_action = np.zeros((n, 2))
        self.obs_mgr = ObservationManager([
            ("joint_cos_sin", lambda e: np.concatenate([np.cos(e.dyn.q), np.sin(e.dyn.q)], 1)),
            ("joint_vel", lambda e: 0.2 * e.dyn.qd),
            ("ee_to_target", lambda e: e.target - e.dyn.ee()),
            ("target", lambda e: e.target),
        ], obs_noise)
        self.rew_mgr = RewardManager([
            ("distance", -1.0, lambda e: e.dist()),
            ("near_bonus", 0.5, lambda e: (e.dist() < TOL).astype(float)),
            ("settle_bonus", 0.5, lambda e: e.settled().astype(float)),
            ("joint_vel", -0.002, lambda e: (e.dyn.qd ** 2).sum(1)),
            ("action_rate", -0.01, lambda e: (e.action_delta ** 2).sum(1)),
        ])
        self.term_mgr = TerminationManager([
            ("joint_vel_limit", lambda e: np.abs(e.dyn.qd).max(1) > 25.0),
        ], max_steps)
        self.action_delta = np.zeros((n, 2))
        self.ep_return = np.zeros(n)
        self.rew_mgr.reset(n)
        self.reset_idx(np.arange(n))

    # helpers for terms
    def dist(self):
        return np.linalg.norm(self.target - self.dyn.ee(), axis=1)

    def settled(self):
        return (self.dist() < TOL) & (np.linalg.norm(self.dyn.ee_vel(), axis=1) < VTOL)

    def sample_targets(self, k):
        if self.targets_mode == "grid":
            return SEEDLINGS[self.rng.integers(len(SEEDLINGS), size=k)]
        # held-out: seedlings planted off-grid (row jitter +-4 cm, anywhere along the row)
        out = np.zeros((k, 2))
        for i in range(k):
            while True:
                p = np.array([self.rng.choice(ROWS_X) + self.rng.uniform(-0.04, 0.04), self.rng.uniform(-0.6, 0.6)])
                if R_MIN < np.hypot(*p) < R_MAX:
                    out[i] = p
                    break
        return out

    def reset_idx(self, idx):
        idx = np.asarray(idx)
        if len(idx) == 0:
            return
        k = len(idx)
        self.dyn.q[idx] = np.stack([self.rng.uniform(-np.pi, np.pi, k), self.rng.uniform(-2.5, 2.5, k)], 1)
        self.dyn.qd[idx] = self.rng.normal(0, 0.1, (k, 2))
        self.target[idx] = self.sample_targets(k)
        self.rand.apply(self, idx)
        self.t[idx] = 0
        self.last_action[idx] = 0
        self.ep_return[idx] = 0
        self.rew_mgr.reset(self.n, idx)

    def observe(self):
        return self.obs_mgr.compute(self)

    def step(self, action):
        action = np.clip(np.asarray(action, float), -1, 1)
        self.action_delta = action - self.last_action
        self.last_action = action
        self.dyn.step(action)
        self.t += 1
        rew = self.rew_mgr.compute(self)
        term, trunc = self.term_mgr.compute(self)
        self.ep_return += rew
        done = term | trunc
        info = {}
        if done.any():
            obs_pre = self.observe()
            idx = np.nonzero(done)[0]
            info = {"final_obs": obs_pre[idx], "done_idx": idx, "ep_return": self.ep_return[idx].copy(),
                    "success": self.settled()[idx], "final_dist": self.dist()[idx],
                    "terms": {k: v[idx].copy() for k, v in self.rew_mgr.sums.items()}}
            self.reset_idx(idx)
        return self.observe(), rew, term, trunc, info
