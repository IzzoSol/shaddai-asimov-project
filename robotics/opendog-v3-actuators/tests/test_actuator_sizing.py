#!/usr/bin/env python3
"""python3 tests/test_actuator_sizing.py  (stdlib unittest)"""
import csv
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "actuator_sizing.py")
spec = importlib.util.spec_from_file_location("od", TOOL)
od = importlib.util.module_from_spec(spec)
spec.loader.exec_module(od)


class ActuatorSizing(unittest.TestCase):
    def test_self_test(self):
        p = subprocess.run([sys.executable, TOOL, "--self-test"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_default_run_writes_csv_and_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            c, g = os.path.join(tmp, "a.csv"), os.path.join(tmp, "a.png")
            p = subprocess.run([sys.executable, TOOL, "--csv", c, "--png", g], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            rows = list(csv.reader(open(c)))
            self.assertIn("PLANNING ESTIMATE", rows[0][0])
            self.assertEqual([r[0] for r in rows[2:]], ["abd", "hip", "knee"])
            self.assertTrue(all(r[1] == "4" and r[2].startswith("example-") for r in rows[2:]))
            self.assertEqual(open(g, "rb").read(8), b"\x89PNG\r\n\x1a\n")

    def test_overloaded_robot_fails_closed(self):
        p = subprocess.run([sys.executable, TOOL, "--mass", "30", "--dyn", "2", "--csv", "", "--png", ""],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("NONE PASSES", p.stdout)

    def test_bad_input_rejected(self):
        p = subprocess.run([sys.executable, TOOL, "--vbus", "100", "--csv", "", "--png", ""], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout)

    def test_chosen_actuator_meets_demand(self):
        s = od.size(od.demand())
        for j in od.JOINTS:
            v = s["joints"][j]; c = v["chosen"]
            self.assertGreaterEqual(c["stall_torque_out_nm"], v["peak_tau_nm"] * 1.3 - 1e-9, j)
            self.assertGreater(c["speed_margin_rad_s"], 0)
            self.assertLessEqual(c["i_rms_a"], od.MOTORS[c["motor"]]["i_cont"])

    def test_faster_trot_costs_more_energy(self):
        slow = od.size(od.demand(vx=0.4))["battery"]["actuator_mean_w"]
        fast = od.size(od.demand(vx=1.0))["battery"]["actuator_mean_w"]
        self.assertGreater(fast, slow)

    def test_regen_lowers_energy(self):
        d = od.demand(vx=1.0)
        self.assertLess(od.size(d, regen=0.5)["battery"]["actuator_mean_w"], od.size(d)["battery"]["actuator_mean_w"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
