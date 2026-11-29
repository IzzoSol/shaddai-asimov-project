#!/usr/bin/env python3
"""Unit tests for lerobot_bc.py (stdlib unittest + numpy). Run: python3 tests/test_lerobot_bc.py"""
import os, sys, tempfile, unittest, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lerobot_bc as L


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eps = L.demos(8, 5)

    def test_export_layout(self):
        with tempfile.TemporaryDirectory() as d:
            info = L.export(self.eps, d)
            for f in ("info.json", "episodes.jsonl", "tasks.jsonl", "stats.json"):
                self.assertTrue(os.path.exists(os.path.join(d, "meta", f)))
            self.assertEqual(L.validate(d), [])
            self.assertEqual(info["fps"], L.FPS)

    def test_stats_shapes(self):
        with tempfile.TemporaryDirectory() as d:
            L.export(self.eps, d)
            st = json.load(open(os.path.join(d, "meta", "stats.json")))
            self.assertEqual(len(st["action"]["mean"]), 6)

    def test_validator_catches_bad_index(self):
        with tempfile.TemporaryDirectory() as d:
            info = L.export(self.eps, d)
            p = os.path.join(d, info["data_path"].format(episode_chunk=0, episode_index=1))
            rows = [json.loads(l) for l in open(p)]
            rows[3]["frame_index"] = 99
            open(p, "w").writelines(json.dumps(r) + "\n" for r in rows)
            self.assertNotEqual(L.validate(d), [])

    def test_scorer_agrees_with_sim_on_demos(self):
        agree = sum(L.score_traj([f["state"] for f in e["frames"]], e["seed_xy"], e["pot_xy"])["ok"] == e["ok"]
                    for e in self.eps)
        self.assertGreaterEqual(agree, len(self.eps) - 1)

    def test_layouts_deterministic(self):
        self.assertEqual(L.layouts(3, 1), L.layouts(3, 1))

    def test_small_pipeline_runs(self):
        r = L.pipeline(n_train=20, n_test=4, steps=200, seed=2, quiet=True)
        self.assertEqual(r["test_layouts"], 4)
        self.assertLess(r["final_mse_norm"], 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
