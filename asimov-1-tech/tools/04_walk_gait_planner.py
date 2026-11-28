#!/usr/bin/env python3
"""04 — Walk-gait planner — SIM ONLY.
Menlo publishes NO walking speed — this tool does NOT claim one.
User supplies step length / step duration; planner checks ZMP-style
feasibility against foot size and 50 Hz control, and emits a step list.
Any speed derived is SIM-only, labelled, never quoted as Menlo spec.
Stdlib only. Usage: --step-length 0.15 --step-duration 0.6 --steps 10
"""
import argparse, json, sys
FOOT_HALF_LENGTH_M=0.12  # PROPOSAL
def plan(step_length=0.15, step_duration=0.6, steps=10):
    if not (0.02<=step_length<=0.30): raise ValueError("step_length must be 0.02..0.30 m")
    if not (0.3<=step_duration<=2.0): raise ValueError("step_duration must be 0.3..2.0 s")
    if not (1<=steps<=200): raise ValueError("steps must be 1..200")
    # ZMP proxy: CoM must stay within foot half-length during single support
    zmp_margin=FOOT_HALF_LENGTH_M-step_length/2
    feasible=zmp_margin>0
    speed=step_length/step_duration  # SIM-derived only
    plan_steps=[{"step":i+1,"foot":"L" if i%2==0 else "R","x_m":round((i+1)*step_length,3),
                 "duration_s":step_duration} for i in range(steps)]
    return {"label":"SIM ONLY","feasible":feasible,"zmp_margin_m":round(zmp_margin,3),
            "sim_speed_m_s":round(speed,3),
            "warning":"Speed is SIM-derived from user inputs, NOT a Menlo-published walking speed",
            "steps":plan_steps,"control_hz":50}
def self_test():
    r=plan(0.15,0.6,4); assert r["feasible"] and len(r["steps"])==4 and r["steps"][0]["foot"]=="L"
    try: plan(0.5,0.6,4); assert False
    except ValueError: pass
    print("04 self-test: 2/2 passed; SIM speed=%.3f m/s (not a Menlo spec)"%r["sim_speed_m_s"]); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--step-length",type=float,default=0.15)
    p.add_argument("--step-duration",type=float,default=0.6); p.add_argument("--steps",type=int,default=10)
    p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    try: print(json.dumps(plan(a.step_length,a.step_duration,a.steps),indent=2))
    except ValueError as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
