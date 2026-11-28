#!/usr/bin/env python3
"""Shared data access + governor logic for the Asimov-1 Tech repo.

One source of truth: everything reads the JSON files in data/.
Used by mcp/server.py and cli/asimov1.py. Stdlib only.
"""
import importlib.util
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")


def _load(name):
    with open(os.path.join(DATA, name)) as f:
        return json.load(f)


def specs():
    return _load("specs.json")


def joints():
    return _load("joints.json")


def policies():
    return _load("policies.json")


def parts():
    return _load("parts.json")


def check_joint(joint, angle):
    """Fail-closed joint-limit check against data/joints.json.

    Limits are PROPOSAL (Menlo has not published official limits).
    Unknown joint or out-of-range value is rejected, never clamped.
    """
    table = joints()
    limits = table["limits_deg"]
    if joint not in limits:
        return {"joint": joint, "ok": False,
                "error": "unknown joint — rejected (fail-closed)",
                "status": "PROPOSAL limits"}
    if not isinstance(angle, (int, float)) or angle != angle:
        return {"joint": joint, "ok": False, "error": "non-numeric angle",
                "status": "PROPOSAL limits"}
    lo, hi = limits[joint]
    ok = lo <= angle <= hi
    return {"joint": joint, "angle_deg": angle, "limit_deg": [lo, hi], "ok": ok,
            "passive": joint in table["passive"], "status": "PROPOSAL limits",
            "error": None if ok else f"out of range [{lo},{hi}] — rejected, not clamped"}


def lookup_part(query, limit=20):
    q = query.lower()
    hits = [p for p in parts()["parts"]
            if q in p["link"].lower() or q in p["link_label"].lower()
            or q in p["assembly"].lower() or str(p["id"]) == q]
    return {"query": query, "count": len(hits), "parts": hits[:limit]}


def governor_check(human_in_fall_zone=False, sensor_ok=True,
                   joint_ok=True, balance_ok=True):
    """Three Laws Governor — OUR framework (see data/policies.json).

    The Governor never drives motors. It only returns GO, HOLD or STOP.
    Fail-closed: bad sensor input never yields GO.
    """
    if human_in_fall_zone:
        return {"verdict": "STOP", "law": 1,
                "reason": "Human inside the fall zone — Law 1 (protect people) is absolute."}
    if not sensor_ok:
        return {"verdict": "HOLD", "law": 1,
                "reason": "Sensor input missing or stale — cannot confirm the fall zone is clear. Fail-closed: HOLD, never GO."}
    if not joint_ok:
        return {"verdict": "STOP", "law": 3,
                "reason": "Proposed motion violates joint limits — Law 3 (protect the machine)."}
    if not balance_ok:
        return {"verdict": "STOP", "law": 3,
                "reason": "Proposed motion breaks the balance margin — Law 3 (protect the machine)."}
    return {"verdict": "GO", "law": 2,
            "reason": "Fall zone clear, sensors healthy, motion within limits — Law 2 (obey, within Laws 1 and 3)."}


_qa_mod = None


def ask(question):
    """Knowledge-base Q&A — reuses knowledge/qa.py so there is exactly one
    implementation of the answering logic."""
    global _qa_mod
    if _qa_mod is None:
        path = os.path.join(ROOT, "knowledge", "qa.py")
        spec = importlib.util.spec_from_file_location("asimov1_qa", path)
        _qa_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_qa_mod)
    return _qa_mod.ask(question)
