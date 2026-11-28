#!/usr/bin/env python3
"""03 — RL policy simulator (SIM ONLY) — Isaac Lab PPO+AMP at 50 Hz, simulated.
No hardware, no GPU, no Menlo runtime claimed. A toy PD + sinusoidal
reference policy stands in for the real PPO policy (PROPOSAL model).
Simulates N steps at 50 Hz, reports tracking error and fall (CoM height <0.4 m).
Stdlib only. Usage: --steps 500 --amplitude 0.2
"""
import argparse, json, math, sys
DT=0.02  # 50 Hz
def simulate(steps=500, amplitude=0.2, kp=20.0, kd=2.0):
    if steps<=0 or steps>10000: raise ValueError("steps must be 1..10000")
    if not (0<=amplitude<=0.5): raise ValueError("amplitude must be 0..0.5 rad")
    q=0.0; qd=0.0; err_sq=0.0; fallen=False; min_z=1.2
    for i in range(steps):
        t=i*DT; ref=amplitude*math.sin(2*math.pi*0.5*t)
        # toy PD policy (SIM stand-in, NOT the real PPO+AMP policy)
        torque=kp*(ref-q)-kd*qd
        qdd=torque-9.81*0.1*math.sin(q)  # crude gravity term
        qd+=qdd*DT; q+=qd*DT
        err_sq+=(ref-q)**2
        z=1.2*math.cos(q)  # crude CoM height proxy
        min_z=min(min_z,z)
        if z<0.4: fallen=True; break
    return {"label":"SIM ONLY","policy":"toy PD stand-in for PPO+AMP (PROPOSAL)",
            "hz":50,"steps_run":i+1,"rmse_rad":round(math.sqrt(err_sq/(i+1)),4),
            "min_com_height_m":round(min_z,3),"fallen":fallen,
            "note":"Not hardware-live; no Menlo runtime used"}
def self_test():
    r=simulate(100,0.1); assert r["fallen"] is False and r["rmse_rad"]<0.2, r
    try: simulate(0); assert False
    except ValueError: pass
    print("03 self-test: 2/2 passed; 50 Hz, RMSE=%.4f rad"%r["rmse_rad"]); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--steps",type=int,default=500)
    p.add_argument("--amplitude",type=float,default=0.2); p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    try: print(json.dumps(simulate(a.steps,a.amplitude),indent=2))
    except ValueError as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
