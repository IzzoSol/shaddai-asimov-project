#!/usr/bin/env python3
"""python3 tests/test_duck_walk.py  (stdlib unittest)"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "duck_walk_gait.py")
spec = importlib.util.spec_from_file_location("duck", TOOL)
duck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(duck)


class DuckWalk(unittest.TestCase):
    def test_self_test(self):
        p = subprocess.run([sys.executable, TOOL, "--self-test"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_backward_walk_passes_and_moves_back(self):
        r = duck.plan(step_len=-0.03)
        self.assertTrue(r["ok"], r["fails"][:3])
        self.assertLess(r["rows"][-1]["com"][0], -0.2)

    def test_joint_targets_reproduce_feet(self):
        # rebuild each ankle in the world from logged CoM, yaw and joints; must match the planned feet
        r = duck.plan(step_len=0.03, turn=math.radians(10))
        worst = 0.0
        for row in r["rows"]:
            (cx, cy), th = row["com"], row["yaw"]
            for s in "LR":
                (x, y, z), _ = duck.fk(row["q"][s])
                hx, hy = duck.rot(0.0, duck.SGN[s] * duck.HIP_Y, th)
                wx, wy = duck.rot(x, y, th)
                f = row["feet"][s]
                worst = max(worst, math.dist((cx + hx + wx, cy + hy + wy), f[:2]),
                            abs(z + duck.HIP_Z - duck.ANKLE_H - row["lift"][s]))
        self.assertLess(worst, 1e-12)

    def test_head_looks_into_turn(self):
        r = duck.plan(step_len=0.0, turn=math.radians(15))
        self.assertGreater(max(row["head"][1] for row in r["rows"]), 0.3)
        r = duck.plan(step_len=0.0, turn=math.radians(-15))
        self.assertLess(min(row["head"][1] for row in r["rows"]), -0.3)

    def test_rejects_bad_command_cli(self):
        p = subprocess.run([sys.executable, TOOL, "--turn-deg", "45", "--png", ""], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout)
        p = subprocess.run([sys.executable, TOOL, "--step-len", "0.06", "--t-ss", "0.12", "--t-ds", "0.03", "--png", ""],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout)

    def test_cli_writes_png_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            png, js = os.path.join(d, "a.png"), os.path.join(d, "a.json")
            p = subprocess.run([sys.executable, TOOL, "--mode", "turn", "--png", png, "--json", js], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            with open(png, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")
            with open(js) as f:
                data = json.load(f)
            self.assertEqual(len(data["timeline"]), data["ticks"])
            self.assertEqual(len(data["timeline"][0]["q"]["L"]), 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
