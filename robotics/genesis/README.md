# Genesis (reference)

**Upstream:** https://github.com/Genesis-Embodied-AI/genesis-world
**Docs:** https://genesis-world.readthedocs.io
**License:** Apache-2.0
**Status:** reference. Some examples want a GPU; treat a ThinkPad run as experimental.

```bash
../scripts/fetch.sh genesis
```

**How to run (upstream):** follow the official quick start after a local venv install. If a GPU is missing, try a tiny CPU example first and stop if memory or shaders fall over. The supported CPU path in this repo remains the [MuJoCo starter](../mujoco-starter/README.md).

**What Asimov can build:** a second-engine version of the plot walker, used to compare speed and contact behaviour with MuJoCo before we standardise on one sim for demos.
