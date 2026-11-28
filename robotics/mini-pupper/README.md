# Mini Pupper (reference)

**Upstream:** https://github.com/mangdangroboticsclub/mini_pupper
**License:** Apache-2.0
**Status:** reference / buy-or-build. Simulation pieces may run where ROS 2 is available.

```bash
../scripts/fetch.sh mini-pupper
```

Related, different licenses: [Stanford Quadruped](https://github.com/stanfordroboticsclub/StanfordQuadruped) (MIT, `fetch.sh stanford-quadruped`) and [Pupper V3](https://github.com/Nate711/pupperv3-monorepo) (GPL-3.0, `fetch.sh pupper-v3`). Prefer this Apache repo when we will fork.

**How to run (upstream):** follow MangDang’s ROS / RL docs. On a machine without ROS 2, load a Menagerie or community MuJoCo model of the robot into the plot starter instead of running the full stack.

**What Asimov can build:** a small field inspector that walks a nursery row with a camera, while EduTwin tells the canopy story.
