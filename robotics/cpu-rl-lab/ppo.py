"""Our own numpy PPO for cpu-rl-lab (original code, MIT): MLP with manual backprop, Adam, running
observation normalization, GAE with time-out bootstrapping, clipped surrogate objective."""
import numpy as np


class MLP:
    def __init__(self, sizes, rng, out_scale=1.0):
        self.W, self.b = [], []
        for i, (a, c) in enumerate(zip(sizes[:-1], sizes[1:])):
            g = out_scale if i == len(sizes) - 2 else np.sqrt(2)
            self.W.append(rng.normal(0, g / np.sqrt(a), (a, c)))
            self.b.append(np.zeros(c))

    def params(self):
        return self.W + self.b

    def forward(self, x):
        self.cache = [x]
        h = x
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            h = h @ W + b
            if i < len(self.W) - 1:
                h = np.tanh(h)
            self.cache.append(h)
        return h

    def backward(self, gout):
        gW, gb = [None] * len(self.W), [None] * len(self.W)
        g = gout
        for i in reversed(range(len(self.W))):
            if i < len(self.W) - 1:
                g = g * (1 - self.cache[i + 1] ** 2)
            gW[i] = self.cache[i].T @ g
            gb[i] = g.sum(0)
            g = g @ self.W[i].T
        return gW + gb


class Adam:
    def __init__(self, params, lr=3e-4, b1=0.9, b2=0.999, eps=1e-8):
        self.p, self.lr, self.b1, self.b2, self.eps, self.t = params, lr, b1, b2, eps, 0
        self.m = [np.zeros_like(x) for x in params]
        self.v = [np.zeros_like(x) for x in params]

    def step(self, grads):
        self.t += 1
        for p, g, m, v in zip(self.p, grads, self.m, self.v):
            m *= self.b1; m += (1 - self.b1) * g
            v *= self.b2; v += (1 - self.b2) * g * g
            mh = m / (1 - self.b1 ** self.t)
            vh = v / (1 - self.b2 ** self.t)
            p -= self.lr * mh / (np.sqrt(vh) + self.eps)   # in-place so MLP sees the update


class RunningNorm:
    def __init__(self, dim, clip=10.0):
        self.mean, self.var, self.count, self.clip = np.zeros(dim), np.ones(dim), 1e-4, clip

    def update(self, x):
        bm, bv, bc = x.mean(0), x.var(0), len(x)
        d = bm - self.mean
        tot = self.count + bc
        self.mean = self.mean + d * bc / tot
        self.var = (self.var * self.count + bv * bc + d ** 2 * self.count * bc / tot) / tot
        self.count = tot

    def __call__(self, x):
        return np.clip((x - self.mean) / np.sqrt(self.var + 1e-8), -self.clip, self.clip)


def gae(rew, val, next_val, done, gamma=0.99, lam=0.95):
    """rew, val, done: (T, N); next_val: (T, N) value of s_{t+1} (already 0 where terminated, V(final_obs)
    on time-outs is folded into rew by the caller). done cuts the trace at episode boundaries."""
    T = len(rew)
    adv = np.zeros_like(rew)
    last = np.zeros(rew.shape[1])
    for t in reversed(range(T)):
        nonterm = 1.0 - done[t]
        delta = rew[t] + gamma * next_val[t] * nonterm - val[t]
        last = delta + gamma * lam * nonterm * last
        adv[t] = last
    return adv, adv + val


def logp_gauss(a, mu, log_std):
    return (-0.5 * ((a - mu) / np.exp(log_std)) ** 2 - log_std - 0.5 * np.log(2 * np.pi)).sum(-1)


def ppo_policy_loss(mu, log_std, a, logp_old, adv, clip=0.2, ent_coef=0.0):
    """Returns loss, dL/dmu, dL/dlog_std (mean over batch). Entropy of a diagonal Gaussian = sum(log_std)+const."""
    n = len(a)
    std = np.exp(log_std)
    logp = logp_gauss(a, mu, log_std)
    ratio = np.exp(logp - logp_old)
    s1, s2 = ratio * adv, np.clip(ratio, 1 - clip, 1 + clip) * adv
    loss = -np.minimum(s1, s2).mean() - ent_coef * log_std.sum()
    active = (s1 <= s2).astype(float)               # gradient flows only through the unclipped branch
    dl_dlogp = -active * ratio * adv / n            # (n,)
    z = (a - mu) / std
    gmu = dl_dlogp[:, None] * z / std
    gls = (dl_dlogp[:, None] * (z ** 2 - 1)).sum(0) - ent_coef
    clipfrac = float((np.abs(ratio - 1) > clip).mean())
    return loss, gmu, gls, clipfrac


class PPO:
    def __init__(self, obs_dim, act_dim, seed=0, hidden=(64, 64), lr=3e-4, gamma=0.99, lam=0.95, clip=0.2,
                 epochs=5, minibatches=4, ent_coef=0.0, max_grad_norm=1.0, init_log_std=-0.5):
        self.rng = np.random.default_rng(seed)
        self.pi = MLP([obs_dim, *hidden, act_dim], self.rng, out_scale=0.01)
        self.vf = MLP([obs_dim, *hidden, 1], self.rng, out_scale=1.0)
        self.log_std = np.full(act_dim, init_log_std)
        self.opt_pi = Adam(self.pi.params() + [self.log_std], lr)
        self.opt_vf = Adam(self.vf.params(), lr)
        self.norm = RunningNorm(obs_dim)
        self.gamma, self.lam, self.clip, self.epochs, self.mb = gamma, lam, clip, epochs, minibatches
        self.ent_coef, self.max_grad_norm = ent_coef, max_grad_norm

    def act(self, obs, deterministic=False):
        x = self.norm(obs)
        mu = self.pi.forward(x)
        if deterministic:
            return mu, None, None
        a = mu + np.exp(self.log_std) * self.rng.normal(size=mu.shape)
        return a, logp_gauss(a, mu, self.log_std), self.value(obs)

    def value(self, obs):
        return self.vf.forward(self.norm(obs))[:, 0]

    @staticmethod
    def _clip_grads(grads, max_norm):
        n = np.sqrt(sum((g ** 2).sum() for g in grads))
        if n > max_norm:
            grads = [g * (max_norm / (n + 1e-12)) for g in grads]
        return grads

    def update(self, obs, act, logp_old, adv, ret):
        B = len(obs)
        x_all = self.norm(obs)
        stats = []
        for _ in range(self.epochs):
            perm = self.rng.permutation(B)
            for mb in np.array_split(perm, self.mb):
                x, a, lo, ad, rt = x_all[mb], act[mb], logp_old[mb], adv[mb], ret[mb]
                ad = (ad - ad.mean()) / (ad.std() + 1e-8)
                mu = self.pi.forward(x)
                loss, gmu, gls, cf = ppo_policy_loss(mu, self.log_std, a, lo, ad, self.clip, self.ent_coef)
                g = self._clip_grads(self.pi.backward(gmu) + [gls], self.max_grad_norm)
                self.opt_pi.step(g)
                np.clip(self.log_std, -3.0, 0.5, out=self.log_std)
                v = self.vf.forward(x)[:, 0]
                vloss = 0.5 * ((v - rt) ** 2).mean()
                gv = self._clip_grads(self.vf.backward(((v - rt) / len(mb))[:, None]), self.max_grad_norm)
                self.opt_vf.step(gv)
                stats.append((loss, vloss, cf))
        return np.mean(stats, 0)
