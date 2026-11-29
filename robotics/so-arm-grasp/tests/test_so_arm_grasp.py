"""Tests for so_arm_grasp.py (stdlib unittest). Run: python3 tests/test_so_arm_grasp.py"""
import os, sys, random, unittest, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import so_arm_grasp as s

BASE = dict(speed=1.0, speed_sd=0, jitter=0.0, grasp_z_sd=0.0, plug_mass=0.02, plug_h=0.03, plug_r=0.012,
            mu=0.5, grip_force=1.5, crush=3.0, safety=1.5, jaw_slack=0.008, pot_h=0.06, pot_r=0.035, release_h=0.02)


class T(unittest.TestCase):
    def test_self_test(self):
        self.assertEqual(s.main(["--self-test"]), 0)

    def test_default_run_passes_and_writes(self):
        d = tempfile.mkdtemp()
        png, jl = os.path.join(d, "a.png"), os.path.join(d, "a.jsonl")
        self.assertEqual(s.main(["--episodes", "12", "--png", png, "--jsonl", jl]), 0)
        self.assertTrue(open(png, "rb").read(8).startswith(b"\x89PNG"))
        fr = json.loads(open(jl).readline())
        self.assertEqual(len(fr["state"]), 6)

    def test_deterministic(self):
        a = s.simulate((0.17, -0.07), (0.19, 0.09), dict(BASE, jitter=0.003), random.Random(3))
        b = s.simulate((0.17, -0.07), (0.19, 0.09), dict(BASE, jitter=0.003), random.Random(3))
        self.assertEqual(a["land"], b["land"])

    def test_grasp_height_error_misses(self):
        r = s.simulate((0.18, -0.08), (0.18, 0.08), dict(BASE, grasp_z_sd=0.5), random.Random(0))
        self.assertFalse(r["ok"])

    def test_lands_in_pot(self):
        r = s.simulate((0.18, -0.08), (0.18, 0.08), BASE, random.Random(0))
        dx = r["land"][0] - 0.18; dy = r["land"][1] - 0.08
        self.assertLess((dx * dx + dy * dy) ** 0.5, 0.005)

    def test_fast_operator_fails_closed(self):
        self.assertEqual(s.main(["--episodes", "20", "--speed", "3"]), 1)

    def test_bad_input(self):
        self.assertEqual(s.main(["--mu", "0"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
