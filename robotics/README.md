# Robotics workbench for S.A.P.

This folder is where Asimov starts building with open-source robotics code. The curated catalog, licenses, and “what to build” notes live in [`docs/open-source-robotics-tools.md`](../docs/open-source-robotics-tools.md).

Nothing here is installed on `main`. Vendor checkouts go in `vendor/` (gitignored). We do not commit weights, CAD dumps, or other large binaries.

## Runnable vs scaffolded

| Path | Status | Machine |
|---|---|---|
| [`mujoco-starter/`](mujoco-starter/README.md) | **Runnable, tested.** Original plot quadruped. | CPU |
| [`menagerie-plot/`](menagerie-plot/README.md) | **Runnable, tested.** Unitree Go2, Unitree G1, Berkeley Humanoid stand in the plot (BSD-3-Clause models, fetched on demand). | CPU |
| [`seedling-demo/`](seedling-demo/README.md) | **Sim runnable, tested** (SO-ARM100 places a seedling, 3/3). Grasp is a kinematic shortcut. LeRobot conversion is a **scaffold, not run**. | CPU / PyTorch box |
| [`open-duck-mini-sim/`](open-duck-mini-sim/README.md) | **Runnable, tested.** Open Duck Mini stands and looks around. No walking. | CPU |
| [`asimov1-plot/`](asimov1-plot/README.md) | **Runnable, tested** as a kinematic showcase of the Asimov 1 humanoid. Not physics. | CPU |
| [`scripts/`](scripts/fetch.sh) | **Runnable, tested** (fetch, fetch-menagerie, fetch-open-duck, fetch-asimov1-sim). | any with git |
| [`gated/`](gated/README.md) | **Scaffolded, NOT run.** Isaac Lab, GR00T, full Asimov 1. Guard refusal on CPU verified only. | Linux + NVIDIA GPU |
| the other `*/README.md` | **Reference.** Fetch target, license, how to run upstream. | varies |

Everything runnable here is CPU-only. Upstream robot models are fetched on demand into gitignored `vendor/`; only our own MIT glue code and small preview images are committed.

## Quick start

```bash
# 1. Walk the plot quadruped and write preview.png + walk.gif
cd robotics/mujoco-starter
./run.sh

# 1b. Real robots in the same plot
../menagerie-plot/run.sh go2      # g1, berkeley_humanoid
../seedling-demo/run.sh --gif     # SO-ARM100 places a seedling
../open-duck-mini-sim/run.sh      # Open Duck Mini
../asimov1-plot/run.sh            # Asimov 1 humanoid (kinematic)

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
| Menagerie robots in the plot | [`menagerie-plot/`](menagerie-plot/README.md) |
| Place-a-seedling (SO-ARM100) | [`seedling-demo/`](seedling-demo/README.md) |
| Open Duck Mini sim | [`open-duck-mini-sim/`](open-duck-mini-sim/README.md) |
| Asimov 1 showcase | [`asimov1-plot/`](asimov1-plot/README.md) |
| GPU-gated setup | [`gated/`](gated/README.md) |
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
