#!/usr/bin/env python3
"""Unit tests for engine_crosscheck.py / refsim2d.py (stdlib unittest + numpy; MuJoCo and Genesis tests
skip when not installed). Run: python3 tests/test_engine_crosscheck.py"""
import math, os, sys, unittest
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import engine_crosscheck as X
import refsim2d as R


class Analytic(unittest.TestCase):
    def test_large_amplitude_period_longer_than_small(self):
        a = X.analytic("pendulum")
        self.assertGreater(a["period"], a["period_small"])
        # series check: T/T0 ~ 1 + th0^2/16 + 11 th0^4/3072
        th = X.SC["pendulum"]["th0"]
        self.assertAlmostEqual(a["period"] / a["period_small"], 1 + th ** 2 / 16 + 11 * th ** 4 / 3072, places=3)

    def test_rolling_accel(self):
        g_sin = X.G * math.sin(math.radians(20))
        self.assertAlmostEqual(X.analytic("log")["accel"], g_sin * 2 / 3, places=12)
        self.assertAlmostEqual(X.analytic("seedpod")["accel"], g_sin * 5 / 7, places=12)
        self.assertLess(X.analytic("log")["mu_min"], X.SC["log"]["mu"])  # scenario really is rolling


class Ref2D(unittest.TestCase):
    def test_disc_rolls_without_slip(self):
        r = X.score("seedpod", X.run_ref2d("seedpod"))
        self.assertLess(abs(r["dist_err_pct"]), 1.0)
        self.assertLess(abs(r["slip_pct"]), 0.5)

    def test_frictionless_slope_slides_at_g_sin(self):
        a = math.radians(20)
        w = R.World(); w.plane((math.sin(a), math.cos(a)), mu=0.0)
        b = w.add(R.Body(1, 0.4 * 0.0025, (0.05 * math.sin(a), 0.05 * math.cos(a)), shape=("disc", 0.05)))
        for _ in range(1000): w.step()
        v = b.v[0] * math.cos(a) - b.v[1] * math.sin(a)
        self.assertAlmostEqual(v, X.G * math.sin(a) * 1.0, delta=0.02)
        self.assertAlmostEqual(b.w, 0.0, places=9)

    def test_restitution_zero_no_bounce(self):
        w = R.World(); w.plane((0, 1), mu=0.5, e=0.0)
        b = w.add(R.Body(1, 0.04 / 6, (0, 0.6), shape=("box", 0.1, 0.1)))
        top = 0.0
        for i in range(1500):
            w.step()
            if i > 400: top = max(top, b.p[1])
        self.assertLess(top - 0.1, 0.005)

    def test_pin_keeps_length(self):
        w, b = X.ref_world("pendulum")
        for _ in range(3000): w.step()
        self.assertAlmostEqual(math.hypot(b.p[0], b.p[1] - 2.0), 1.0, delta=1e-4)


class Scoring(unittest.TestCase):
    def test_slide_score_on_exact_trajectory(self):
        p = X.SC["slide"]; n = int(p["T"] / X.DT); t = (np.arange(n) + 1) * X.DT
        ts = p["v0"] / (p["mu"] * X.G)
        tr = {k: np.zeros(n) for k in ("x", "z", "th", "vx", "vz", "w", "ncon")}
        tr["t"] = t; tr["z"][:] = p["half"]; tr["wall"] = 0.1
        tr["vx"] = np.maximum(p["v0"] - p["mu"] * X.G * t, 0)
        tr["x"] = np.where(t < ts, p["v0"] * t - 0.5 * p["mu"] * X.G * t ** 2, X.analytic("slide")["stop_dist"])
        r = X.score("slide", tr)
        self.assertLess(abs(r["stop_dist_err_pct"]), 0.1)
        self.assertLess(abs(r["friction_work_err_pct"]), 0.5)
        self.assertTrue(r["pass"] and r["sane"])

    def test_pendulum_score_on_exact_small_angle(self):
        # harmonic signal with the analytic period should score ~0 period error
        p = X.SC["pendulum"]; n = int(p["T"] / X.DT); t = (np.arange(n) + 1) * X.DT
        T = X.analytic("pendulum")["period"]
        tr = {k: np.zeros(n) for k in ("x", "z", "vx", "vz", "ncon")}
        tr.update(t=t, th=np.cos(2 * np.pi * t / T), w=np.zeros(n), wall=0.1)
        self.assertLess(abs(X.score("pendulum", tr)["period_err_pct"]), 1e-4)


@unittest.skipIf(X.mujoco is None, "mujoco not installed (pip install mujoco)")
class MuJoCo(unittest.TestCase):
    def test_all_scenarios_sane(self):
        for sc in X.SCENARIOS:
            r = X.score(sc, X.run_mujoco(sc))
            self.assertTrue(r["sane"], (sc, r))

    def test_engines_agree_on_log(self):
        a = X.score("log", X.run_mujoco("log"))["dist_m"]
        b = X.score("log", X.run_ref2d("log"))["dist_m"]
        self.assertLess(abs(a - b) / a, 0.01)


class GenesisAdapter(unittest.TestCase):
    def test_skips_cleanly_or_runs(self):
        if os.environ.get("XCHECK_GENESIS") != "1":
            self.skipTest("set XCHECK_GENESIS=1 to run Genesis (first run compiles kernels, ~1-2 min CPU)")
        if not X.genesis_available():
            res, _, skipped = X.run_all(("genesis",), ("slide",), verbose=False)
            self.assertIn("genesis", skipped)
            self.assertEqual(res, {})
        else:
            r = X.score("slide", X.run_genesis("slide"))
            self.assertTrue(r["sane"], r)

    def test_unavailable_engine_is_skipped_not_crashed(self):
        saved = X.ENGINES["genesis"]
        X.ENGINES["genesis"] = lambda sc: (_ for _ in ()).throw(RuntimeError("genesis unavailable (test)"))
        try:
            res, _, skipped = X.run_all(("genesis", "ref2d"), ("slide",), verbose=False)
        finally:
            X.ENGINES["genesis"] = saved
        self.assertIn("genesis", skipped)
        self.assertIn("ref2d", res)


if __name__ == "__main__":
    unittest.main(verbosity=1)
