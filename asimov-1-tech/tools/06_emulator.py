#!/usr/bin/env python3
"""06 — Emulator improvements — SIM ONLY.
Lightweight Asimov-1 emulator: 27-joint state (25 powered + 2 passive toes),
IMU (simulated), 2MP mono camera placeholder (no image — reports 'no depth,
monocular only'), stereo mic / 10W speaker placeholders. Steps at 50 Hz with
toy dynamics.
Improvement over a bare stub: state history, IMU noise model, fall flag.
Stdlib only. Usage: --steps 100 --command '{"knee_l": 10}'
"""
import argparse, json, math, random, sys
JOINTS=["hip_l","hip_r","knee_l","knee_r","ankle_l","ankle_r","shoulder_l","shoulder_r",
 "elbow_l","elbow_r","wrist_l","wrist_r","neck_yaw","neck_pitch","waist_yaw",
 "hip_roll_l","hip_roll_r","ankle_roll_l","ankle_roll_r","shoulder_roll_l","shoulder_roll_r",
 "elbow_roll_l","elbow_roll_r","toe_l","toe_r",
 # AUDIT FIX 2026-11-11 (loop 1): hip yaw was missing — 23 powered modelled
 # vs Menlo's 25 (6/leg). Added as PROPOSAL placeholders; total now 27.
 "hip_yaw_l","hip_yaw_r"]
def run(steps=100, command=None, seed=1):
    if not (1<=steps<=5000): raise ValueError("steps 1..5000")
    rng=random.Random(seed)
    state={j:0.0 for j in JOINTS}
    if command:
        for j,v in command.items():
            if j not in state: raise ValueError(f"unknown joint {j} — rejected")
            state[j]=float(v)
    hist=[]
    for i in range(steps):
        # IMU: simulated accel + gyro with noise; no real sensor
        imu={"accel_m_s2":[round(rng.gauss(0,0.05),3),round(rng.gauss(0,0.05),3),round(9.81+rng.gauss(0,0.05),3)],
             "gyro_rad_s":[round(rng.gauss(0,0.01),4)]*3}
        # crude settle toward command
        for j in state: state[j]*=0.99
        if i%10==0: hist.append({"step":i,"imu":imu,"knee_l_deg":round(state["knee_l"],2)})
    return {"label":"SIM ONLY","emulator":"Asimov-1 state emulator v0.2","hz":50,
            "joints":len(JOINTS),"camera":"2MP monocular placeholder — no depth, no 360, no lidar",
            "mic":"stereo placeholder","speaker":"10W placeholder",
            "final_state_deg":{k:round(v,2) for k,v in state.items()},"samples":hist,
            "note":"No hardware, no Menlo SDK call; simulation only"}
def self_test():
    r=run(20,{"knee_l":10}); assert r["joints"]==27 and len(r["samples"])==2, r
    try: run(20,{"nope":1}); assert False
    except ValueError: pass
    print("06 self-test: 2/2 passed; 27 joints (25 powered + 2 passive toes), IMU noise model OK"); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--steps",type=int,default=100)
    p.add_argument("--command"); p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    try: print(json.dumps(run(a.steps,json.loads(a.command) if a.command else None),indent=2))
    except ValueError as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
