# Asimov 1 humanoid in the tree plot

**Status: runnable now (CPU, tested), as a kinematic showcase.** Not a physics or balance demo.

Loads the 27-DoF MuJoCo model from [menloresearch/asimov-1](https://github.com/menloresearch/asimov-1) (`sim-model/`, fetched sparsely, ~120 MB, **never committed**). It has a fixed base, so we set joint angles directly (an arm wave plus a look-around) and render. Upstream lists a locomotion policy on its roadmap; we do not claim one.

```bash
cd robotics/asimov1-plot
./run.sh                       # fetch sim-model, write outputs/asimov1.png + .gif
./run.sh --frames 24 --no-render
```

[`preview.png`](preview.png) is a sample frame. Rendering the 195k-triangle waist mesh on software GL takes about 20-30 s.

## License care

Upstream is dual-licensed: **CERN-OHL-S-2.0** (hardware) and **GPL-2.0** (software), and it is unclear which covers `sim-model/`. So the model stays in gitignored `vendor/`, and this repo commits only our own MIT glue code plus a rendered preview image of it. Do not copy upstream files into the MIT tree. If we ship the preview image publicly, credit "Asimov 1 by Menlo Research / Asimov Inc, CERN-OHL-S-2.0".

Building the real robot (kit, BOM, CAD): see [`../gated/setup_asimov1_full.sh`](../gated/setup_asimov1_full.sh) and the [assembly manual](https://manual.asimov.inc).
