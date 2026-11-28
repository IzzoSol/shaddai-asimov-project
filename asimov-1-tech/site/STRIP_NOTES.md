# Strip Notes — Asimov-1 Field Policy (Builder Reference)

This site is a static copy of the Asimov-1 field policy page, prepared for an
open-source builder audience. All cryptocurrency/trading sections were removed
so the repository contains only the robot and policy content.

## What was removed

- 16 page sections covering cryptocurrency/trading material, together with
  their navigation buttons and their entries in the site shell's view map
  (`VIEWS`), keyboard-order list, and anchor-routing table.
- 8 inline scripts that fetched or computed cryptocurrency/trading data
  (price/rewards/screening calculators, a paper-trading desk, a quote tool,
  a weather feed for a removed section, and related utilities), plus the
  view-change hooks that invoked them.
- Orphaned section-header comments left behind by the removed sections.

## What was scrubbed in kept sections

- **Home / hero / entries:** introductory copy rewritten to describe a single
  robotics entry; cards and buttons pointing at removed sections deleted.
- **Project galaxy:** reduced from two tracks to the robotics track only
  (Robotics / Asimov-1, MCP & Agents, Skills / Skill Store). Removed orbs,
  index chips, and panels were deleted from both the markup and the
  three.js orb data; payment-rail project entries inside the MCP panel were
  removed, and one skill-store ranking reference was generalised.
- **Laws:** the section keeps the Three Laws Governor framework — the same
  Governor specified as Policy 01 — reframed as a static reference
  (the laws as coded, the refusal-log principle, and a link to the Policy 01
  interactive demo). The trading-oriented checker, calculators, and live-feed
  widgets that previously shared the section were removed.
- **SDK Apps:** the market-monitor app entry was removed in full; one roster
  line describing it was generalised.
- **Teach It / Skill Store:** a performer-skill example that described market
  data was rewritten as a simulated scenario; a worked example bundle was
  renamed from a forest-floor walk to a flat-floor walk.
- **Builder pack:** two list items that referenced removed site features or
  the removed forest work were generalised (site feature list, offline
  counting workload, pipeline motion-source label).
- **Chrome:** page retitled "Asimov-1 Field Policy — Builder Reference";
  the top banner and footer were rewritten to describe the robot reference
  only.

## Assets

Copied: page images (`.webp`), `three.min.js`, and the complete
`assets/teardown/` viewer (its own `index.html`, `viewer.js`, `viewer.css`,
`models/`, `source/` — checked, no removed-topic content).
Not copied: workflow export files (`.n8n.json`) and the `audits/` folder,
per the copy specification.

Known consequence: two download buttons on the Workflow and Builder Pack
pages still reference the workflow export files, which were intentionally
not copied. The workflow page also embeds the same workflow JSON inline
("Copy the JSON instead"), so the content remains available on-page.

## Validation (run on the finished copy)

- Every inline `<script>` extracted and checked with `node --check`: 7/7 pass
  (the teardown viewer's `viewer.js` also passes).
- Tag balance matches the original's behaviour: `<section>` 24/24,
  `<div>` 331/331 (original was likewise balanced).
- Repository-wide grep for cryptocurrency/trading terms specified in the
  copy brief: zero hits — including zero occurrences of the crypto-currency
  keyword itself, in any sense, anywhere in the site.
- Navigation consistency: every remaining nav `data-view` has a matching
  `VIEWS` key and vice versa (12 views); every selector in `VIEWS` resolves
  to an element present in the page, and every remaining `data-goto` target
  is a live view.

Hardware facts were preserved exactly as published on the source page
(Asimov-1 by Menlo Research: 1.2 m, 35.6 kg, 25 powered joints + 2 passive
toes, Radxa CM5 + Raspberry Pi 5 with NVIDIA used for training only,
491 Wh battery, 273 viewer parts, $20,000 kit). No runtime or speed figure
was added.
