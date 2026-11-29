#!/usr/bin/env python3
"""python3 tests/test_pupper_sim.py  (stdlib unittest)"""
import importlib.util
import math
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "pupper_servo_sim.py")
spec = importlib.util.spec_from_file_location("pupper", TOOL)
pup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pup)


class PupperSim(unittest.TestCase):
    def test_self_test(self):
        self.assertEqual(pup.self_test(), 0)

    def test_default_trot_stays_up_and_walks(self):
        r = pup.simulate(keep_rows=False)
        self.assertTrue(r["ok"], r["fails"][:3])
        self.assertFalse(r["fell"])
        self.assertGreater(r["vx_avg"], 0.5 * r["vx_cmd"])
        self.assertLess(r["vx_avg"], 1.1 * r["vx_cmd"])
        self.assertLess(r["tilt_max_deg"], 15)
        self.assertLess(abs(r["y_drift"]), 0.05)

    def test_contact_forces_never_pull(self):
        r = pup.simulate(duration=2.0)
        self.assertTrue(all(row["fn"] >= 0 for row in r["rows"]))
        self.assertGreater(min(row["z"] for row in r["rows"]), 0.6 * pup.STAND_H)

    def test_poor_servo_degrades(self):
        good = pup.simulate(keep_rows=False, stall_nm=99)
        bad = pup.simulate(deadband_deg=8.0, speed=1.5, keep_rows=False, stall_nm=99)
        self.assertEqual(pup.classify(good), "ok")
        self.assertNotEqual(pup.classify(bad), "ok")
        self.assertLess(bad["vx_avg"], good["vx_avg"])

    def test_weak_servo_fails_closed_on_torque(self):
        r = pup.simulate(stall_nm=0.05, keep_rows=False)
        self.assertFalse(r["ok"])
        self.assertTrue(any("torque" in f for f in r["fails"]))

    def test_bad_inputs_rejected(self):
        for kw in ({"vx": 1.0}, {"freq": 0.0}, {"height": 0.2}, {"deadband_deg": -1.0}, {"speed": 0.0}):
            with self.assertRaises(ValueError):
                pup.simulate(**kw)

    def test_cli_exit_codes_and_png(self):
        with tempfile.TemporaryDirectory() as d:
            png = os.path.join(d, "p.png")
            p = subprocess.run([sys.executable, TOOL, "--duration", "2", "--png", png], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout[-500:])
            with open(png, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")
            p = subprocess.run([sys.executable, TOOL, "--vx", "5", "--no-sweep"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
