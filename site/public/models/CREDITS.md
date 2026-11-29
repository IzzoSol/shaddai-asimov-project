# Hero robot models — credits and licences

The three robots in the landing scene are real, open models. They are not
Asimov-1 (whose mesh is copyleft and is not in this tree). Each file is a
meshopt-compressed glTF derived from [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie)
(commit referenced by the GLB pack below). The robots stay under their
original licences; only the container format changed.

| File | Robot | Role on this site | Licence | Copyright |
|---|---|---|---|---|
| `unitree_g1.glb` | Unitree G1 (LOD1) | Hero humanoid | BSD-3-Clause | 2016–2023 HangZhou YuShu TECHNOLOGY CO.,LTD. ("Unitree Robotics") |
| `unitree_go2.glb` | Unitree Go2 (LOD1) | Hero quadruped | BSD-3-Clause | 2016–2022 HangZhou YuShu TECHNOLOGY CO.,LTD. ("Unitree Robotics") |
| `franka_panda.glb` | Franka Emika Panda | Hero arm | Apache-2.0 | Franka Emika (see `LICENSE-franka-panda.txt`) |

Full licence texts sit next to the files:

- `LICENSE-unitree-g1.txt`
- `LICENSE-unitree-go2.txt`
- `LICENSE-franka-panda.txt`

Source meshes: the matching folders in MuJoCo Menagerie (`unitree_g1`,
`unitree_go2`, `franka_emika_panda`). Converted GLBs used here come from
the per-model-licensed pack [codepawl/menagerie-glb](https://huggingface.co/datasets/codepawl/menagerie-glb),
which restates the original licences and asks that Menagerie be cited:

```
Zakka, Kevin and Tassa, Yuval and MuJoCo Menagerie Contributors.
MuJoCo Menagerie: A collection of high-quality simulation models for MuJoCo.
https://github.com/google-deepmind/mujoco_menagerie
```

Neither Unitree, Franka Emika, nor the Menagerie authors endorse this
project. Names are used only to identify the models.

The poses on the landing page (a wave, a trot, a reach) are illustrative
and are not recorded robot footage.
