#!/usr/bin/env python3
"""Unit tests for plot_quadruped.py (stdlib unittest + numpy + mujoco). Run: python3 tests/test_plot_quadruped.py"""
import json, math, os, struct, sys, tempfile, unittest
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import plot_quadruped as P

OPT = os.path.join(HERE, "..", "previews", "optimized_params.json")


def load_opt():
    with open(OPT) as f:
        return np.array(json.load(f)["params"])


@unittest.skipIf(P.mujoco is None, "mujoco not installed (pip install mujoco)")
class T(unittest.TestCase):
    def test_cpg_amplitude_zero_is_stance(self):
        a = P.cpg_targets(P.BASELINE, 0.37, 0.0, 0.3)
        self.assertTrue(np.allclose(a[0::2], P.HIP0) and np.allclose(a[1::2], P.KNEE0))

    def test_steer_shortens_left_stride(self):
        p = np.array([2.0, 0.3, 0.0, 0.0, 0.0, 0.0])
        t = 0.125  # sin(phase) = 1 for FL at 2 Hz
        a = P.cpg_targets(p, t, 1.0, 0.5)
        self.assertAlmostEqual(a[0] - P.HIP0, 0.3 * 0.5, places=9)   # FL (left) x0.5
        self.assertAlmostEqual(a[6] - P.HIP0, 0.3 * 1.5, places=9)   # RR (right) x1.5

    def test_objective_penalises_falls(self):
        good = {"fell": False, "speed_mps": 0.3, "cot": 1.0, "tilt_rms_deg": 1.0, "lane_rms_m": 0.01}
        bad = dict(good, fell=True, x_end_m=2.0)
        self.assertGreater(P.objective(good), P.objective(bad))
        fast = dict(good, speed_mps=2.0)
        self.assertAlmostEqual(P.objective(fast) - P.objective(dict(good, speed_mps=P.V_CAP)), 0.0)  # speed cap

    def test_params_are_clipped_to_bounds(self):
        r = P.rollout(np.array([99, 99, 99, 99, 99, 99.0]), "straight", 0.2)
        self.assertTrue(np.isfinite(r["energy_J"]))

    def test_saved_optimized_gait_completes_mission_low_friction(self):
        p = load_opt()
        r = P.rollout(p, "mission", friction=0.6, mass_scale=1.15, yaw0=0.17)
        self.assertTrue(r["complete"] and not r["fell"])
        self.assertLess(max(abs(s["x_err_m"]) for s in r["scans"]), 0.1)

    def test_optimized_beats_baseline_on_straight_lane(self):
        p = load_opt()
        ro, rb = P.rollout(p, "straight", 4.0), P.rollout(P.BASELINE, "straight", 4.0)
        self.assertGreater(P.objective(ro), P.objective(rb))
        self.assertLess(ro["cot"], rb["cot"])

    def test_png_roundtrip_dims(self):
        tr = [(0.0, 0.0, 0.0, 0.27, "walk"), (1.0, 1.0, 0.01, 0.26, "scan")]
        fn = os.path.join(tempfile.mkdtemp(), "p.png")
        P.write_png(fn, tr, tr, [{"iter": 0, "best": 0.0, "mean": -1.0}, {"iter": 1, "best": 0.3, "mean": 0.1}])
        with open(fn, "rb") as f:
            b = f.read(24)
        self.assertEqual(struct.unpack(">II", b[16:24]), (960, 520))

    def test_bad_input_exit_2(self):
        self.assertEqual(P.main(["--pop", "1"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
