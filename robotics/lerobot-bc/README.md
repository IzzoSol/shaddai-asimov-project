# lerobot-bc — LeRobot-style export + CPU behavior cloning (SIM ONLY)

Original code (MIT). Needs Python 3 + numpy. No PyTorch, no Hub access.

1. Generates varied seedling pick-and-place demos with `../so-arm-grasp/so_arm_grasp.py`.
2. Writes them in a LeRobot v2-style folder (`meta/info.json`, `episodes.jsonl`, `tasks.jsonl`,
   `stats.json`, `data/chunk-000/episode_NNNNNN.jsonl`, or `.parquet` if pyarrow is installed) and re-reads it to check
   indices, timestamps, shapes and totals.
3. Trains a small numpy MLP (state + seed/pot layout + time → next joint/gripper target) on the successful demos only.
4. Runs the policy closed-loop (servo speed limit enforced) on 30 held-out layouts and scores grasp/place with the
   demo sim's tolerances, next to a "replay the nearest demo" baseline.

```
python3 lerobot_bc.py --self-test            # 8/8
python3 tests/test_lerobot_bc.py             # 6/6
python3 lerobot_bc.py --out /tmp/lrds --png previews/lerobot_bc.png
```

Default run (seed 11, 120 demos → 114 used, 17,588 frames, ~5 s CPU): export valid; policy 10/30 placed,
nearest-demo replay 15/30. Policy failures: 7 missed grasps, 5 never closed, 7 missed pot, 1 never released.
Preview: loss curve (left), held-out rollouts top-down (right; green = placed).

Limits: the policy is weaker than replaying the nearest demo. Errors build up over the rollout, and time is an input
even though demo speed varies. The export follows the LeRobot v2 layout but was not produced or loaded by the
`lerobot` package. Kinematic sim only, so there are no contact forces in the rollout scoring.
Tried and dropped: 5-frame look-ahead targets (1/30), joint-space IK context features (2/30).
