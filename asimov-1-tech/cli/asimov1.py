#!/usr/bin/env python3
"""asimov1 — command-line access to this repo's Asimov-1 data.

Usage:
  python3 cli/asimov1.py spec
  python3 cli/asimov1.py joints [joint]
  python3 cli/asimov1.py check JOINT ANGLE_DEG
  python3 cli/asimov1.py parts QUERY
  python3 cli/asimov1.py policies
  python3 cli/asimov1.py governor [--human] [--sensor-bad] [--joint-bad] [--balance-bad]
  python3 cli/asimov1.py ask "question"

Stdlib only. Read-only. Joint limits are PROPOSAL (Menlo has not
published official limits). No runtime or walking-speed figure exists
in Menlo's public docs, and none is printed here.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402


def out(obj):
    print(json.dumps(obj, indent=1))


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "spec":
        out(core.specs())
    elif cmd == "joints":
        table = core.joints()
        if rest:
            j = rest[0]
            if j not in table["limits_deg"]:
                out({"joint": j, "error": "unknown joint — fail-closed",
                     "status": table["status"]})
                return 1
            out({"joint": j, "limit_deg": table["limits_deg"][j],
                 "passive": j in table["passive"], "status": table["status"]})
        else:
            out(table)
    elif cmd == "check":
        if len(rest) != 2:
            print("usage: asimov1 check JOINT ANGLE_DEG")
            return 2
        r = core.check_joint(rest[0], float(rest[1]))
        out(r)
        return 0 if r["ok"] else 1
    elif cmd == "parts":
        if not rest:
            print("usage: asimov1 parts QUERY")
            return 2
        out(core.lookup_part(" ".join(rest)))
    elif cmd == "policies":
        out(core.policies())
    elif cmd == "governor":
        out(core.governor_check(
            human_in_fall_zone="--human" in rest,
            sensor_ok="--sensor-bad" not in rest,
            joint_ok="--joint-bad" not in rest,
            balance_ok="--balance-bad" not in rest))
    elif cmd == "ask":
        if not rest:
            print('usage: asimov1 ask "question"')
            return 2
        r = core.ask(" ".join(rest))
        print(r["answer"])
        for c in r["citations"]:
            print("  [", c, "]")
    else:
        print(f"unknown command: {cmd}\n")
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
