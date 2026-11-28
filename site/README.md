# Asimov hub site

The front door to the Shaddai Asimov Project: one cinematic page with a module
for every workstream in this repo.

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
- **three.js** for the hero: an instanced tree plot that grows over fifteen
  years, a trotting quadruped and a scan ring, with bloom. The hero is
  code-split so the rest of the page loads first.
- **GSAP + ScrollTrigger** for the entrance, scroll reveals, counters and the
  roadmap progress line.

## Budget (the ThinkPad gate)

Pixel ratio is capped, trees are instanced, bloom is skipped on small or touch
screens and drops itself if the frame rate falls under 40 fps, and the render
loop pauses when the hero is off-screen. `prefers-reduced-motion` turns off the
animation.

## Where the content comes from

| Section | Source |
|---|---|
| Modules, roadmap | `src/data/modules.js` (hand-written, one entry per repo folder) |
| Catalog | `src/data/tools.raw.json`, extracted from `docs/open-source-robotics-tools.md` (PR #1). Re-extract it if that doc changes. |
| Forest calculator | `src/data/species.js`, the same parameters and formulas as `sap-canopy/urban_forest_explainer.py` |
| Robot render | `public/media/mujoco-plot-quadruped.png`, the preview from `robotics/mujoco-starter/` |

Copy rules: no invented numbers, partnerships or token claims. Every number on
the page comes from the repo, and every projection carries the caveat
*Illustrative averages, not site-specific predictions.*
