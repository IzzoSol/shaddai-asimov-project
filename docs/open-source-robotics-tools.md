# Open-source robotics tools Asimov can build with

A curated list for the **Shaddai Asimov Project** — the local-first layer between Treegens Proof-of-Tree planting and NVIDIA-style physical-AI digital twins. It is not limited to one talk or one site. Every entry below was checked against a real official URL and a published license. Anything we could not verify, or that is not actually open source, was left out.

**How to use this with the repo:** run notes and a fetch script live in [`robotics/`](../robotics/README.md). A CPU-only MuJoCo quadruped starter is already in the tree and does not need a GPU.

## The hardware gate

S.A.P. has to run on an **8 GB Windows ThinkPad with no NVIDIA GPU**, or be labelled knowledge / instruction-only. See [`NVIDIA_STACK_VERDICT.md`](NVIDIA_STACK_VERDICT.md) and [`AGENTS.md`](../AGENTS.md).

| Tag | Meaning |
|---|---|
| **Runnable now** | Fits the ThinkPad gate, or already runs in this repo |
| **Reference** | Clone, read, and plan here; execute later |
| **Future / GPU or Jetson** | Needs a discrete NVIDIA GPU, a Jetson, CUDA, or Ubuntu + ROS 2 |

Permissive licenses (Apache-2.0, MIT, BSD, Unlicense, CERN-OHL-P, OpenMDW) are preferred when we will fork or vendor code. Copyleft projects (GPL, CERN-OHL-S, LGPL) are still listed when they are the best tool, but they stay in `robotics/vendor/` and must not be copied into our MIT tree without following their terms.

## Built so far (all CPU, tested; see [`robotics/`](../robotics/README.md))

| Demo | What runs | Honest limit |
|---|---|---|
| [`mujoco-starter`](../robotics/mujoco-starter/README.md) | original quadruped trots through the tree plot | scripted gait |
| [`menagerie-plot`](../robotics/menagerie-plot/README.md) | Unitree Go2, Unitree G1, Berkeley Humanoid stand in the plot | holds a pose, no walking |
| [`seedling-demo`](../robotics/seedling-demo/README.md) | SO-ARM100 places a seedling in a pot (3/3), records episodes | kinematic grasp; LeRobot conversion written but not run |
| [`open-duck-mini-sim`](../robotics/open-duck-mini-sim/README.md) | Open Duck Mini stands, looks around | no walking policy wired |
| [`asimov1-plot`](../robotics/asimov1-plot/README.md) | Asimov 1 humanoid (27-DoF model) waves in the plot | kinematic only, not physics |
| [`gated/`](../robotics/gated/README.md) | Isaac Lab, GR00T, full Asimov 1 setup scripts | **not run** (no GPU host) |

## Top builds to start

Ranked by ease for this project, not by hype.

1. **Run the in-repo plot quadruped (easiest, already here).** [`robotics/mujoco-starter/`](../robotics/mujoco-starter/README.md) — original MIT model, MuJoCo Apache-2.0. `./run.sh` walks a small quadruped through a stylized tree plot and writes a PNG/GIF. CPU only. This is the first physical-AI sketch of a Proof-of-Tree inspection robot.

2. **Drop a real robot into that plot.** Fetch [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie) (`./robotics/scripts/fetch.sh mujoco-menagerie`) and swap the starter body for Mini Pupper, a Unitree Go2, or Berkeley Humanoid Lite. Licenses are **per model** — read the folder you use. Still CPU-friendly for viewing; training is heavier.

3. **Teach a desktop arm a planting task.** [LeRobot](https://github.com/huggingface/lerobot) (Apache-2.0) plus the [SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100) (Apache-2.0). Record a “place a seedling in a pot” demonstration dataset on the Hub, then replay it. The arm can be bought or 3D-printed; the software path works before the hardware arrives.

4. **Build a small walking robot you can actually afford.** [Open Duck Mini](https://github.com/apirrone/Open_Duck_Mini) or [Mini Pupper](https://github.com/mangdangroboticsclub/mini_pupper) (both Apache-2.0). Use them as a field inspector that walks a plot while EduTwin explains the canopy. [OpenDogV3](https://github.com/XRobots/openDogV3) (MIT) is the larger, more mechanical build.

5. **When a GPU or Jetson host exists: the physical-AI edge path.** [Isaac Lab](https://github.com/isaac-sim/IsaacLab) (BSD-3-Clause) to train, [Isaac GR00T](https://github.com/NVIDIA/Isaac-GR00T) (Apache-2.0 code; NVIDIA Open Model License weights) for a generalist policy, and [jetson-inference](https://github.com/dusty-nv/jetson-inference) (MIT) on the edge camera that verifies a real tree. [Asimov 1](https://github.com/menloresearch/asimov-1) is the brand-aligned humanoid, but its licenses are copyleft (CERN-OHL-S-2.0 hardware, GPL-2.0 software) and the kit is a serious build. Do not install any of this on the ThinkPad.

---

## Learn / build hubs

### [Tnkr](https://tnkr.ai)
**License:** the site is a product (free tier for public projects). **Each robot keeps its own license** — read it before you clone or remix. Leo is Tnkr’s build assistant, not an open-source tool.

A browser hub for robot CAD, wiring, firmware, and docs, with an AI assistant that can propose parts and remixes. **Asimov can use it to** sketch a Proof-of-Tree inspection robot and collect build files without touching the ThinkPad GPU gate. Fetch nothing into this repo from Tnkr until the project’s license is checked.

### [NVIDIA/skills](https://github.com/NVIDIA/skills)
**License:** Apache-2.0

Instruction-only agent skills for Physical AI, Isaac, Cosmos, and CUDA workflows. **Already adopted** in the SHADDAI skill set (see the stack verdict). **Asimov can use it to** plan Omniverse / Cosmos / SimReady work on the CPU machine, then hand a GPU host a precise runbook.

---

## Robot projects (hardware designs)

Listed with the more permissive, buildable projects first.

### Humanoids and bipeds

### [Asimov 1](https://github.com/menloresearch/asimov-1) — Menlo Research / Asimov Inc.
**License:** CERN-OHL-S-2.0 (hardware), GPL-2.0 (software). Docs: [docs.menlo.ai/asimov/1](https://docs.menlo.ai/asimov/1)

A 1.2 m, 35 kg, 25-DoF open humanoid: mechanical CAD, electrical CAD, simulation model, and onboard software. **Asimov can use it to** eventually build a brand-aligned walking companion that narrates a plot visit. Copyleft: keep checkouts in `robotics/vendor/`, do not fold CAD or firmware into our MIT tree. Default fetch is software-only; full CAD is large. **Future / kit + compute.**

### [Berkeley Humanoid Lite](https://github.com/HybridRobotics/berkeley-humanoid-lite)
**License:** MIT (code). Assets in [berkeley-humanoid-lite-assets](https://github.com/HybridRobotics/berkeley-humanoid-lite-assets) are CC-BY-SA-4.0.

A research humanoid stack you can simulate and, with parts, build. **Asimov can use it to** try a humanoid gait in MuJoCo under a permissive code license before committing to Asimov 1’s copyleft kit. **Reference now, hardware later.**

### [Open Duck Mini](https://github.com/apirrone/Open_Duck_Mini)
**License:** Apache-2.0 (runtime is in [Open_Duck_Mini_Runtime](https://github.com/apirrone/Open_Duck_Mini_Runtime), also Apache-2.0)

A ~42 cm biped inspired by Disney’s BDX droid, with a sub-$400 BOM and MuJoCo / RL walking policies. **Asimov can use it to** build a small, expressive plot ambassador that is cheap enough to actually assemble. **Reference / weekend hardware.**

### Quadrupeds

### [Mini Pupper](https://github.com/mangdangroboticsclub/mini_pupper) — MangDang
**License:** Apache-2.0

A small ROS + RL quadruped platform, including simulation and learning hooks. **Asimov can use it to** walk a camera through a nursery row and feed stills into the EduTwin story. Prefer this over Pupper V3 when you want a permissive license. **Reference / buy-or-build.**

### [Stanford Quadruped (Pupper)](https://github.com/stanfordroboticsclub/StanfordQuadruped)
**License:** MIT

Stanford Robotics Club’s open quadruped software. **Asimov can use it to** study a clean, short locomotion stack and port ideas into the MuJoCo starter. **Reference, CPU-friendly to read.**

### [OpenDogV3](https://github.com/XRobots/openDogV3) — XRobots
**License:** MIT

3D-printed quadruped with CAD, a bill of materials, and ODrive-based control. **Asimov can use it to** build a larger mechanical “plot dog” when you want every part printable and MIT-licensed. **Reference / workshop build.**

### [MIT Mini Cheetah software](https://github.com/mit-biomimetics/Cheetah-Software)
**License:** MIT

Control and simulation software from MIT Biomimetics for the Mini Cheetah family. **Asimov can use it to** study high-performance quadruped control and cite patterns in a slower educational walker. It is not a full open hardware kit for the original robot. **Reference.**

### [Pupper V3 monorepo](https://github.com/Nate711/pupperv3-monorepo)
**License:** GPL-3.0

Public code for Stanford Pupper v3 (also listed on Tnkr). **Asimov can use it to** compare a current Pupper generation against Mini Pupper, but the GPL means derivatives stay isolated in `vendor/`. **Reference, copyleft.**

### [Kangaroo](https://github.com/pal-robotics/kangaroo_robot) — PAL Robotics
**License:** Apache-2.0

Open robot description and walking-locomotion teaching stack, with a [MuJoCo simulation companion](https://github.com/pal-robotics/kangaroo_simulation). **Asimov can use it to** teach bipedal hopping / walking in sim as a contrast to the quadruped starter. **Reference.**

### Arms and mobile manipulators

### [SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100)
**License:** Apache-2.0

Low-cost leader/follower arm used throughout the LeRobot ecosystem (SO-ARM101/102 are successors in the same family). **Asimov can use it to** teleoperate a “plant a seedling / place a stake” task and log it as a LeRobot dataset. **Best first real hardware arm.**

### [OpenArm](https://github.com/enactic/openarm)
**License:** Apache-2.0

A fully open humanoid-scale arm aimed at contact-rich physical AI. **Asimov can use it to** move from desk-scale SO-ARM work to a stronger arm that could set markers, move a sapling pot, or later help with assistive tasks. **Reference / more ambitious hardware.**

### Assistive and health

### [Open Source Leg SDK](https://github.com/neurobionics/opensourceleg) — Neurobionics
**License:** LGPL-2.1

SDK for the University of Michigan Open Source Leg, a research prosthetic platform. **Asimov can use it to** keep a health / assistive thread next to the forest work: explainable rehab motion, logged like a Proof-of-Tree claim — clearly labelled research, not a medical device. Copyleft library rules apply if you link it. **Reference.**

### [OSL 2.0 hardware design](https://github.com/AIROB-Lab/The-AIROB-Open-Source-Leg-Prosthesis-OSL-2.0-Hardware-Design)
**License:** CERN-OHL-P-2.0 (permissive hardware)

Open prosthetic leg hardware in the OSL family. **Asimov can use it to** study a permissive hardware design if the assistive path becomes a real build. **Reference, not a product.**

### [Otto DIY libraries](https://github.com/OttoDIY/OttoDIYLib)
**License:** GPL-3.0

Official Arduino libraries for the small, 3D-printed Otto biped (walks, dances, avoids obstacles). **Asimov can use it as** the cheapest classroom robot that can stand next to EduTwin. GPL: keep forks in `vendor/`. **Easy education build, copyleft.**

---

## Simulation and training

### [MuJoCo](https://github.com/google-deepmind/mujoco)
**License:** Apache-2.0 (docs/images in `doc/` are CC BY 4.0)

DeepMind’s fast, accurate articulated-body simulator. Runs on CPU. **Asimov can use it to** simulate inspection robots and, later, people-scale motion in a plot, on the same class of machine that already runs EduTwin. This is the default sim for work in this repo.

### [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie)
**License:** per model (many Apache-2.0, BSD, or MIT — read the model’s directory)

Curated, high-quality robot models for MuJoCo. **Asimov can use it to** drop a real quadruped, arm, or humanoid into the plot scene without building meshes from scratch. Do not vendor the whole tree (meshes add up); fetch only the model you need.

### [Genesis](https://github.com/Genesis-Embodied-AI/genesis-world)
**License:** Apache-2.0

A general-purpose robotics / embodied-AI simulator, often faster than it looks on paper. **Asimov can use it to** try the same plot-walker in a second engine and compare. Some examples want a GPU; treat a ThinkPad run as experimental. **Reference, test before adopting.**

### [Gazebo (gz-sim)](https://github.com/gazebosim/gz-sim)
**License:** Apache-2.0

The current Open Robotics simulator, the usual partner to ROS 2. **Asimov can use it to** run a Mini Pupper or arm stack the way a field robot would talk to ROS, once an Ubuntu box exists. **Future / Ubuntu + ROS 2.**

### [Isaac Sim](https://github.com/isaac-sim/IsaacSim)
**License:** Apache-2.0 for the GitHub software; running a build also needs the [NVIDIA Isaac Sim additional software and materials license](https://www.nvidia.com/en-us/agreements/enterprise-software/isaac-sim-additional-software-and-materials-license/) (Omniverse Kit SDK, assets, etc.)

NVIDIA’s robot simulator on Omniverse: URDF/MJCF/CAD import, sensors, ROS bridge, synthetic data. **Asimov can use it to** turn a real plot (or a CAD canopy) into a photoreal twin and generate training images for tree verification. **Future / GPU. Knowledge-only on the ThinkPad.**

### [Isaac Lab](https://github.com/isaac-sim/IsaacLab)
**License:** BSD-3-Clause for the framework; `isaaclab_mimic` is Apache-2.0. Some Isaac Sim workflows pull in proprietary Kit components; Newton-backed workflows can be kit-less.

GPU-accelerated robot learning (RL, imitation, motion planning) with many built-in robots. **Asimov can use it to** train a walker or arm policy in a forest-like scene, then export the idea to MuJoCo for CPU demos. **Future / GPU.**

### [Newton](https://github.com/newton-physics/newton)
**License:** Apache-2.0

GPU physics engine on NVIDIA Warp, used as an Isaac Lab backend. **Asimov can use it** when a GPU host exists and you want a fully Apache stack under Isaac Lab. **Future / GPU.**

### [robosuite](https://github.com/ARISE-Initiative/robosuite)
**License:** MIT

Modular robot-learning benchmark on MuJoCo, strong for arms and tabletop tasks. **Asimov can use it to** prototype “pick up a seedling pot / insert a marker” tasks before buying an SO-ARM. **Reference, CPU-possible for small jobs.**

---

## Robot AI models and datasets

### [LeRobot](https://github.com/huggingface/lerobot)
**License:** Apache-2.0

Hugging Face’s PyTorch library for robot datasets, teleoperation, and pretrained policies, including the LeRobotDataset format on the Hub. **Asimov can use it to** record and share planting or inspection demonstrations, then train a small policy. The natural software home for SO-ARM100 and OpenArm work. **Reference now; training is happier on a GPU but dataset work can start on CPU.**

### [OpenPI](https://github.com/Physical-Intelligence/openpi)
**License:** Apache-2.0

Physical Intelligence’s open π-style robot policy models and tooling. **Asimov can use it to** try a strong generalist policy on an arm task once weights and a machine can handle it. **Future / GPU, permissive code.**

### [Isaac GR00T](https://github.com/NVIDIA/Isaac-GR00T)
**License:** Apache-2.0 (code), [NVIDIA Open Model License](https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/) (weights)

NVIDIA’s generalist robot foundation model (GR00T N1.7). **Asimov can use it to** post-train a policy that follows language in a plot (“walk to the tagged sapling, look at the trunk”). Do not vendor weights. **Future / GPU.**

### [NVIDIA Cosmos](https://github.com/NVIDIA/cosmos)
**License:** OpenMDW-1.1

World models, data, and tools for Physical AI (robots, vehicles, infrastructure). **Asimov can use it to** generate educational forest-growth video and synthetic site footage that EduTwin can narrate — the same Cosmos thread already in the project’s skills. **Future / GPU; instruction-only on the ThinkPad.**

---

## Frameworks, OS, and CAD

### [ROS 2](https://github.com/ros2/ros2)
**License:** Apache-2.0 (core packages such as [rcl](https://github.com/ros2/rcl); documented at [docs.ros.org](https://docs.ros.org))

The standard robot middleware: messages, transforms, launch, drivers. **Asimov can use it to** talk between a plot camera, a walker, and a verification node — the edge half of Proof-of-Tree. Not installed on the Windows ThinkPad. **Future / Ubuntu.**

### [Unitree ROS](https://github.com/unitreerobotics/unitree_ros)
**License:** BSD-3-Clause

ROS integration for Unitree platforms, whose models also appear in Menagerie and Isaac Lab. **Asimov can use it** if a Unitree quadruped becomes the field body. **Future / hardware + ROS 2.**

### [FreeCAD](https://github.com/FreeCAD/FreeCAD)
**License:** LGPL-2.1

Open-source parametric CAD that runs on ordinary laptops. **Asimov can use it to** design stakes, camera mounts, and plot fixtures, and to inspect STEP files coming from Tnkr or OpenArm, on the ThinkPad. **Runnable now.**

### [jetson-inference](https://github.com/dusty-nv/jetson-inference)
**License:** MIT

NVIDIA’s “Hello AI World” vision stack for Jetson (detect, segment, pose) with TensorRT. **Asimov can use it as** the first real camera program on an edge node that counts or identifies trees. **Future / Jetson.**

---

## Checked and not listed

We looked and then dropped these, so nobody has to re-investigate:

| Name | Why it is not listed |
|---|---|
| CubeBot (`VGlukhov-git/CubeBot` and the Tnkr page) | No published license on the GitHub repo |
| “RoboticPet”, “3D-MIMO2”, “M4-2DP” as seen in one video | No official licensed repository we could verify |
| Rhino (`petermcd1010/rhino_3d_models`) | Unlicense accessory CAD for Rhino arms, not an open robot |
| ChatGPT / Claude | Useful learning aids, not open source |
| NVIDIA Isaac ROS | Uses the NVIDIA Isaac ROS Software License, not an OSI license |
| Hello Robot Stretch ROS / stretch_body | No published SPDX license we could verify |

If a license appears later, it can be added here before anyone fetches it.

## Adding a new tool

1. Confirm a real official URL and a machine-readable or clearly stated license.
2. Add a short row or section in this file (name, license, what it does, what Asimov would build).
3. Add a `robotics/<name>/README.md` and a `fetch.sh` target if we might clone it.
4. If it is NVIDIA silicon-bound, add a verdict row in [`NVIDIA_STACK_VERDICT.md`](NVIDIA_STACK_VERDICT.md) **before** any install.
