# Open Duck Mini: a small "plot ambassador"

**Status: runnable now (CPU, tested).** The standing and look-around demo works. **Walking is not included.**

Model: [apirrone/Open_Duck_Mini](https://github.com/apirrone/Open_Duck_Mini) v2 MJCF (Apache-2.0, ~28 MB with meshes, fetched sparsely and never committed).

```bash
cd robotics/open-duck-mini-sim
./run.sh                    # fetch model, run, write outputs/open_duck.png + .gif
./run.sh --no-render        # physics only (runs in about a second)
```

The leg pose (hip pitch -0.02, knee 0.2, ankle -0.18 rad) was found by a small grid search for an upright stance (torso height 0.19 m, uprightness 0.997 after 6 s). Then the duck turns its head, nods, and wiggles its antennae at the trees. [`preview.png`](preview.png) is a sample frame.

Rendering this mesh-heavy model on a software GL box is slow (about 30 s for 20 frames), so defaults are small. Raise `--stride`/`--width` knowingly.

## Walking, honestly

Upstream ships pretrained ONNX walking policies (`BEST_WALK_ONNX_2.onnx` in the repo) and RL training in a separate Playground repo. We did **not** wire those up: they need the upstream observation pipeline, and `apirrone/Open_Duck_Playground` has **no license file**, so we neither vendored nor recommend copying it. Path forward: run the upstream MuJoCo walking script from the Open_Duck_Mini README, or train your own policy (Isaac Lab / MuJoCo Playground on a GPU host).

**Mini Pupper** is documented in [`../mini-pupper/`](../mini-pupper/README.md) but has no sim demo here.
