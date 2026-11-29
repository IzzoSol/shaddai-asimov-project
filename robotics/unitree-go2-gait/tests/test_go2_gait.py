#!/usr/bin/env python3
"""python3 tests/test_go2_gait.py  (stdlib unittest)"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "go2_trot_gait.py")
spec = importlib.util.spec_from_file_location("go2", TOOL)
go2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(go2)


class Go2Gait(unittest.TestCase):
    def test_self_test(self):
        p = subprocess.run([sys.executable, TOOL, "--self-test"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_sideways_trot_uses_abduction(self):
        r = go2.plan(vx=0.0, vy=0.25)
        self.assertTrue(r["ok"], r["fails"][:3])
        abd = [row["q"]["FL"][0] for row in r["rows"]]
        self.assertGreater(max(abd) - min(abd), math.radians(5))

    def test_stance_feet_do_not_slide(self):
        r = go2.plan(vx=0.3, wz=0.4)
        def world(row, leg):  # hip-frame foot -> world, using the logged CoM/body pose
            (cx, cy), yaw = row["com"], row["body"][2]
            p = row["foot"][leg]
            bx, by = p[0] + go2.HIP[leg][0], p[1] + go2.HIP[leg][1]
            return (cx + bx * math.cos(yaw) - by * math.sin(yaw), cy + bx * math.sin(yaw) + by * math.cos(yaw))
        for leg in go2.LEGS:
            for a, b in zip(r["rows"], r["rows"][1:]):
                if a["stance"][leg] and b["stance"][leg]:
                    self.assertLess(math.dist(world(a, leg), world(b, leg)), 1e-9)
            xs = [f[1] for f in r["footfalls"] if f[0] == leg]
            self.assertTrue(all(b > a for a, b in zip(xs, xs[1:])), (leg, xs))

    def test_rejects_bad_command_cli(self):
        p = subprocess.run([sys.executable, TOOL, "--vx", "5", "--png", ""], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("REJECTED", p.stdout)

    def test_unreachable_plan_exits_nonzero(self):
        p = subprocess.run([sys.executable, TOOL, "--vx", "1.2", "--freq", "0.6", "--png", ""], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout)

    def test_json_and_png_export(self):
        with tempfile.TemporaryDirectory() as d:
            js, png = os.path.join(d, "g.json"), os.path.join(d, "g.png")
            p = subprocess.run([sys.executable, TOOL, "--gait", "walk", "--vx", "0.1", "--cycles", "2", "--json", js, "--png", png],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout)
            with open(js) as f:
                r = json.load(f)
            self.assertEqual(len(r["rows"]), r["ticks"])
            self.assertTrue(all(v is not None for row in r["rows"] for v in row["q"].values()))
            with open(png, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
