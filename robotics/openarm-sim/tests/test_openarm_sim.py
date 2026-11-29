#!/usr/bin/env python3
"""Unit tests for openarm_sim.py (stdlib unittest + numpy). Run: python3 tests/test_openarm_sim.py"""
import os, sys, tempfile, unittest
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import openarm_sim as S


class T(unittest.TestCase):
    def test_zero_pose_hangs_straight_down(self):
        p, R = S.fk(np.zeros(7))
        self.assertTrue(np.allclose(p, S.SHOULDER + [0, 0, -(S.L_UP + S.L_FORE + S.L_HAND)]))
        self.assertTrue(np.allclose(R, np.eye(3)))

    def test_ik_reaches_table_points_pad_down(self):
        for x, y in ((0.32, -0.1), (0.38, 0.0), (0.45, 0.1)):
            q, err = S.ik(np.array([x, y, 0.0]), np.eye(3))
            self.assertLess(err, 1e-8)
            self.assertTrue(np.all(q >= S.Q_MIN) and np.all(q <= S.Q_MAX))

    def test_static_gravity_zero_at_hanging_pose(self):
        # arm hanging straight down: gravity produces no joint torque
        self.assertLess(np.abs(S.rnea(np.zeros(7), np.zeros(7), np.zeros(7))).max(), 1e-12)

    def test_rnea_equals_mass_matrix_times_qdd_plus_bias(self):
        rng = np.random.default_rng(4)
        q, qd, qdd = rng.normal(size=7) * 0.5, rng.normal(size=7), rng.normal(size=7)
        lhs = S.rnea(q, qd, qdd)
        rhs = S.mass_matrix(q) @ qdd + S.rnea(q, qd, np.zeros(7))
        self.assertLess(np.abs(lhs - rhs).max(), 1e-10)

    def test_static_contact_torque_is_jacobian_transpose(self):
        # tau = J^T F equals the virtual work of the pad force
        q = S.Q_NOM; F = np.array([1.0, -2.0, 15.0]); J = S.jacobian(q)[:3]
        tau = J.T @ F
        for i in range(7):
            dq = np.zeros(7); dq[i] = 1e-6
            dp = (S.fk(q + dq)[0] - S.fk(q - dq)[0]) / 2e-6
            self.assertAlmostEqual(tau[i], F @ dp, places=6)

    def test_short_wipe_tracks_force_and_writes_png(self):
        res, L = S.run_task(loops=0.5)
        self.assertTrue(res["ok"], res["fails"])
        self.assertLess(res["force_rms_err_N"], 1.5)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.png"); S.write_png(p, L, res)
            with open(p, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")

    def test_bad_input_exit_2(self):
        self.assertEqual(S.main(["--force", "-3"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
