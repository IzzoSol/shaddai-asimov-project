#!/usr/bin/env python3
"""07 — Self-repair black-box log — LIVE (offline log analysis)
Parses JSON-lines fault logs, classifies events, counts DAMP / fall / overtemp
etc., and reports the top fault. Fail-closed: malformed lines are counted as
corrupt, never silently dropped from the count. Stdlib only.
Usage: --log faults.jsonl  / --self-test (writes a sample log to /tmp)
"""
import argparse, json, os, sys
from collections import Counter
KNOWN={"DAMP","FALL","OVERTEMP","OVERLOAD","COMMS_LOSS","LOW_BATTERY"}
def analyse(path):
    if not os.path.exists(path): raise ValueError(f"log not found: {path}")
    total=0; corrupt=0; kinds=Counter(); last=None
    with open(path) as f:
        for line in f:
            line=line.strip()
            if not line: continue
            total+=1
            try:
                e=json.loads(line)
                k=e.get("event","UNKNOWN")
                kinds[k if k in KNOWN else "UNKNOWN"]+=1; last=e
            except json.JSONDecodeError:
                corrupt+=1; kinds["CORRUPT"]+=1
    return {"label":"LIVE-logic","total_lines":total,"corrupt_lines":corrupt,
            "events":dict(kinds),"top_event":kinds.most_common(1)[0][0] if kinds else None,
            "last_event":last,
            "repair_note":"DAMP fault = hardware-blocked safe-fall path; log only, no auto-repair claimed"}
def self_test():
    p="/tmp/blackbox_sample.jsonl"
    with open(p,"w") as f:
        f.write('{"event":"DAMP","t":1}\n{"event":"FALL","t":2}\nnot json\n{"event":"DAMP","t":3}\n')
    r=analyse(p); assert r["total_lines"]==4 and r["corrupt_lines"]==1 and r["top_event"]=="DAMP", r
    print("07 self-test: 1/1 passed; DAMP top, 1 corrupt counted"); return 0
def main():
    p=argparse.ArgumentParser(); p.add_argument("--log"); p.add_argument("--self-test",action="store_true"); a=p.parse_args()
    if a.self_test: return self_test()
    if not a.log: p.print_help(); return 2
    try: print(json.dumps(analyse(a.log),indent=2))
    except ValueError as e: print(json.dumps({"ok":False,"error":str(e)})); return 1
    return 0
if __name__=="__main__": sys.exit(main())
