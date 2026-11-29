# Asimov hub site

The front door to the Shaddai Asimov Project: a cinematic, tabbed hub for every
robotics workstream in this repo, with a card and a detail page for each project.

Live: **https://izzosol.github.io/shaddai-asimov-project/**

```bash
npm install
npm run dev       # http://localhost:5173
npm run build     # static files in dist/ (relative base, works from any subpath)
npm run preview   # serve the build on :4173
npm run reel      # re-render the HyperFrames reel into public/media/ (optional)
npm run lint:visual  # design-studio visual linter against the preview (needs playwright)
```

## Stack

- **Vite** for dev and build. No framework.
- **SH-UI** — Izzo's design system from `IzzoSol/shaddai-design-studio`
  (`sh-ui/sh-ui.css`), vendored as `src/styles/sh-ui.css`. Buttons, tabs,
  fields, cards, badges and empty states all use its classes and tokens.
- **Open robot models** in `public/models/` (Unitree G1, Unitree Go2, Franka Panda) from MuJoCo Menagerie, licences in `public/models/CREDITS.md`. Loaded with three.js `GLTFLoader` + MeshoptDecoder, lazily, one compressed GLB per robot.
- **three.js** for the hero: a robotics lab floor where racks power up while
  the camera visits a humanoid, a trotting quadruped and a pick-and-place arm,
  with bloom, plus a bounding-box viewer in the Asimov-1 parts explorer. The
  hero is code-split so the rest of the page loads first.
- **GSAP + ScrollTrigger** for the cinematic intro (`src/intro.js`: letterbox,
  boot lines, a rapid cut through the categories, the wordmark drawing itself,
  then a shutter opening on the live hero), the pinned horizontal chapter reel,
  scroll reveals, counters and the roadmap progress line.
- **HyperFrames** ([heygen-com/hyperframes](https://github.com/heygen-com/hyperframes),
  Apache-2.0, free, renders locally) for the 15-second reel in the hero's
  "Watch the reel" dialog. The composition is plain HTML + GSAP in
  [`reel/index.html`](reel/index.html), using the same SH-UI tokens as the site;
  `reel/render.sh` renders it with `npx hyperframes render` and re-encodes a
  ~400 KB web MP4 plus poster into `public/media/`. No account or paid service.
- **Design-studio visual linter** — `tools/dash-visual-lint.js` vendored
  unchanged from `IzzoSol/shaddai-design-studio`. `tools/visual-lint.mjs`
  supplies the linter's page contract in the headless page only (one view per
  section and per project tab) and exits 0 clean / 1 findings / 2 could not check.

## The intro

Plays once per browser session, never for `prefers-reduced-motion` or deep
links (`#tab=…`, `#/p/…`), and can be skipped with the button, Esc, Enter,
Space or the mouse wheel. Add `?intro=1` to the URL to force it.

## Budget (the ThinkPad gate)

Pixel ratio is capped, racks are instanced, bloom is skipped on small or touch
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
`reference`, `gated`, `kit`, `planned`, `slot` (a reserved placeholder with no claims). `catalog` can name an entry from the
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
| Asimov-1 Tech project | `src/data/projects.json` entry `asimov1-tech`, sourced from `asimov-1-tech/` on main (tools, CLI, MCP, knowledge, policies, tests) |
| Chapter reel | built from `categories` in `src/data/projects.json` |
| Forest calculator | `src/data/species.js`, the same parameters and formulas as `sap-canopy/urban_forest_explainer.py` |
| Video reel | `reel/index.html` (HyperFrames), rendered to `public/media/hub-reel.mp4` |
| Robot renders | `public/media/*.png`, previews from `robotics/` on PR #1 (mujoco-starter, menagerie-plot, seedling-demo, open-duck-mini-sim, asimov1-plot). The Asimov-1 image carries its upstream credit. |

Copy rules: no invented numbers, partnerships or token claims. Every number on
the page comes from the repo. Scope is robotics and AI tech; the Forest Twin is one tab, framed as a digital twin a field robot would walk. The S.A.P. tech tab is a reserved slot until its scope is confirmed.
