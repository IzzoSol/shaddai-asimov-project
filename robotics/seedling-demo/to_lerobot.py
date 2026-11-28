#!/usr/bin/env python3
"""Convert seedling-demo/outputs/episode_*.npz into a LeRobotDataset (v3-style API).

STATUS: SCAFFOLD, NOT RUN. The simulator side (seedling.py) is tested; this converter
needs `pip install lerobot` (PyTorch stack) which we have not installed or run here.
The LeRobotDataset API changes between releases: check
https://huggingface.co/docs/lerobot and adjust add_frame()/save_episode() if needed.

Needs frames: run `./run.sh --frames` first so the npz files contain camera images.
Nothing is pushed to the Hub unless you pass --push.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np

JOINTS = ["Rotation", "Pitch", "Elbow", "Wrist_Pitch", "Wrist_Roll", "Jaw"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=Path(__file__).parent / "outputs")
    ap.add_argument("--repo-id", default="local/sap-place-seedling-sim")
    ap.add_argument("--push", action="store_true", help="push to the Hugging Face Hub (needs login)")
    a = ap.parse_args()
    from lerobot.datasets.lerobot_dataset import LeRobotDataset  # lazy: heavy import

    files = sorted(a.src.glob("episode_*.npz"))
    if not files:
        raise SystemExit(f"no episodes in {a.src}; run ./run.sh --frames first")
    first = np.load(files[0])
    if "frames" not in first.files:
        raise SystemExit("episodes have no camera frames; re-run ./run.sh --frames")
    h, w, c = first["frames"].shape[1:]
    features = {
        "observation.state": {"dtype": "float32", "shape": (6,), "names": JOINTS},
        "action": {"dtype": "float32", "shape": (6,), "names": JOINTS},
        "observation.images.top": {"dtype": "video", "shape": (h, w, c), "names": ["height", "width", "channels"]},
    }
    ds = LeRobotDataset.create(repo_id=a.repo_id, fps=int(first["fps"]), features=features, robot_type="so100_follower", use_videos=True)
    for f in files:
        ep = np.load(f); task = str(ep["task"])
        for s, act, img in zip(ep["state"], ep["action"], ep["frames"]):
            frame = {"observation.state": s, "action": act, "observation.images.top": img}
            try:
                ds.add_frame({**frame, "task": task})      # newer API
            except TypeError:
                ds.add_frame(frame, task=task)             # older API
        ds.save_episode()
        print("saved", f.name)
    if a.push:
        ds.push_to_hub()
    print("dataset at", ds.root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
