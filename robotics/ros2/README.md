# ROS 2 (reference, Ubuntu)

**Upstream (meta):** https://github.com/ros2/ros2
**Docs:** https://docs.ros.org
**License:** Apache-2.0 for core packages (e.g. https://github.com/ros2/rcl)
**Status:** future / Ubuntu. Not installed on the Windows ThinkPad.

There is no `fetch.sh` target for the whole ROS 2 desktop distro — install it with the official Ubuntu packages when a Linux edge box exists.

**How to run (upstream):** install Humble or Jazzy from the ROS docs, then bring up Mini Pupper, a camera node, or `unitree_ros` (`../scripts/fetch.sh unitree-ros`, BSD-3-Clause).

**What Asimov can build:** the middleware between a plot camera, a walker, and a verification node — the edge half of Proof-of-Tree.
