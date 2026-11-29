# Asimov hub site

The front door to the Shaddai Asimov Project: a cinematic, multi-page hub for every
robotics workstream in this repo. Every area is its own page with its own 3D scene.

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
- **Open robot models** vendored in `public/models/` (30+ permissively licensed MuJoCo Menagerie robot GLBs: Unitree G1/Go1/Go2, Franka Panda, UR5e, Kinova, Spot, ANYmal, Stretch, Berkeley Humanoid, Apptronik Apollo and more). Every licence and copyright is in the single [`public/NOTICE.txt`](public/NOTICE.txt); the pages carry no visible credit lines. Loaded with three.js `GLTFLoader` + MeshoptDecoder, lazily, one compressed GLB per robot. Copyleft and non-commercial sources are not vendored.
- **Routes** (hash routes, work on GitHub Pages): `#/` landing · `#/c/humanoids` · `#/c/quadrupeds` · `#/c/arms` · `#/c/sim` · `#/c/nvidia` · `#/c/cad` · `#/c/health` · `#/c/forest` · `#/c/sap` · `#/asimov-1` (3D teardown, print planner, field policies) · `#/workbench` (reach checker, gait lab) · `#/sap-center` (the Asimov Center) · `#/catalog` · `#/repo-map` · `#/roadmap` · `#/p/<project-id>`. The router is in `src/main.js`; each area's scene is declared in `src/scenes.js` and rendered by `src/stage.js`.
- **three.js** for the hero and every area page (`src/stage.js`, `src/scenes.js`): a robotics lab floor where racks power up while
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
  maps the linter's views to the real routed pages in the headless page only and exits 0 clean / 1 findings / 2 could not check.

## The intro

Plays once per browser session, never for `prefers-reduced-motion` or deep
links (`#/c/…`, `#/p/…`), and can be skipped with the button, Esc, Enter,
Space or the mouse wheel. Add `?intro=1` to the URL to force it.

## Budget (the ThinkPad gate)

Pixel ratio is capped, racks are instanced, bloom is skipped on small or touch
screens and drops itself if the frame rate falls under 40 fps, and the render
loop pauses when the hero is off-screen. `prefers-reduced-motion` turns off the
animation.

## Origin markers

Every project has an `origin`: `own` (built by us), `mixed` (our code or data on a third-party model or dataset) or `third` (someone else's project we track). Cards and detail pages show it, and each area page groups its projects under those headings. Third-party 3D robot models are labelled as outside assets in each page header and their licences live in `public/NOTICE.txt`. New code and scenes here are written from scratch; open-source projects are used as reference only.

## Add a project

Everything on the Projects grid comes from [`src/data/projects.json`](src/data/projects.json).
Append an object and rebuild; the card, the page count and the detail page
(`#/p/<id>`) appear automatically.

```json
{
  "id": "my-robot", "title": "My robot", "category": "quadrupeds", "status": "reference",
  "summary": "One honest sentence.",
  "path": "robotics/my-robot/", "license": "MIT", "copyleft": false,
  "catalog": "Mini Pupper",
  "run": "cd robotics/my-robot\n./run.sh",
  "real": ["What actually works"], "limits": ["What does not yet"],
  "links": [{ "label": "Upstream", "url": "https://github.com/…" }], "tags": ["ROS 2"]
}
```

`category` must be one of the ids in `categories` (add a new category there and
it gets its own page; add a scene for it in `src/scenes.js`). `status` is one of `live`, `tested`, `scaffold`,
`reference`, `gated`, `kit`, `planned`, `slot` (a reserved placeholder with no claims). `catalog` can name an entry from the
open-source catalog to pull its license, link and use text. Cards use a render of the page's scene, so no image field is needed. Say what runs and what doesn't. No invented numbers or
partnerships.

## Where the content comes from

| Section | Source |
|---|---|
| Projects, area pages, detail pages | `src/data/projects.json` |
| Repo map, roadmap | `src/data/modules.js` (hand-written, one entry per repo folder) |
| Asimov-1 parts explorer | `src/data/asimov1-parts.json`, compacted from `asimov-1-tech/data/parts.json` (273 parts). CERN-OHL-S-2.0 source model, so keep the notices. |
| Catalog | `src/data/tools.raw.json`, extracted from `docs/open-source-robotics-tools.md` (PR #1). Re-extract it if that doc changes. |
| Asimov-1 Tech project | `src/data/projects.json` entry `asimov1-tech`, sourced from `asimov-1-tech/` on main (tools, CLI, MCP, knowledge, policies, tests) |
| Chapter reel | built from `categories` in `src/data/projects.json` |
| Forest calculator | `src/data/species.js`, the same parameters and formulas as `sap-canopy/urban_forest_explainer.py` |
| Video reel | `reel/index.html` (HyperFrames), rendered to `public/media/hub-reel.mp4` |
| Area scenes and card stills | `src/scenes.js` and `public/media/cat-*.jpg` (rendered from the vendored models with `tools/thumbs.html`) |

Copy rules: no invented numbers or partnerships. Every number on
the page comes from the repo. Scope is robotics and AI tech; the Forest Twin is one page, framed as a digital twin a field robot would walk. The S.A.P. page is the program's own showcase and its six project pages.


## New pages and folders

- **Status labels.** Every project is BUILT (works now), IN PROGRESS or PLANNED, with a plain one-liner. The landing and each area page show What's built / What I'm building / What's next. In-progress items come from `docs/build-rotation.md`.
- **Teardown (`src/teardown.js`).** Original viewer code. Asimov-1 is drawn from its real part meshes in `public/asimov1-meshes/` (CERN-OHL-S-2.0, with its own LICENSE, NOTICE and source, outside the MIT code). The same viewer takes apart the Unitree G1 and Go2, Franka Panda, UR5e, Kinova Gen3 and Spot from the vendored Menagerie models. 9 bought-hardware parts have no mesh in the source and are listed as mesh unavailable.
- **Print planner and policies (`src/asimov.js`).** Results of `asimov-1-tech/tools/12_print_bed_planner.py` (estimates from bounding boxes) and the 7 + 1 field policies. The policy detail text comes from `src/data/asimov1-field-notes.json` (also in `asimov-1-tech/knowledge/muse-field-policy.md`).
- **Workbench (`src/workbench.js`).** Our own reach checker (damped-least-squares IK) and gait lab, running on open models.
- **Asimov Center (`public/sap-center/`).** Our own canopy twin, vendored with three.js r160. Weather and air quality come from Open-Meteo, green space from OpenStreetMap. The Play tab embeds the external Grove game.
- Rebuild data: `tools/build-asimov-data.py`, `tools/build-asimov-meshes.py`.
