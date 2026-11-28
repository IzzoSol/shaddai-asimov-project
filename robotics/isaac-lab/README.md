# Isaac Lab and Isaac Sim (reference, GPU)

> **Gated setup script (not run):** [`../gated/setup_isaac_lab.sh`](../gated/setup_isaac_lab.sh)

**Isaac Lab:** https://github.com/isaac-sim/IsaacLab
**License:** BSD-3-Clause (framework); `isaaclab_mimic` is Apache-2.0. Some Isaac Sim-backed workflows pull in NVIDIA Kit terms.

**Isaac Sim:** https://github.com/isaac-sim/IsaacSim
**License:** Apache-2.0 for the GitHub software, plus the [Isaac Sim additional software and materials license](https://www.nvidia.com/en-us/agreements/enterprise-software/isaac-sim-additional-software-and-materials-license/) for Omniverse Kit, assets, and related components.

**Status:** future / GPU. Knowledge-only on the 8 GB ThinkPad. Do not install here without a new row in `docs/NVIDIA_STACK_VERDICT.md`.

```bash
# Only on a machine that actually has the GPU headroom
../scripts/fetch.sh isaac-lab
# isaac-sim is a full application source tree — fetch only when you intend to build it
```

**How to run (upstream, GPU host):** follow [Isaac Lab’s docs](https://isaac-sim.github.io/IsaacLab) for the Isaac Sim version that matches your branch. Train or replay a locomotion / manipulation task, then export a clip or policy for the CPU MuJoCo starter to demonstrate.

**What Asimov can build:** a forest-like training scene where a walker or arm learns tree-adjacent tasks (approach a marker, look at a trunk), with photoreal Isaac Sim data if we need it. Newton-backed Lab workflows are the more open path when we can avoid Kit.
