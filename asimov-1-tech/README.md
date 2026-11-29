# Asimov-1 Tech

A builder's reference for **Asimov-1**, the open humanoid robot by
[Menlo Research](https://menlo.ai): verified specifications, a 273-part
teardown index, fourteen offline robot tools, a 75-entry robotics knowledge
base, and a proposed set of 7+1 small "field policies" — all readable
three ways: as a **static site**, through a **CLI**, and through an
**MCP server**.

This is an **independent community project**. It is not affiliated with
or endorsed by Menlo Research. Menlo owns the Asimov-1 design; see
[NOTICE.md](NOTICE.md) for attribution and licences.

## What's in here

| Path | What it is | Status |
|---|---|---|
| `site/` | The field-policy page as a static site: teardown, the 7+1 policies, Teach It, emulator, setup help | Reference |
| `data/` | The single source of truth — `specs.json`, `joints.json`, `policies.json`, `parts.json` (273 parts / 26 links), `knowledge.json` (75 entries / 27 sources) | Verified facts, dated |
| `tools/` | Fourteen standalone Python tools (stdlib only): joint-limit checker, mass/balance, policy simulator, gait planner, teach-it library, emulator, black-box log, tool-wrist spec, dream scheduler, fall detector, motion governor, print-bed planner (`12_print_bed_planner.py`), sagittal leg FK/IK + 50 Hz swing trajectory (`13_leg_kinematics.py`, SIM ONLY), tree-plot choreography planner: gaze solver + min-jerk 50 Hz timeline (`14_plot_choreography.py`, SIM ONLY); previews in `previews/` | Mixed — each tool labels itself |
| `knowledge/` | Facts-first Q&A over the knowledge base (`qa.py`) + a robotics timeline | Working |
| `mcp/` | A zero-dependency MCP server (stdio) exposing the data to any MCP client | Working, read-only |
| `cli/` | `asimov1` command-line access to the same data | Working |
| `tests/` | One command runs the whole battery: `python3 tests/run_all.py` | 27/27 checks |

## Honesty labels

Everything in this repo is labelled, and the labels mean what they say:

- **LIVE** — working logic you can run now (offline; no robot is connected).
- **SIM ONLY** — simulation only. Nothing here commands real hardware.
- **PROPOSAL** — a design or placeholder value, not a published fact.

Three facts worth knowing before you build on this:

1. **Joint limits are PROPOSAL.** Menlo has not published official joint
   limits. The table in `data/joints.json` is our working proposal
   (knee = −5°…130°), and the checkers fail closed: unknown or
   out-of-range values are rejected, never silently clamped.
2. **No runtime or walking-speed figure exists** in Menlo's public
   documentation, so none is stated anywhere in this repo.
3. **Get-up / safe-fall is SIM ONLY** — it exists in simulation and is
   blocked on hardware by a DAMP fault latch. No dance policy exists.

## Quickstart

No dependencies beyond Python 3. No API keys. No network needed.

```bash
# CLI
python3 cli/asimov1.py spec
python3 cli/asimov1.py joints knee_l
python3 cli/asimov1.py check knee_l 30        # -> ok
python3 cli/asimov1.py check knee_l 200       # -> rejected (fail-closed)
python3 cli/asimov1.py parts pelvis
python3 cli/asimov1.py governor --human       # -> STOP (Law 1)
python3 cli/asimov1.py ask "What is Asimov-1 and how big is it?"

# MCP server (stdio) — point any MCP client at:
python3 mcp/server.py
# Tools: asimov1_specs, asimov1_joint_limits, asimov1_check_joint,
#        asimov1_part_lookup, asimov1_policies, asimov1_governor_check,
#        asimov1_ask

# Tools
python3 tools/01_joint_limit_checker.py --self-test

# Everything
python3 tests/run_all.py

# Site — serve the folder statically, e.g.
python3 -m http.server --directory site 8000
```

## The robot, in one paragraph

Asimov-1 is 1.2 m tall and 35.6 kg, with 25 powered joints
(6 per leg, 5 per arm, 1 waist, 2 neck) plus 2 passive toes. Onboard
compute is a Radxa CM5 + Raspberry Pi 5 — **not** NVIDIA hardware;
NVIDIA Isaac Lab / GPUs are the off-board training layer. The battery
is 491 Wh, the control loop runs at 50 Hz, and the DIY kit is $20,000.
Menlo's own code and hardware designs are published under GPL-2.0 and
CERN-OHL-S-2.0 respectively; their SDK is
[`menloresearch/menlo-sdk`](https://github.com/menloresearch/menlo-sdk).

## The 7+1 field policies

A small policy framework we propose for Asimov-1, built in response to
Menlo's public ask for community policies. **These are our work, not
Menlo products.** Each is a small layer beside the locomotion policy
Menlo ships, using only sensors and files the robot already has:

1. **The Three Laws Governor** — a runtime guard that only ever says
   GO, HOLD or STOP (Law 1: protect people; Law 2: obey within Law 1;
   Law 3: protect the machine). Fail-closed by design.
2. **Self-Repair / Black Box** — a 10 Hz flight recorder that names
   the part to check first after a fault.
3. **Order-to-Walking Companion** — a deposit-to-first-walk checklist gate.
4. **Dream While Charging** — offline replay/practice jobs scheduled
   while the 491 Wh pack charges.
5. **Snap-On Tool Wrist** — interchangeable wrist tools (the robot
   ships with no hands), checked against the arm's rated limits.
6. **Remember Me** — private, on-device household memory. No cloud.
7. **Emulator** — a 27-joint SIM ONLY emulator for exercising policies.
8. **Get-Up / Safe-Fall** — SIM ONLY fall detection; get-up is
   hardware-blocked (DAMP latch) and labelled as such.

Full text and status per policy: `data/policies.json` and the site.

## Licence

This repo's own code and documentation: **MIT** (see [LICENSE](LICENSE)).
Asimov-1 hardware designs and model data belong to Menlo Research under
CERN-OHL-S-2.0 / GPL-2.0 — see [NOTICE.md](NOTICE.md). Provenance for
every component: [PROVENANCE.md](PROVENANCE.md).

A note on Isaac Asimov: this project learns *about* his work and the
history of robotics. His fiction is still in copyright (US public
domain from 1 January 2063); no copyrighted text is reproduced here.
