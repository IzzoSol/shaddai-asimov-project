# Notices

## Asimov 1 model data
`public/models/asimov.bin` and `asimov.json` are derived from the Asimov 1 simulation model by
Menlo Research: https://github.com/menloresearch/asimov-1

- Licence: CERN-OHL-S-2.0. Full text: `third_party/asimov-1/HARDWARE-LICENSE.txt`
- Modifications: meshes split into connected components, decimated to about 320k triangles,
  quantized, and given display colours chosen by us. `tools/build_assets.py` is the conversion script. Part numbers are matched from Menlo's CAD by `tools/match_parts.py` and `tools/step_measure.py`.
- Original URDF: `third_party/asimov-1/asimov_1_25dof.urdf`

Because this licence is strongly reciprocal, keep these notices and publish this project's source
wherever the derived model files are distributed. This is not legal advice.

This is an independent project, not affiliated with or endorsed by Menlo Research. The Menlo "m"
mark is part of the source geometry; get their permission before using the robot in advertising.

## Reference photos
`reference/` holds photos used only as a colour reference. They are git-ignored, are not in the
build, and should not be republished without permission.
