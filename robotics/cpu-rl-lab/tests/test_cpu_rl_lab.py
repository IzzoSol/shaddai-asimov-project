#!/usr/bin/env python3
"""Unit tests for cpu-rl-lab (stdlib unittest + numpy; the MuJoCo test skips if mujoco is missing).
Run: python3 tests/test_cpu_rl_lab.py"""
import os, sys, unittest
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import cpu_rl_lab as C
import vecenv as E
import ppo as P


class Env(unittest.TestCase):
    def test_vectorized_equals_single(self):
        rng = np.random.default_rng(1)
        vec = E.VecReachEnv(5, seed=4, randomizer=E.Randomizer((0.5, 1.5), (0, 4)))
        singles = []
        for i in range(5):
            s = E.VecReachEnv(1, seed=0)
            for a in ("q", "qd", "m", "b", "c"):
                getattr(s.dyn, a)[:] = getattr(vec.dyn, a)[i]
            s.target[:] = vec.target[i]
            singles.append(s)
        for _ in range(40):
            a = rng.uniform(-1, 1, (5, 2))
            ov, rv, *_ = vec.step(a)
            for i, s in enumerate(singles):
                o1, r1, *_ = s.step(a[i:i + 1])
                np.testing.assert_allclose(o1[0], ov[i], atol=1e-12)
                self.assertAlmostEqual(r1[0], rv[i], places=12)

    def test_auto_reset_and_final_obs(self):
        env = E.VecReachEnv(3, seed=2, max_steps=4)
        for _ in range(3):
            o, r, term, trunc, info = env.step(np.ones((3, 2)))
            self.assertFalse(info)
        pre = env.observe()
        o, r, term, trunc, info = env.step(np.ones((3, 2)))
        self.assertTrue(trunc.all() and not term.any())
        self.assertEqual(sorted(info["done_idx"]), [0, 1, 2])
        self.assertTrue((env.t == 0).all())
        self.assertFalse(np.allclose(info["final_obs"], o))   # reset obs differs from final obs
        self.assertEqual(set(info["terms"]), {k for k, _, _ in env.rew_mgr.terms})

    def test_reward_terms_sum_to_return(self):
        env = E.VecReachEnv(4, seed=5, max_steps=10)
        tot = np.zeros(4)
        for _ in range(10):
            o, r, term, trunc, info = env.step(np.random.default_rng(0).uniform(-1, 1, (4, 2)))
            tot += r
        np.testing.assert_allclose(sum(info["terms"].values()), tot, atol=1e-9)
        np.testing.assert_allclose(info["ep_return"], tot, atol=1e-9)

    def test_randomization_changes_response(self):
        a = np.full((64, 2), 0.5)
        e0 = E.VecReachEnv(64, seed=0)
        e1 = E.VecReachEnv(64, seed=0, randomizer=E.Randomizer((0.5, 1.5), (0, 4)))
        e1.dyn.q[:] = e0.dyn.q; e1.dyn.qd[:] = e0.dyn.qd
        for _ in range(10):
            e0.step(a); e1.step(a)
        self.assertGreater(np.abs(e0.dyn.q - e1.dyn.q).max(), 1e-2)

    def test_seedlings_reachable(self):
        q = C.ik(E.SEEDLINGS, np.zeros((len(E.SEEDLINGS), 2)))
        np.testing.assert_allclose(E.VecReachEnv(1).dyn.ee(q), E.SEEDLINGS, atol=1e-9)

    @unittest.skipIf(C.mujoco_crosscheck(0.04) is None, "mujoco not installed")
    def test_matches_mujoco(self):
        self.assertLess(C.mujoco_crosscheck(), 5e-3)


class PPOMath(unittest.TestCase):
    def test_gae_hand(self):
        rew = np.array([[1.0, 0.5], [0.0, 0.5], [2.0, 0.5]]); val = np.array([[0.5, 0], [0.2, 0], [0.1, 0]])
        nv = np.array([[0.2, 0], [0.1, 0], [9.0, 0]]); done = np.array([[0, 0], [0, 1], [1, 0.]])
        adv, ret = P.gae(rew, val, nv, done, 0.9, 0.8)
        d2, d1, d0 = 1.9, 0.09 - 0.2, 1.0 + 0.18 - 0.5
        np.testing.assert_allclose(adv[:, 0], [d0 + 0.72 * (d1 + 0.72 * d2), d1 + 0.72 * d2, d2])
        np.testing.assert_allclose(adv[:, 1], [0.5 + 0.72 * 0.5, 0.5, 0.5])   # trace cut at done[1]
        np.testing.assert_allclose(ret, adv + val)

    def test_policy_grad_fd(self):
        rng = np.random.default_rng(3)
        for clip in (0.2, 0.05):   # 0.05 makes many samples clipped
            mu = rng.normal(size=(9, 2)); ls = np.array([0.1, -0.4]); a = mu + 0.6 * rng.normal(size=(9, 2))
            lo = P.logp_gauss(a, mu, ls) + rng.normal(0, 0.2, 9); adv = rng.normal(size=9)
            _, gmu, gls, _ = P.ppo_policy_loss(mu, ls, a, lo, adv, clip, 0.01)
            eps = 1e-6
            for idx in np.ndindex(mu.shape):
                m1, m2 = mu.copy(), mu.copy(); m1[idx] += eps; m2[idx] -= eps
                fd = (P.ppo_policy_loss(m1, ls, a, lo, adv, clip, .01)[0] - P.ppo_policy_loss(m2, ls, a, lo, adv, clip, .01)[0]) / (2 * eps)
                self.assertAlmostEqual(fd, gmu[idx], places=6)
            for k in range(2):
                e = np.eye(2)[k] * eps
                fd = (P.ppo_policy_loss(mu, ls + e, a, lo, adv, clip, .01)[0] - P.ppo_policy_loss(mu, ls - e, a, lo, adv, clip, .01)[0]) / (2 * eps)
                self.assertAlmostEqual(fd, gls[k], places=6)

    def test_mlp_backprop_fd(self):
        rng = np.random.default_rng(4)
        net = P.MLP([4, 6, 5, 2], rng); x = rng.normal(size=(3, 4)); w = rng.normal(size=(3, 2))
        net.forward(x); g = net.backward(w)
        for p, gp in zip(net.params(), g):
            idx = tuple(rng.integers(s) for s in p.shape)
            p[idx] += 1e-6; lp = (net.forward(x) * w).sum(); p[idx] -= 2e-6; lm = (net.forward(x) * w).sum(); p[idx] += 1e-6
            self.assertAlmostEqual((lp - lm) / 2e-6, gp[idx], places=6)

    def test_adam_minimizes_quadratic(self):
        x = np.array([3.0, -2.0]); opt = P.Adam([x], lr=0.05)
        for _ in range(500):
            opt.step([2 * x])
        self.assertLess(np.abs(x).max(), 1e-2)

    def test_running_norm(self):
        rng = np.random.default_rng(5); n = P.RunningNorm(3); data = rng.normal([1, -2, 5], [2, 0.5, 3], (4000, 3))
        for chunk in np.array_split(data, 13):
            n.update(chunk)
        np.testing.assert_allclose(n.mean, data.mean(0), atol=1e-3)
        np.testing.assert_allclose(n.var, data.var(0), rtol=1e-3)


class Learning(unittest.TestCase):
    def test_training_improves_return_and_beats_random(self):
        ag, curve, _ = C.train(iters=60, n_envs=32, horizon=64, seed=3, verbose=False)
        self.assertGreater(curve[-1][1], curve[0][1] + 20)
        pol = C.evaluate(C.policy_ctrl(ag), n_eps=64, seed=50, targets="jitter")
        rnd = C.evaluate(C.random_ctrl(np.random.default_rng(1)), n_eps=64, seed=50, targets="jitter")
        self.assertGreater(pol["return"], rnd["return"] + 20)

    def test_scripted_baseline_reaches(self):
        r = C.evaluate(C.scripted_ctrl(), n_eps=64, seed=60, targets="grid")
        self.assertGreater(r["success"], 0.8)


if __name__ == "__main__":
    unittest.main(verbosity=2)
