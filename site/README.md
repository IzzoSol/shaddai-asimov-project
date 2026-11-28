# Asimov hub site

The front door to the Shaddai Asimov Project: a cinematic, tabbed hub for every
robotics workstream in this repo, with a card and a detail page for each project.

```bash
npm install
npm run dev       # http://localhost:5173
npm run build     # static files in dist/ (relative base, works from any subpath)
npm run preview   # serve the build on :4173
```

## Stack

- **Vite** for dev and build. No framework.
- **SH-UI** — Izzo's design system from `IzzoSol/shaddai-design-studio`
  (`sh-ui/sh-ui.css`), vendored as `src/styles/sh-ui.css`. Buttons, tabs,
  fields, cards, badges and empty states all use its classes and tokens.
- **three.js** for the hero: a showcase that cycles between a humanoid, a
  trotting quadruped and a pick-and-place arm in front of a tree backdrop, with
  bloom, plus a bounding-box viewer in the Asimov-1 parts explorer. The hero is
  code-split so the rest of the page loads first.
- **GSAP + ScrollTrigger** for the entrance, scroll reveals, counters and the
  roadmap progress line.

## Budget (the ThinkPad gate)

Pixel ratio is capped, trees are instanced, bloom is skipped on small or touch
screens and drops itself if the frame rate falls under 40 fps, and the render
loop pauses when the hero is off-screen. `prefers-reduced-motion` turns off the
animation.

## Add a project

Everything on the Projects grid comes from [`src/data/projects.json`](src/data/projects.json).
Append an object and rebuild; the card, the tab count and the detail page
(`#/p/<id>`) appear automatically.

```json
{
  "id": "my-robot", "title": "My robot", "category": "quadrupeds", "status": "reference",
  "summary": "One honest sentence.",
  "image": "media/my-robot.png", "alt": "What the picture shows",
  "path": "robotics/my-robot/", "license": "MIT", "copyleft": false,
  "catalog": "Mini Pupper",
  "run": "cd robotics/my-robot\n./run.sh",
  "real": ["What actually works"], "limits": ["What does not yet"],
  "links": [{ "label": "Upstream", "url": "https://github.com/…" }], "tags": ["ROS 2"]
}
```

`category` must be one of the ids in `categories` (add a new category there and
it gets its own tab). `status` is one of `live`, `tested`, `scaffold`,
`reference`, `gated`, `kit`, `planned`. `catalog` can name an entry from the
open-source catalog to pull its license, link and use text. Put images in
`public/media/`. Say what runs and what doesn't. No invented numbers or
partnerships.

## Where the content comes from

| Section | Source |
|---|---|
| Projects, tabs, detail pages | `src/data/projects.json` |
| Repo map, roadmap | `src/data/modules.js` (hand-written, one entry per repo folder) |
| Asimov-1 parts explorer | `src/data/asimov1-parts.json`, compacted from `asimov-1-tech/data/parts.json` (273 parts). CERN-OHL-S-2.0 source model, so keep the notices. |
| Catalog | `src/data/tools.raw.json`, extracted from `docs/open-source-robotics-tools.md` (PR #1). Re-extract it if that doc changes. |
| Forest calculator | `src/data/species.js`, the same parameters and formulas as `sap-canopy/urban_forest_explainer.py` |
| Robot renders | `public/media/*.png`, previews from `robotics/` on PR #1 (mujoco-starter, menagerie-plot, seedling-demo, open-duck-mini-sim, asimov1-plot). The Asimov-1 image carries its upstream credit. |

Copy rules: no invented numbers, partnerships or token claims. Every number on
the page comes from the repo, and every projection carries the caveat
*Illustrative averages, not site-specific predictions.*
