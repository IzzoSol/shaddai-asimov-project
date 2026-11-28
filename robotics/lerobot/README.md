# LeRobot (reference)

> **Scaffold:** [`../seedling-demo/to_lerobot.py`](../seedling-demo/to_lerobot.py) converts sim episodes to a LeRobotDataset. Written, not run (needs the PyTorch stack).

**Upstream:** https://github.com/huggingface/lerobot
**Docs:** https://huggingface.co/docs/lerobot
**License:** Apache-2.0
**Status:** reference now. Dataset and teleop work can start on CPU; training prefers a GPU.

```bash
../scripts/fetch.sh lerobot
```

**How to run (upstream):**

```bash
cd ../vendor/lerobot
# follow upstream install (PyTorch stack). Then, with an SO-ARM or a sim robot:
#   lerobot-record ...
#   lerobot-train ...
```

We do not pin a full PyTorch install in this repo so the ThinkPad gate stays honest.

**What Asimov can build:** a “place a seedling in a pot” or “plant a plot marker” demonstration dataset on the Hugging Face Hub, then a small policy that replays it. Pair with [`so-arm100`](../so-arm100/README.md) or [`openarm`](../openarm/README.md).
