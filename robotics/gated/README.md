# GPU-gated setup scripts (documented, NOT run)

These scripts were written from the upstream docs, but **we have not run them**: this repo's dev machines (a CPU-only Linux box and an 8 GB Windows ThinkPad) cannot host the stack. Treat them as a reviewed starting point, and read the upstream README before `--install`.

| Script | Stack | License | Needs |
|---|---|---|---|
| [`setup_isaac_lab.sh`](setup_isaac_lab.sh) | [Isaac Lab](https://github.com/isaac-sim/IsaacLab) (+ Isaac Sim) | BSD-3-Clause (Lab); Isaac Sim has extra NVIDIA terms | Linux + NVIDIA GPU |
| [`setup_gr00t.sh`](setup_gr00t.sh) | [Isaac GR00T N1.7](https://github.com/NVIDIA/Isaac-GR00T) | Apache-2.0 code; NVIDIA Open Model License weights | Linux, 16 GB+ VRAM to infer, 40 GB+ to fine-tune |
| [`setup_asimov1_full.sh`](setup_asimov1_full.sh) | [Asimov 1](https://github.com/menloresearch/asimov-1) full tree | CERN-OHL-S-2.0 + GPL-2.0 | no GPU, but a real build needs the kit/BOM |

Behaviour: each script refuses to run without Linux and a visible NVIDIA GPU (`_guard.sh`; the Asimov one skips the GPU check), clones code only (`GIT_LFS_SKIP_SMUDGE=1`, no weights), and only installs when you pass `--install` (Asimov: it runs upstream's own manifest check). We verified the guard refuses cleanly on a CPU box; nothing else here has been executed.

Per [`docs/NVIDIA_STACK_VERDICT.md`](../docs/NVIDIA_STACK_VERDICT.md): add a verdict row before installing any NVIDIA repo on a new machine.
