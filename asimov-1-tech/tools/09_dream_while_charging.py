#!/usr/bin/env python3
"""09 — Dream-while-charging scheduler — PROPOSAL (scheduler logic, LIVE code)
Schedules offline replay / consolidation jobs while charging. Menlo publishes
NO charge time — this tool takes charge-window minutes as a USER input and
never assumes one. Jobs run only if they fit the window; otherwise deferred.
Stdlib only. Usage: --window-min 60 --jobs '[{"name":"replay","min":20}]'
"""
import argparse, json, sys
def schedule(window_min, jobs):
    if window_min<=0: raise ValueError("window_min must be >0")
    if not jobs: raise ValueError("at least one job required")
    total=sum(j.get("min",0) for j in jobs)
    fitted=[]; deferred=[]; used=0
    for j in sorted(jobs,key=lambda x:-x.get("priority",1)):
        if used+j.get("min",0)<=window_min: fitted.append(j["name"]); used+=j.get("min",0)
        else: deferred.append(j["name"])
    return {"label":"PROPOSAL — scheduler logic only; no charging hardware controlled",
            "window_min":window_min,"used_min":used,"fitted":fitted,"deferred":deferred,
            "fits":not deferred,
            "note":"Charge time is user-supplied; Menlo publishes no charge time — none assumed"}
def self_test():
    r=schedule(60,[{"name":"replay","min":20,"priority":2},{"name":"distill","min":50,"priority":1}])
    assert r["fitted"]==["replay"] and r["deferred"]==["distill"], r
    print("09 self-test: 1/1 passed; 20/60 min fitted, 50-min job deferred"); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--window-min",type=int,default=60)
    p.add_argument("--jobs",default='[{"name":"replay","min":20,"priority":2}]')
    p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    try: print(json.dumps(schedule(a.window_min,json.loads(a.jobs)),indent=2))
    except (ValueError,json.JSONDecodeError) as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
