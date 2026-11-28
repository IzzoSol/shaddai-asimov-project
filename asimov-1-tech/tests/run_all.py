#!/usr/bin/env python3
"""Run the full repo test battery from the repo root and print one
honest summary. Every suite is run for real; failures are reported,
never hidden.

  python3 tests/run_all.py

Suites: 10 robot tools (--self-test), knowledge Q&A (--test),
CLI smoke, MCP stdio session.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
results = []


def run(label, cmd, expect_rc=0):
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=300)
    tail = (p.stdout.strip().splitlines() or [""])[-1]
    good = p.returncode == expect_rc
    results.append((label, good, p.returncode, tail))
    print(f"[{'PASS' if good else 'FAIL'}] {label} (rc={p.returncode}) :: {tail[:120]}")
    return p


print("== robot tools ==")
tools_dir = os.path.join(ROOT, "tools")
tool_files = sorted(f for f in os.listdir(tools_dir) if f.endswith(".py"))
for f in tool_files:
    run(f"tool {f}", [PY, os.path.join("tools", f), "--self-test"])

print("== knowledge base ==")
p = run("knowledge qa --test", [PY, os.path.join("knowledge", "qa.py"), "--test"])
m = re.search(r"TESTS: (\d+)/(\d+)", p.stdout)
if m:
    results.append(("qa count", m.group(1) == m.group(2), 0, f"{m.group(1)}/{m.group(2)}"))

print("== CLI smoke ==")
run("cli spec", [PY, os.path.join("cli", "asimov1.py"), "spec"])
run("cli joints knee_l", [PY, os.path.join("cli", "asimov1.py"), "joints", "knee_l"])
run("cli check knee_l 30 (ok)", [PY, os.path.join("cli", "asimov1.py"), "check", "knee_l", "30"], 0)
run("cli check knee_l 200 (reject)", [PY, os.path.join("cli", "asimov1.py"), "check", "knee_l", "200"], 1)
p = run("cli governor --human", [PY, os.path.join("cli", "asimov1.py"), "governor", "--human"])
g = json.loads(p.stdout)
results.append(("governor verdict STOP/Law1", g["verdict"] == "STOP" and g["law"] == 1, 0, str(g)))
p = run("cli parts pelvis", [PY, os.path.join("cli", "asimov1.py"), "parts", "pelvis"])
results.append(("parts count > 0", json.loads(p.stdout)["count"] > 0, 0, ""))
run("cli ask", [PY, os.path.join("cli", "asimov1.py"), "ask", "What is Asimov-1 and how big is it?"])
run("cli policies", [PY, os.path.join("cli", "asimov1.py"), "policies"])

print("== MCP stdio ==")
run("mcp stdio session", [PY, os.path.join("tests", "test_mcp_stdio.py")])

passed = sum(1 for _, good, _, _ in results if good)
print(f"\nTOTAL: {passed}/{len(results)} checks passed")
sys.exit(0 if passed == len(results) else 1)
