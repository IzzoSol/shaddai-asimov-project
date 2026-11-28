# Isaac GR00T (reference, GPU)

> **Gated setup script (not run):** [`../gated/setup_gr00t.sh`](../gated/setup_gr00t.sh)

**Upstream:** https://github.com/NVIDIA/Isaac-GR00T
**Product page:** https://developer.nvidia.com/isaac/gr00t
**License:** Apache-2.0 (code). Weights: [NVIDIA Open Model License](https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/).
**Status:** future / GPU. Do not vendor weights.

```bash
../scripts/fetch.sh isaac-gr00t
```

The fetch is code only (`GIT_LFS_SKIP_SMUDGE=1`). Download weights separately, on a GPU machine, after you accept the model license, and keep them off git.

**How to run (upstream, GPU host):** follow the repo README for GR00T N1.7 setup, then try a language-conditioned policy on a simulated arm or humanoid before any field robot.

**What Asimov can build:** a generalist “walk to the tagged sapling and look at the trunk” policy, post-trained on our own plot demonstrations (LeRobot datasets). Edge deployment belongs with Jetson, not the ThinkPad.
