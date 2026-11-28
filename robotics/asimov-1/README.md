# Asimov 1 (reference)

> **Runnable now (CPU):** the MuJoCo sim model renders in our plot, see [`../asimov1-plot/`](../asimov1-plot/README.md). Full CAD/kit setup: [`../gated/setup_asimov1_full.sh`](../gated/setup_asimov1_full.sh) (not run).

**Upstream:** https://github.com/menloresearch/asimov-1
**Docs:** https://docs.menlo.ai/asimov/1
**License:** CERN-OHL-S-2.0 (hardware), GPL-2.0 (software)
**Status:** reference only in this repo. Copyleft. Kit + compute.

Open 1.2 m, 25-DoF humanoid: CAD, electronics, sim model, and onboard software.

```bash
# Software / docs sparse checkout (default, no CAD)
../scripts/fetch.sh asimov-1

# Full tree, still no Git LFS blobs
../scripts/fetch.sh asimov-1 --full
```

Read `HARDWARE-LICENSE.txt` and `SOFTWARE-LICENSE.txt` in the checkout before you build or share a derivative. Keep all of it under `vendor/asimov-1/`. Do not copy firmware or CAD into our MIT tree.

**How to run (upstream, not on the ThinkPad):** follow the official manual for simulation first, then the DIY kit if you assemble one. There is no in-repo run script here because the licenses and the hardware/compute needs are outside the S.A.P. gate.

**What Asimov can build:** a brand-aligned walking companion that can eventually stand in a real plot while EduTwin explains the canopy. Start in sim, treat the kit as a later, approved hardware project.
