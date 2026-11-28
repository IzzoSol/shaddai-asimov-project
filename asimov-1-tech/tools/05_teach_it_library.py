#!/usr/bin/env python3
"""05 — Teach-it library expansion — LIVE (offline JSON library)
Stores named motion primitives (joint poses) as JSON, validates every pose
with the joint-limit checker rules (import-free copy of limits), and lists
them. No hardware motion. Stdlib only.
LIMITS below are PROPOSAL placeholders — Menlo publishes no joint limits in
the workspace knowledge base (asimov-robotics-knowledge-2026-11-11); values
are pending Menlo-published limits.
Usage: add --name wave --pose '{"shoulder_r": 45, "elbow_r": 30}'
       list / show --name wave / --self-test
Library file defaults to teach_it_library.json next to this script.
"""
import argparse, json, os, sys
HERE=os.path.dirname(os.path.abspath(__file__)); LIB=os.path.join(HERE,"teach_it_library.json")
# PROPOSAL limits (deg) — not Menlo-published. RECONCILED 2026-11-13: knee
# was (-130,5) here vs (-5,130) in 01_joint_limit_checker.py (exact sign
# flip). Both tools now use ONE value, knee (-5,130) — flexion-positive
# canonical convention (small hyperextension allowance, flexion to 130) —
# pending Menlo-published values. knee_r added with the same value so the
# pair is symmetric with tool 01.
LIMITS={"hip_l":(-120,120),"knee_l":(-5,130),"knee_r":(-5,130),"ankle_l":(-45,45),"shoulder_l":(-170,170),
 "shoulder_r":(-170,170),"elbow_l":(-145,0),"elbow_r":(0,145),"wrist_l":(-90,90),
 "wrist_r":(-90,90),"neck_yaw":(-90,90),"neck_pitch":(-30,30),"waist_yaw":(-45,45)}
def load():
    if not os.path.exists(LIB): return {}
    with open(LIB) as f: return json.load(f)
def save(d):
    with open(LIB,"w") as f: json.dump(d,f,indent=2)
def add(name,pose):
    if not name or not isinstance(pose,dict) or not pose: raise ValueError("name and non-empty pose required")
    for j,a in pose.items():
        if j not in LIMITS: raise ValueError(f"unknown joint {j} — rejected")
        lo,hi=LIMITS[j]
        if not (lo<=a<=hi): raise ValueError(f"{j}={a} out of [{lo},{hi}] — rejected")
    d=load(); d[name]={"pose":pose,"label":"LIVE-library / SIM-motion-only"}; save(d); return d[name]
def self_test():
    # use temp lib
    global LIB; old=LIB; LIB=os.path.join("/tmp","teach_it_test.json")
    try:
        if os.path.exists(LIB): os.remove(LIB)
        add("wave",{"shoulder_r":45,"elbow_r":30}); assert "wave" in load()
        try: add("bad",{"shoulder_r":999}); assert False
        except ValueError: pass
        print("05 self-test: 2/2 passed; library add+validate OK"); return 0
    finally: LIB=old
def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest="cmd")
    a1=sub.add_parser("add"); a1.add_argument("--name",required=True); a1.add_argument("--pose",required=True)
    a2=sub.add_parser("show"); a2.add_argument("--name",required=True)
    sub.add_parser("list"); p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    try:
        if a.cmd=="add": print(json.dumps(add(a.name,json.loads(a.pose)),indent=2))
        elif a.cmd=="show": print(json.dumps(load().get(a.name,{"error":"not found"}),indent=2))
        elif a.cmd=="list": print(json.dumps(list(load().keys()),indent=2))
        else: p.print_help(); return 2
    except (ValueError,json.JSONDecodeError) as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
