# SO-ARM100 (reference)

> **Runnable now (CPU):** the arm simulates in our "place a seedling" demo, see [`../seedling-demo/`](../seedling-demo/README.md). Real hardware not tested.

**Upstream:** https://github.com/TheRobotStudio/SO-ARM100
**License:** Apache-2.0
**Status:** best first real hardware arm. Software pairs with LeRobot.

```bash
../scripts/fetch.sh so-arm100
```

SO-ARM101 / SO-ARM102 are successors in the same family (including kits listed on Tnkr). Start from this official repo unless a successor README says otherwise.

**How to run (upstream):** print or buy the kit, then use LeRobot’s teleop and record tools. Without hardware, practice the dataset format and simulation examples in LeRobot first.

**What Asimov can build:** a leader/follower setup that records “place a seedling” demonstrations and publishes them as a LeRobot dataset.
