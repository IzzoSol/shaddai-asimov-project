# Robotics workbench for S.A.P.

This folder is where Asimov starts building with open-source robotics code. The curated catalog, licenses, and “what to build” notes live in [`docs/open-source-robotics-tools.md`](../docs/open-source-robotics-tools.md).

Nothing here is installed on `main`. Vendor checkouts go in `vendor/` (gitignored). We do not commit weights, CAD dumps, or other large binaries.

## What is actually runnable in this repo

| Path | Status | Machine |
|---|---|---|
| [`mujoco-starter/`](mujoco-starter/README.md) | **Runnable now.** Original plot quadruped, `./run.sh`. | CPU, including the 8 GB ThinkPad class of machine (and this Linux box) |
| [`scripts/fetch.sh`](scripts/fetch.sh) | **Runnable now.** Shallow-clones selected upstream repos into `vendor/`. | Any machine with `git` |
| Each `*/README.md` below | **Reference.** How to fetch, license, and run upstream. | See each file |

Isaac Sim, Isaac Lab, GR00T, Cosmos, ROS 2, Jetson, and the Asimov 1 kit are documented, not executed, until a GPU / Jetson / Ubuntu host exists. That is the same gate as [`docs/NVIDIA_STACK_VERDICT.md`](../docs/NVIDIA_STACK_VERDICT.md).

## Quick start

```bash
# 1. Walk the plot quadruped and write preview.png + walk.gif
cd robotics/mujoco-starter
./run.sh

# 2. See what you can fetch (nothing is cloned until you name a target)
../scripts/fetch.sh list

# 3. Optional: shallow-clone a permissive repo you intend to work in
../scripts/fetch.sh mini-pupper so-arm100 lerobot
```

`fetch.sh` uses `--depth 1` and `GIT_LFS_SKIP_SMUDGE=1`. It will not pull LFS CAD or model weights. `asimov-1` defaults to a software-only sparse checkout; pass `--full` only if you know you want the CAD.

## License rule

This repository is MIT. Upstream code stays in `vendor/<name>/` under **its** license. Do not copy GPL, CERN-OHL-S, or LGPL sources into `sap-canopy/`, `backend/`, or this starter. Permissive snippets can be vendored later with attribution if we actually need them.

## Project notes

| Project | Folder |
|---|---|
| Asimov 1 humanoid | [`asimov-1/`](asimov-1/README.md) |
| Isaac Lab / Isaac Sim | [`isaac-lab/`](isaac-lab/README.md) |
| Isaac GR00T | [`gr00t/`](gr00t/README.md) |
| NVIDIA Cosmos | [`cosmos/`](cosmos/README.md) |
| LeRobot | [`lerobot/`](lerobot/README.md) |
| Genesis | [`genesis/`](genesis/README.md) |
| OpenDogV3 | [`opendog-v3/`](opendog-v3/README.md) |
| Mini Pupper | [`mini-pupper/`](mini-pupper/README.md) |
| Open Duck Mini | [`open-duck-mini/`](open-duck-mini/README.md) |
| OpenArm | [`openarm/`](openarm/README.md) |
| SO-ARM100 | [`so-arm100/`](so-arm100/README.md) |
| Berkeley Humanoid Lite | [`berkeley-humanoid-lite/`](berkeley-humanoid-lite/README.md) |
| Open Source Leg | [`opensourceleg/`](opensourceleg/README.md) |
| ROS 2 | [`ros2/`](ros2/README.md) |
| Tnkr | [`tnkr/`](tnkr/README.md) |
| jetson-inference | [`jetson-inference/`](jetson-inference/README.md) |
