#!/usr/bin/env python3
"""01 — Joint-limit checker — LIVE (offline validation logic)
Asimov-1: 25 powered joints + 2 passive toes. Limits here are PLACEHOLDER
ranges (PROPOSAL) until Menlo publishes official limits — fail-closed:
unknown joint or out-of-range value is REJECTED, never clamped silently.
Stdlib only. Usage: python3 01_joint_limit_checker.py --joint knee_l --angle 45
  or --check '{"hip_l": 10, "knee_l": 30}'  or --self-test
"""
import argparse, json, sys
# Placeholder symmetric limits (deg) — PROPOSAL, not Menlo-published.
# RECONCILED 2026-11-13: knee = (-5,130) here AND in 05_teach_it_library.py
# (05 previously carried the sign-flipped (-130,5)). One canonical value —
# flexion-positive, 5 deg hyperextension allowance — PROPOSAL pending
# Menlo-published joint limits; the workspace knowledge base
# (asimov-robotics-knowledge-2026-11-11) publishes no joint limits.
LIMITS = {
 "hip_l": (-120,120),"hip_r": (-120,120),"knee_l": (-5,130),"knee_r": (-5,130),
 "ankle_l": (-45,45),"ankle_r": (-45,45),"toe_l": (-30,30),"toe_r": (-30,30),
 "shoulder_l": (-170,170),"shoulder_r": (-170,170),"elbow_l": (-145,0),"elbow_r": (0,145),
 "wrist_l": (-90,90),"wrist_r": (-90,90),"neck_yaw": (-90,90),"neck_pitch": (-30,30),
 "waist_yaw": (-45,45),
 # remaining 25 powered joints filled generically; names are placeholders
 "hip_roll_l": (-30,30),"hip_roll_r": (-30,30),"ankle_roll_l": (-30,30),"ankle_roll_r": (-30,30),
 "shoulder_roll_l": (-90,90),"shoulder_roll_r": (-90,90),"elbow_roll_l": (-90,90),"elbow_roll_r": (-90,90),
 # AUDIT FIX 2026-11-11 (loop 1): hip yaw added. Menlo: 25 powered joints
 # (6/leg, 5/arm, 1 waist, 2 neck) + 2 passive toes = 27. Table previously
 # had 23 powered (legs only 5 DoF each) and claimed 25. Limits PROPOSAL.
 "hip_yaw_l": (-45,45),"hip_yaw_r": (-45,45),
}
PASSIVE = {"toe_l","toe_r"}  # 2 passive toes — no powered limit, report only
STATUS = "LIVE-logic / PROPOSAL-limits"
def check(joint, angle):
    if joint not in LIMITS: return {"joint": joint, "ok": False, "error": "unknown joint — rejected (fail-closed)"}
    lo, hi = LIMITS[joint]
    if not isinstance(angle,(int,float)) or angle!=angle: return {"joint": joint, "ok": False, "error": "non-numeric angle"}
    ok = lo <= angle <= hi
    return {"joint": joint, "angle_deg": angle, "limit_deg": [lo,hi], "ok": ok,
            "passive": joint in PASSIVE, "status": STATUS,
            "error": None if ok else f"out of range [{lo},{hi}] — rejected, not clamped"}
def self_test():
    cases=[("knee_l",30,True),("knee_l",200,False),("nope",0,False),("toe_l",10,True)]
    for j,a,exp in cases:
        r=check(j,a)
        assert r["ok"]==exp, (j,a,r)
    assert len(LIMITS)==27, len(LIMITS)
    assert len([j for j in LIMITS if j not in PASSIVE])==25, "powered must be 25"
    print("01 self-test: 4/4 passed; 27 joints in table (25 powered + 2 passive toes); limits=PROPOSAL")
    return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--joint"); p.add_argument("--angle",type=float)
    p.add_argument("--check"); p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    if a.check:
        d=json.loads(a.check); out=[check(k,v) for k,v in d.items()]
        print(json.dumps(out,indent=2)); return 0 if all(x["ok"] for x in out) else 1
    if a.joint is not None and a.angle is not None:
        r=check(a.joint,a.angle); print(json.dumps(r,indent=2)); return 0 if r["ok"] else 1
    p.print_help(); return 2
if __name__=="__main__": sys.exit(main())
