# "Place a seedling": SO-ARM100 sim + dataset scaffold

**Simulator: runnable now (CPU, tested, 3/3 episodes placed the seedling in the pot).** **LeRobot conversion: scaffold, not run.**

The arm is the SO-ARM100 model from [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/main/trs_so_arm100) (Apache-2.0). A scripted damped-least-squares IK policy picks a small seedling and drops it into a pot, and every episode is saved as `outputs/episode_NNN.npz` (6-D joint `state`, 6-D `action`, `fps`, `task`, and optional 320x240 camera `frames`).

```bash
cd robotics/seedling-demo
./run.sh --episodes 3            # state/action only
./run.sh --episodes 3 --gif      # also writes outputs/episode0.gif
./run.sh --frames                # include camera frames (needed for LeRobot video)
```

[`preview.png`](preview.png) shows four moments of one episode (reach, lift, over the pot, released).

## Honest limits

- The grasp is a **kinematic shortcut**: while "closed", the seedling is carried at the tool point. Small-jaw contact grasping is unreliable in sim, and we did not want a demo that only looks like it works. This is good for plumbing a data pipeline and a policy interface; it is **not** a grasp benchmark.
- The "policy" is scripted IK, so the dataset has no human variation yet. The seedling start position is lightly randomized per seed.
- Positions are tuned to the arm's reachable region (it reaches toward -y in the Menagerie model).

## LeRobot path (scaffold)

[`to_lerobot.py`](to_lerobot.py) turns the npz episodes into a `LeRobotDataset`. It has **not been run**: it needs `pip install lerobot` (PyTorch stack), and the LeRobotDataset API moves between releases, so expect to adjust `add_frame`/`save_episode`. It never pushes to the Hub unless you pass `--push`.

```bash
pip install lerobot                # on a machine you are happy to put PyTorch on
./run.sh --episodes 10 --frames
python to_lerobot.py --repo-id <you>/sap-place-seedling-sim
```

Then train with `lerobot-train` (GPU recommended) and, with real hardware, record human teleop demos on a physical [SO-ARM100](../so-arm100/README.md) instead of the scripted ones. Upstream docs: https://huggingface.co/docs/lerobot
