#!/usr/bin/env python3
"""Real stdio session test for mcp/server.py.

Spawns the server as a subprocess, speaks newline-delimited JSON-RPC:
initialize -> notifications/initialized -> tools/list -> tools/call x4,
then asserts on the parsed replies. Stdlib only.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    proc = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "mcp", "server.py")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def send(obj):
        proc.stdin.write(json.dumps(obj) + "\n")
        proc.stdin.flush()

    def recv():
        line = proc.stdout.readline()
        assert line, "server closed stdout unexpectedly"
        return json.loads(line)

    checks = 0

    def ok(cond, label):
        nonlocal checks
        assert cond, f"FAIL: {label}"
        checks += 1
        print(f"  ok: {label}")

    send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2024-11-05", "capabilities": {},
        "clientInfo": {"name": "repo-test", "version": "1.0.0"}}})
    r = recv()
    ok(r["result"]["serverInfo"]["name"] == "asimov-1-tech", "initialize -> serverInfo")
    ok(r["result"]["protocolVersion"] == "2024-11-05", "protocol version")

    send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    r = recv()
    tools = r["result"]["tools"]
    ok(len(tools) == 7, f"tools/list -> 7 tools (got {len(tools)})")
    names = {t["name"] for t in tools}
    ok(names == {"asimov1_specs", "asimov1_joint_limits", "asimov1_check_joint",
                 "asimov1_part_lookup", "asimov1_policies",
                 "asimov1_governor_check", "asimov1_ask"}, "tool names exact")

    def call(cid, name, args):
        send({"jsonrpc": "2.0", "id": cid, "method": "tools/call",
              "params": {"name": name, "arguments": args}})
        resp = recv()
        return json.loads(resp["result"]["content"][0]["text"])

    s = call(3, "asimov1_specs", {})
    ok(s["specs"]["mass_kg"] == 35.6 and s["specs"]["powered_joints"] == 25,
       "specs tool: 35.6 kg, 25 powered joints")
    ok(s["specs"]["runtime"] is None and s["specs"]["walking_speed"] is None,
       "specs tool: runtime/speed honestly null (unpublished)")

    c = call(4, "asimov1_check_joint", {"joint": "knee_l", "angle_deg": 200})
    ok(c["ok"] is False, "check_joint knee_l 200deg rejected (fail-closed)")
    c2 = call(5, "asimov1_check_joint", {"joint": "knee_l", "angle_deg": 30})
    ok(c2["ok"] is True and c2["limit_deg"] == [-5, 130],
       "check_joint knee_l 30deg ok, limit (-5,130) PROPOSAL")

    g = call(6, "asimov1_governor_check", {"human_in_fall_zone": True})
    ok(g["verdict"] == "STOP" and g["law"] == 1, "governor: human in fall zone -> STOP (Law 1)")

    p = call(7, "asimov1_part_lookup", {"query": "pelvis"})
    ok(p["count"] > 0, f"part lookup 'pelvis' -> {p['count']} parts")

    proc.stdin.close()
    proc.wait(timeout=10)
    ok(proc.returncode == 0, "server exits cleanly on EOF")
    print(f"MCP STDIO TEST: {checks}/{checks} passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
