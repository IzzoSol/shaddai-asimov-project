#!/usr/bin/env python3
"""02 — Mass / balance calculator — LIVE (offline math)
Asimov-1 total 35 kg, height 1.2 m. Arms rated 5 kg each / 15 kg peak.
Computes CoM, static stability margin vs support polygon, and payload headroom.
Fail-closed: payload >15 kg peak or total >35+payload limit rejected.
Stdlib only. Usage: --payload-kg 3 --payload-x 0.1  (x forward, m, from torso centre)
"""
import argparse, json, sys
TOTAL_KG=35.0; HEIGHT_M=1.2; ARM_RATED_KG=5.0; ARM_PEAK_KG=15.0
# Nominal segment masses (kg) summing to 35 — PROPOSAL model, labelled.
SEGMENTS={"torso":12.0,"head":2.0,"leg_l":6.0,"leg_r":6.0,"arm_l":3.5,"arm_r":3.5,"battery":2.0}
assert abs(sum(SEGMENTS.values())-35.0)<1e-9
# Nominal CoM heights (m)
HEIGHTS={"torso":0.75,"head":1.10,"leg_l":0.45,"leg_r":0.45,"arm_l":0.80,"arm_r":0.80,"battery":0.55}
def com(payload_kg=0.0, payload_x=0.0, payload_z=0.8):
    if payload_kg<0: raise ValueError("payload must be >=0")
    if payload_kg>ARM_PEAK_KG: raise ValueError(f"payload {payload_kg} kg exceeds 15 kg peak — rejected")
    if payload_kg>ARM_RATED_KG: warn="above 5 kg rated (peak only)"
    else: warn=None
    # x: assume symmetric nominal x=0; payload shifts CoM forward
    total=TOTAL_KG+payload_kg
    x=(payload_kg*payload_x)/total
    z=(sum(SEGMENTS[k]*HEIGHTS[k] for k in SEGMENTS)+payload_kg*payload_z)/total
    # Support polygon half-length (feet) ~0.12 m forward — PROPOSAL
    margin_m=0.12-abs(x)
    return {"total_kg":round(total,2),"com_x_m":round(x,4),"com_z_m":round(z,3),
            "stability_margin_m":round(margin_m,4),"stable":margin_m>0,
            "payload_status":"rated" if payload_kg<=ARM_RATED_KG else "peak-only",
            "warning":warn,"model":"PROPOSAL segment masses; totals verified 35 kg"}
def self_test():
    r=com(); assert r["total_kg"]==35.0 and r["stable"] is True
    r=com(5,0.1); assert r["payload_status"]=="rated"
    try: com(16); assert False
    except ValueError: pass
    print("02 self-test: 3/3 passed; nominal CoM z=%.3f m"%com()["com_z_m"]); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--payload-kg",type=float,default=0.0)
    p.add_argument("--payload-x",type=float,default=0.0); p.add_argument("--payload-z",type=float,default=0.8)
    p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    try: print(json.dumps(com(a.payload_kg,a.payload_x,a.payload_z),indent=2))
    except ValueError as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
