#!/usr/bin/env python3
"""python3 tests/test_g1_walk.py  (stdlib unittest)"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "g1_walk_pattern.py")
spec = importlib.util.spec_from_file_location("g1w", TOOL)
g1w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g1w)


class G1Walk(unittest.TestCase):
    def test_self_test(self):
        p = subprocess.run([sys.executable, TOOL, "--self-test"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_longer_walk_stays_inside_support(self):
        r = g1w.plan(steps=12, stride=0.25)
        self.assertTrue(r["ok"], (r["ss_violations"][:3], r["ds_violations"][:3]))

    def test_rejects_bad_stride_cli(self):
        p = subprocess.run([sys.executable, TOOL, "--stride", "0.9", "--png", ""], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("REJECTED", p.stdout)

    def test_json_and_png_export(self):
        with tempfile.TemporaryDirectory() as d:
            js, png = os.path.join(d, "w.json"), os.path.join(d, "w.png")
            p = subprocess.run([sys.executable, TOOL, "--steps", "4", "--json", js, "--png", png], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout)
            r = json.load(open(js))
            self.assertEqual(len(r["rows"]), r["ticks"])
            self.assertTrue(any("swing" in row for row in r["rows"]))
            with open(png, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
