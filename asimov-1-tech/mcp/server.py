#!/usr/bin/env python3
"""Asimov-1 MCP server — read-only access to this repo's Asimov-1 data.

A small standalone Model Context Protocol server over stdio, implemented
with the Python standard library only (no dependencies, no API keys).
It exposes the same data/ files the CLI reads:

  asimov1_specs          verified Asimov-1 specifications
  asimov1_joint_limits   joint-limit table (PROPOSAL — Menlo has not
                         published official limits)
  asimov1_check_joint    fail-closed check of one joint angle
  asimov1_part_lookup    search the 273-part teardown index
  asimov1_policies       the 7+1 field policies + Three Laws Governor
  asimov1_governor_check run the Governor (returns GO / HOLD / STOP)
  asimov1_ask            knowledge-base Q&A (75 entries, answers UNKNOWN
                         when the base does not know)

Read-only: nothing here commands hardware, and nothing ever will through
this server. Run:  python3 mcp/server.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402

SERVER = {"name": "asimov-1-tech", "version": "1.0.0"}
PROTOCOL = "2024-11-05"

TOOLS = [
    {"name": "asimov1_specs",
     "description": "Verified Asimov-1 (Menlo Research) specifications: dimensions, mass, joints, compute, battery, kit price, and which figures Menlo has NOT published (runtime, speed).",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "asimov1_joint_limits",
     "description": "Joint-limit table in degrees for all 27 joints (25 powered + 2 passive toes). Status: PROPOSAL placeholder ranges — Menlo has not published official limits.",
     "inputSchema": {"type": "object", "properties": {
         "joint": {"type": "string", "description": "Optional single joint name, e.g. knee_l"}}}},
    {"name": "asimov1_check_joint",
     "description": "Fail-closed check of one joint angle against the PROPOSAL limit table. Out-of-range or unknown joints are rejected, never clamped.",
     "inputSchema": {"type": "object", "properties": {
         "joint": {"type": "string"}, "angle_deg": {"type": "number"}},
         "required": ["joint", "angle_deg"]}},
    {"name": "asimov1_part_lookup",
     "description": "Search the teardown index of 273 viewer parts across 26 links by link name, label, assembly or part id.",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}}, "required": ["query"]}},
    {"name": "asimov1_policies",
     "description": "The 7+1 Asimov-1 field policies and the Three Laws Governor framework. These are an independent community proposal, NOT Menlo products.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "asimov1_governor_check",
     "description": "Run the Three Laws Governor on a proposed motion. Returns GO, HOLD or STOP with the law that decided it. Fail-closed: bad sensor input never returns GO.",
     "inputSchema": {"type": "object", "properties": {
         "human_in_fall_zone": {"type": "boolean", "default": False},
         "sensor_ok": {"type": "boolean", "default": True},
         "joint_ok": {"type": "boolean", "default": True},
         "balance_ok": {"type": "boolean", "default": True}}}},
    {"name": "asimov1_ask",
     "description": "Ask the robotics knowledge base (75 entries, 27 sources). Answers only from the base; returns UNKNOWN when it does not know.",
     "inputSchema": {"type": "object", "properties": {
         "question": {"type": "string"}}, "required": ["question"]}},
]


def call_tool(name, args):
    if name == "asimov1_specs":
        return core.specs()
    if name == "asimov1_joint_limits":
        table = core.joints()
        joint = (args or {}).get("joint")
        if joint:
            if joint not in table["limits_deg"]:
                return {"joint": joint, "error": "unknown joint — fail-closed",
                        "status": table["status"]}
            return {"joint": joint, "limit_deg": table["limits_deg"][joint],
                    "passive": joint in table["passive"], "status": table["status"]}
        return table
    if name == "asimov1_check_joint":
        return core.check_joint(args["joint"], args["angle_deg"])
    if name == "asimov1_part_lookup":
        return core.lookup_part(args["query"])
    if name == "asimov1_policies":
        return core.policies()
    if name == "asimov1_governor_check":
        a = args or {}
        return core.governor_check(
            human_in_fall_zone=bool(a.get("human_in_fall_zone", False)),
            sensor_ok=bool(a.get("sensor_ok", True)),
            joint_ok=bool(a.get("joint_ok", True)),
            balance_ok=bool(a.get("balance_ok", True)))
    if name == "asimov1_ask":
        return core.ask(args["question"])
    return {"error": f"unknown tool: {name}"}


def handle(msg):
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        try:
            result = call_tool(params.get("name"), params.get("arguments") or {})
            text = json.dumps(result, indent=1)
            is_err = isinstance(result, dict) and "error" in result and len(result) <= 2
        except Exception as exc:  # fail closed, report honestly
            text, is_err = f"error: {exc}", True
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "content": [{"type": "text", "text": text}], "isError": is_err}}
    if mid is not None:
        return {"jsonrpc": "2.0", "id": mid,
                "error": {"code": -32601, "message": f"method not found: {method}"}}
    return None  # notification — no reply


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
