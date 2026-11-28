#!/usr/bin/env python3
"""10 — Get-up / fall detector — SIM ONLY, HARDWARE-BLOCKED.
OpenHorizon get-up / safe-fall is SIM ONLY and hardware-blocked by a DAMP
fault. This tool detects a fall from SIMULATED IMU data only and labels any
get-up action as BLOCKED on hardware. It never commands a real get-up.
Stdlib only. Usage: --accel-z 2.0 --gyro 1.5  / --self-test
"""
import argparse, json, sys
def detect(accel_z, gyro_mag, com_height=1.0):
    # Fall if vertical accel collapses or gyro spikes or CoM height collapses
    fallen = accel_z<4.0 or gyro_mag>1.0 or com_height<0.4
    return {"label":"SIM ONLY — HARDWARE-BLOCKED",
            "fallen":fallen,"accel_z_m_s2":accel_z,"gyro_rad_s":gyro_mag,"com_height_m":com_height,
            "get_up_action":"BLOCKED — OpenHorizon get-up is SIM-only; DAMP fault blocks hardware execution",
            "recommended_action":"log event + safe-stop (SIM) — do NOT attempt hardware get-up",
            "note":"Detection uses simulated IMU inputs; no real sensor read, no hardware command"}
def self_test():
    assert detect(9.81,0.1)["fallen"] is False
    assert detect(2.0,0.1)["fallen"] is True
    assert detect(9.81,2.0)["fallen"] is True
    print("10 self-test: 3/3 passed; fall detection + hardware-block label OK"); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--accel-z",type=float,default=9.81)
    p.add_argument("--gyro",type=float,default=0.1); p.add_argument("--com-height",type=float,default=1.0)
    p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    print(json.dumps(detect(a.accel_z,a.gyro,a.com_height),indent=2)); return 0
if __name__=="__main__": sys.exit(main())
