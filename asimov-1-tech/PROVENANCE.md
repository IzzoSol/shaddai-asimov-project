# Provenance

Where every piece of this repo came from. Assembled 2026-11-14.
Everything was copied, not moved — the originals still live in the
author's workspace, and this repo is the canonical, self-contained copy.

| Repo path | Origin | Notes |
|---|---|---|
| `tools/*.py`, `tools/teach_it_library.json` | Author's robot-tools build, 2026-11-11 (10 tools) | Copied verbatim. Self-tests pass from this location (22 internal cases). Knee limit reconciled to (−5, 130) in both the checker and teach-it on 2026-11-13 — PROPOSAL. |
| `data/knowledge.json` | Author's robotics knowledge base, 2026-11-11 | 75 entries / 27 sources, verbatim. |
| `knowledge/qa.py` | Same build as the knowledge base | Two edits for this repo: (1) the out-of-scope self-test question now uses a geography question instead of a commercial-pricing one — the base answers both UNKNOWN, and this repo carries no commercial content at all; (2) the NLP helper was renamed and the loader points at `data/knowledge.json` (the repo's single source of truth). Answering logic is otherwise byte-identical in behaviour: 16/16 self-tests pass. |
| `knowledge/timeline.md` | Same build | Verbatim. |
| `data/specs.json` | Compiled from Menlo Research's public docs | Facts verified against docs.menlo.ai / Menlo's GitHub, checked 2026-11-11. Runtime and walking speed are `null` because Menlo publishes neither. |
| `data/joints.json` | Generated from `tools/01_joint_limit_checker.py`'s table | PROPOSAL placeholder ranges — Menlo has not published official joint limits. |
| `data/parts.json` | Extracted from the teardown viewer's model data (`site/assets/teardown/models/asimov.json`) | 273 parts / 26 links. The model is derived from Menlo's Asimov 1 simulation model (CERN-OHL-S-2.0) — see the NOTICE inside the teardown folder. **273 viewer parts** (this index), **26 links**; distinct figures elsewhere (a fabrication catalogue, simulator meshes) are different counts of different things and are not mixed in here. |
| `data/policies.json` | Author's field-policy framework, 2026-11-11/13 | Original work (MIT). Policy texts summarised from the site's policy pages. |
| `site/` | The author's "Asimov-1 SAP Field Policy" page (single-file static site) | Repo copy is robot/policy content only — the trading/cryptocurrency sections of the original page were removed, along with their navigation, scripts and inline references; remaining copy was minimally reworded where it referenced them. See `site/STRIP_NOTES.md`. The teardown sub-site (`site/assets/teardown/`) is the original viewer, unchanged apart from the same content rule. |
| `mcp/server.py` | Written for this repo, 2026-11-14 | New. Zero-dependency stdio MCP implementation. Design follows the robot tool set first built for the author's larger MCP server in 2026-11-11 (`robot_joint_limit_check`, `robot_mass_balance`, `robot_policy_simulate`, `robot_gait_plan`, `robot_teach_library`, `robot_emulator_run`, `robot_black_box_log`, `robot_wrist_adapter_spec`, `robot_dream_schedule`, `robot_fall_check`) — those wrappers delegate to the same ten tools included here; this server instead serves the repo's datasets directly and stays read-only. |
| `cli/asimov1.py`, `core.py` | Written for this repo, 2026-11-14 | New. Both read only `data/`. |
| `tests/` | Written for this repo, 2026-11-14 | New. Runs the tool self-tests, KB self-tests, CLI smoke and a real MCP stdio session. |

## Verification at assembly time (2026-11-14)

- `python3 tests/run_all.py` — 23/23 checks passed.
- Tool self-tests: 22 internal cases across the 10 tools.
- Knowledge Q&A: 16/16 as expected (last question must be UNKNOWN — and is).
- MCP stdio session: 11/11 assertions, 7 tools listed.
- Content audit: see the repo report; no commercial or cryptocurrency
  content, no secrets, no unpublished performance figures in the tree.
