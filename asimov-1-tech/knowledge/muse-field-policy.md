# Field-policy notes from the Muse page (new material only)

Source: "Asimov 1 S.A.P. Field Policy", a Muse share made by the project author. Facts on it were checked by its author on 10-11 Nov 2026.
This file keeps only what the repo did not already hold. The 8 policy one-liners, the tools and the 273-part teardown already live in `data/policies.json`, `tools/` and `data/parts.json`, so they are not repeated.
Left out on purpose: all token, trading, rewards, plot-funding and payment content, and the views that only covered those.
Structured copy used by the site: `site/src/data/asimov1-field-notes.json`.

## 1. Governor

Stop conditions:
| Condition | Action |
|---|---|
| Human detected under 1.3 m in the fall direction | STOP gait, crouch to a stable pose, wait |
| Stop heard, E-stop pressed or Cockpit override | STOP instantly, a human must resume |
| IMU tilt beyond the recovery envelope | HOLD: balance recovery only |
| CAN timeout or driver overtemp | STOP, hand the event to the Black Box |
| Camera or mic feed lost | HOLD: if it can't sense people, it doesn't walk |

- Menlo's SDK is explicit that it is not an E-stop, so the guard script is the caller's job.
- Menlo Issue #32: the sim model ships with no joint velocity limits (3 rad/s placeholders), an unclear sim-model licence (GPL-2.0 vs CERN-OHL-S-2.0) and no command-filter hook. The Governor clamps joint velocity itself.
- Governor v2 target: YohannSidot/Reflex (from Issue #32) checks keep-out zones, speed near people, joint/velocity/torque limits and self-collision with a hash-chained audit log: median 0.46 ms, p99 2.8 ms per check. Its limits: sim-only (8 scenarios x 20 seeds), balance not tested, perception out of scope, hands not modelled, no safety certification.
- Named gaps: perception is a 2 MP monocular camera plus IMU (no depth, no lidar). A STOP that topples the robot is not a stop, and balance-tested stopping is untested everywhere we can find.

## 2. Black Box

- Origin: Menlo's team waited two months for a replacement ankle part for a closed robot and built an open one.
- A log entry names event, cause, module, actuator and the one part to reprint or reorder.
- Thresholds (500 ms CAN silence, 65 C, 35 deg tilt) are sim starting values, not Menlo figures. The part-fix table has two worked examples.

## 3. Order-to-Walking

Know before you pay: kit $20,000 unassembled, $499 deposit. Not included: hands, lidar, 360 camera, workshop tools, 4G/5G modules. Assembly time is disputed: about 20 h (order page), 50-100 h to a safe power-on (Menlo, Apr 2026), 100+ h (other builders). Warranty: 90 days, parts only, 24-hour cancel window, indoor supervised use with an E-stop. Target price in Apr 2026 was $15,000. Self-sourcing is about $30-31k.

Ten checks before first walk: reserve and confirm the box; sort by module; check the 57 printed parts (39 MJF, 18 SLM); label all 25 actuators; verify all 25 by hand (legs 12, arms 10, waist 1, neck 2); build in module order; prove the CAN buses (5 at 1 Mbps, 1 at 500 kbps); calibrate IMU and homing and compare with the MuJoCo model; test the stops; first walk, small and witnessed (flat floor, 2 m bubble, 60 s).

Build parts by module (167 entries): 100 Torso 17, 200 Pelvis 16, 300 Right arm 23, 400 Left arm 23, 500 Right leg 38, 600 Left leg 38, 700 Head 12. Per-part prices are not published.

## 4. Dream While Charging
Charge, replay the day's Black Box logs as sim scenarios, retrain off-robot (needs an NVIDIA GPU machine), and wake with a proposal. The robot never swaps its walking policy overnight; a human approves.

## 5. Tool Wrist
No working gripper exists today. Menlo Issue #30 (open): the gripper RPU mod ships empty. Issue #31 (closed): dummy hands are accessories. Arms are rated 5 kg (15 kg peak). Asimov Edge (announced 12 Oct 2026) has no public code we could find.

## 6. Remember Me
On-device only, one-tap wipe, guests are not saved unless a household member says so, and "what do you remember about me?" gets a full answer.

## 7. Emulator
Lane A: menloresearch/humanoid-policy-viewer (BSD-3), MuJoCo WASM plus onnxruntime-web, 78 inputs to 23 joint targets at 50 Hz; needs Node 20+, so today's route is Cyclotron --view. Lane B: ttktjmt/mjswan (Apache-2.0); OpenHorizon's policies use a 375-observation contract. No full browser MuJoCo emulator for Asimov-1 is shipped.

## 8. Get-Up / Safe-Fall
On current firmware a detected fall enters DAMP and latches a fault (forum.menlo.ai/t/69), so no get-up policy can run on the real robot yet. Closest attempts, all sim: OpenHorizon Labs 99.8% get-up and 99.7% after a safe fall, median 1.70 s; microduck-lab 24/24; dillonfaulk 36/40; Cyclotron Issue #7 open since 28 Sep 2026.

## Weather for planting crews (S.A.P.)
Rain: heavy rain now or a high chance soon closes the window. Wind: above about 30 km/h sustained or 45 km/h gusts is unreliable. Sea state: waves above about 0.8 m mean rough work. Tide: take low tide from a local table (Open-Meteo gives waves, not tides). The robot stays indoors regardless of forecast. These are planning heuristics, not measurements.
