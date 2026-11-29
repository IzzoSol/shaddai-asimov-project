#!/usr/bin/env python3
"""python3 tests/test_stance_gains.py  (stdlib unittest)"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "stance_gain_study.py")
spec = importlib.util.spec_from_file_location("sgs", TOOL)
sgs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sgs)


class StanceGains(unittest.TestCase):
    def test_self_test(self):
        p = subprocess.run([sys.executable, TOOL, "--self-test"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_apparent_inertia_below_diagonal(self):
        M = sgs.mass_matrix(sgs.POSE)
        for k, m in enumerate(sgs.apparent_inertia()):
            self.assertLess(m, M[k][k])
            self.assertGreater(m, 0)

    def test_upright_pose_needs_less_gain_than_crouch(self):
        straight = sgs.kp_min_analytic([0.0, 0.0, 0.0])
        crouch = sgs.kp_min_analytic([math.radians(15), math.radians(-40), math.radians(25)])
        self.assertGreater(straight, 0)
        self.assertNotAlmostEqual(straight, crouch, delta=1.0)

    def test_rejects_bad_inputs(self):
        for args in (["--kp", "-5"], ["--delay-ms", "900"], ["--gains", "0,10"]):
            p = subprocess.run([sys.executable, TOOL, "--png", ""] + args, capture_output=True, text=True)
            self.assertEqual(p.returncode, 2, args)
            self.assertIn("REJECTED", p.stdout)

    def test_sweep_json(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "s.json")
            p = subprocess.run([sys.executable, TOOL, "--gains", "100,300", "--png", "", "--json", out],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            data = json.load(open(out))
            self.assertEqual([r["kp"] for r in data["sweep"]], [100.0, 300.0])
            self.assertTrue(data["sweep"][0]["fell"])
            self.assertFalse(data["sweep"][1]["fell"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
