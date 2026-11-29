#!/usr/bin/env python3
"""Unit tests for go2_plot_trot.py (stdlib unittest + numpy + mujoco). Run: python3 tests/test_go2_plot_trot.py
Tests that need the Menagerie Go2 model skip cleanly if it is not cached and cannot be fetched."""
import json, math, os, sys, tempfile, unittest
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import go2_plot_trot as G

OPT = os.path.join(HERE, "..", "previews", "optimized_params.json")
MODEL = None
if G.mujoco is not None and not os.environ.get("GO2_OFFLINE"):
    MODEL = G.fetch_model(offline=False, log=lambda s: None)
elif G.mujoco is not None:
    MODEL = G.fetch_model(offline=True)


class Pure(unittest.TestCase):
    def test_ik_inverts_fk(self):
        rng = np.random.default_rng(0)
        for _ in range(30):
            q = G.HOME_Q[:3] + rng.uniform(-0.3, 0.3, 3)
            for s in (1, -1):
                p = G.leg_fk(q, s)
                self.assertLess(np.max(np.abs(G.leg_fk(G.leg_ik(p, s), s) - p)), 1e-6)

    def test_home_foot_under_hip(self):
        p = G.leg_fk(G.HOME_Q[:3], 1)
        self.assertLess(abs(p[0]), 0.01); self.assertAlmostEqual(p[1], G.D_ABD, places=9)

    def test_bounds_contain_baseline(self):
        self.assertTrue(np.all(G.LO <= G.BASELINE) and np.all(G.BASELINE <= G.HI))
        self.assertEqual(len(G.PNAMES), len(G.BASELINE))

    def test_png_writer(self):
        fn = os.path.join(tempfile.gettempdir(), "go2_t.png"); G.write_png(fn, np.zeros((3, 5, 3), np.uint8))
        self.assertEqual(open(fn, "rb").read(8), b"\x89PNG\r\n\x1a\n")

    def test_scene_has_tree_rows(self):
        x = G.scene_xml()
        self.assertIn('<include file="go2.xml"/>', x); self.assertGreaterEqual(x.count('type="cylinder"'), 12)


@unittest.skipIf(G.mujoco is None, "mujoco not installed (pip install mujoco)")
@unittest.skipIf(MODEL is None, "Menagerie Go2 model not cached and fetch failed/offline")
class Sim(unittest.TestCase):
    def test_pose_hold_stands_still(self):
        r = G.rollout(G.Trot(G.BASELINE, hold=True), 2.0)
        self.assertFalse(r["fell"]); self.assertLess(abs(r["x"]), 0.08)

    def test_torques_within_ctrlrange(self):
        r = G.rollout(G.Trot(G.BASELINE, 0.6), 2.0)
        for v, l in zip(r["tau_peak"], [23.7, 23.7, 45.43]):
            self.assertLessEqual(v, l + 1e-6)

    @unittest.skipUnless(os.path.exists(OPT), "no saved optimized params (run the main script once)")
    def test_saved_trot_walks_forward(self):
        p = np.array(list(json.load(open(OPT))["params"].values()))
        r = G.rollout(G.Trot(p, 0.6), 5.0)
        self.assertFalse(r["fell"]); self.assertGreater(r["x"], 0.8); self.assertLess(r["lane_rms"], 0.1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
