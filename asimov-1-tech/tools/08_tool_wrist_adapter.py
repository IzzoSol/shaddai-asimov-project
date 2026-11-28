#!/usr/bin/env python3
"""08 — Tool-wrist adapter spec — PROPOSAL (design spec, not fabricated hardware)
Asimov-1 has NO hands. This tool generates a spec for a wrist-mounted
tool adapter (gripper / hook / magnet plate) and checks mass + torque against
the 5 kg rated / 15 kg peak arm limits. Output is a spec document (JSON),
not a fabricated part. Stdlib only.
Usage: --tool gripper --tool-mass-kg 1.2 --payload-kg 3
"""
import argparse, json, sys
TOOLS={"gripper":{"desc":"2-finger gripper, no-hand substitute","max_payload_kg":4.0},
       "hook":{"desc":"cargo hook","max_payload_kg":5.0},
       "magnet":{"desc":"magnetic plate (ferrous only)","max_payload_kg":3.0},
       "suction":{"desc":"vacuum suction cup","max_payload_kg":2.0}}
ARM_RATED=5.0; ARM_PEAK=15.0; WRIST_TORQUE_LIMIT_NM=20.0  # PROPOSAL
def spec(tool, tool_mass, payload):
    if tool not in TOOLS: raise ValueError(f"unknown tool {tool} — choose from {sorted(TOOLS)}")
    if tool_mass<0 or payload<0: raise ValueError("masses must be >=0")
    total=tool_mass+payload
    if total>ARM_PEAK: raise ValueError(f"total {total} kg exceeds 15 kg peak — rejected")
    if payload>TOOLS[tool]["max_payload_kg"]: raise ValueError(f"payload exceeds {tool} max {TOOLS[tool]['max_payload_kg']} kg — rejected")
    # torque proxy: mass * g * 0.3 m lever (PROPOSAL)
    torque=total*9.81*0.3
    return {"label":"PROPOSAL — spec only, no hardware built","tool":tool,
            "description":TOOLS[tool]["desc"],"tool_mass_kg":tool_mass,"payload_kg":payload,
            "total_kg":round(total,2),"arm_status":"rated" if total<=ARM_RATED else "peak-only",
            "wrist_torque_nm":round(torque,1),"torque_ok":torque<=WRIST_TORQUE_LIMIT_NM,
            "mount":"M6 bolt circle, 40 mm PCD (PROPOSAL)","licence":"CERN-OHL-S-2.0 (if published)",
            "note":"Asimov-1 has no hands; adapter is a proposal, not a Menlo part"}
def self_test():
    r=spec("gripper",1.2,3); assert r["total_kg"]==4.2 and r["arm_status"]=="rated"
    try: spec("gripper",1,20); assert False
    except ValueError: pass
    print("08 self-test: 2/2 passed; gripper 4.2 kg total, rated"); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--tool",default="gripper")
    p.add_argument("--tool-mass-kg",type=float,default=1.2); p.add_argument("--payload-kg",type=float,default=3.0)
    p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    try: print(json.dumps(spec(a.tool,a.tool_mass_kg,a.payload_kg),indent=2))
    except ValueError as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
