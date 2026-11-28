# Open-Source Tools Shortlist

Checked 2026-11-28. Licences below come from secondary comparisons and
this repo's own verified notes — re-verify each licence file at adoption
time before depending on it. Everything here is a dependency candidate,
not vendored code: this repo stays original work on permissive
foundations.

## The robot itself (Menlo Research)

- **Asimov-1 hardware designs** — CERN-OHL-S-2.0 (see NOTICE.md).
  Real CAD source: `menloresearch/asimov-1` — 25-DOF URDF, 26 STL
  link meshes, MuJoCo XML, 167-entry fabrication manifest.
- **Menlo code** — GPL-2.0. Copyleft: reference and interoperate,
  do not copy into this MIT repo.
- **menlo-sdk** — Apache-2.0, Python 3.12+. Note: the SDK is not an
  E-stop; guarding stays the caller's job, which is what our Motion
  Governor is for.

## Simulation and training

- **MuJoCo** — Apache-2.0. Best contact physics; runs on CPU.
  Asimov-1 already ships a MuJoCo XML, so this is the natural sim.
- **Isaac Lab** — BSD-3-Clause (some extensions Apache-2.0), on
  Isaac Sim (Apache-2.0 source; some NVIDIA components under NVIDIA
  terms). GPU-parallel policy training, off-board only.
- **Gazebo Sim** — Apache-2.0. Use when ROS 2 integration matters.

## Middleware and planning

- **ROS 2** — Apache-2.0. The glue layer if the stack grows past
  single-process tools.
- **MoveIt 2** — BSD-3-Clause. Arm motion planning.
- **LeRobot** — Apache-2.0. Learning-based manipulation pipelines.

## How we use them

Permissive tools (Apache-2.0, BSD) are installed as dependencies and
built on top of. Copyleft sources (Menlo GPL-2.0 code, CERN-OHL-S
hardware) are referenced with attribution, never copied into this
repo's MIT code. Ideas and math are free; implementations here are
original.

## Asimov-specific training code (found 2026-11-28)

- **menloresearch/isaac_asimov** — BSD-3-Clause. Menlo's own Isaac Lab
  RL training pipeline for the Asimov-1 walking policy (PPO + motion
  priors). The direct path if we train policies for this robot.
- **openhorizon-labs/asimov-v1-policies** — Apache-2.0. Community
  get-up / safe-fall policies trained in MuJoCo Warp; SIM ONLY,
  hardware-blocked by the same DAMP latch we label in this repo.
