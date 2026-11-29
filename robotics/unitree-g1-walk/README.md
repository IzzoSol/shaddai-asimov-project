# Unitree G1-scale walking pattern generator (sim only)

Original stdlib-only Python (CPU, no installs). It plans a straight walk for a humanoid
about the size of a Unitree G1 and checks it before anything is rendered or simulated.

- footstep plan with fail-closed stride / width / timing limits
- ZMP reference (stance foot in single support, linear hand-over in double support)
- cart-table (linear inverted pendulum) preview control with integral action,
  Riccati solved by iteration, 100 Hz CoM/ZMP rollout on both axes
- cycloid swing-foot height profile
- checks: ZMP inside the stance foot (single support) and inside the two-foot convex hull
  (double support); violations are listed, never hidden
- PNG preview and optional JSON timeline

```bash
python3 g1_walk_pattern.py                 # 8 steps, writes previews/g1_walk_pattern.png
python3 g1_walk_pattern.py --steps 12 --stride 0.25 --json walk.json
python3 g1_walk_pattern.py --self-test     # 12 checks
python3 tests/test_g1_walk.py              # 4 unittest cases
```

![walk preview](previews/g1_walk_pattern.png)

Top: footprints (blue left, green right), ZMP reference (grey), planned ZMP (orange),
CoM path (white). Bottom: lateral ZMP/CoM over time.

**Limits:** CoM height, foot size and stride limits are approximate G1-scale guesses,
not measured values. Constant CoM height, flat ground, straight line only, no joint-level
IK or dynamics yet, and nothing here talks to a real robot. MIT, like the rest of the repo.
