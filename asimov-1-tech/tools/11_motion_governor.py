#!/usr/bin/env python3
"""Tool 11 — Motion Governor (SIM ONLY).

Checks a proposed joint trajectory before anything moves: every pose
must pass the fail-closed joint-limit checker, consecutive poses must
stay under a per-step rate cap, and the Three Laws Governor must say
GO. Any failure stops the whole trajectory at that step — nothing is
clamped, skipped, or silently repaired.

Labels: joint limits are PROPOSAL (Menlo has not published official
limits). The rate cap is a PROPOSAL default. This tool never commands
hardware; it only returns GO / HOLD / STOP per step.

Stdlib only. Run: python3 tools/11_motion_governor.py --self-test
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402

DEFAULT_RATE_CAP_DEG = 15.0  # PROPOSAL: max degrees any joint may move per step


def check_trajectory(poses, rate_cap_deg=DEFAULT_RATE_CAP_DEG,
                     human_in_fall_zone=False, sensor_ok=True):
    """poses: list of {joint: angle_deg} dicts, in order.

    Returns one verdict per step plus an overall verdict. Fail-closed:
    an empty trajectory, a non-dict pose, or an unknown joint stops
    everything. The first failing step is named; later steps are
    reported as not evaluated rather than guessed.
    """
    if not isinstance(poses, list) or not poses:
        return {"overall": "STOP", "steps": [],
                "reason": "Empty or non-list trajectory — fail-closed STOP."}
    if not isinstance(rate_cap_deg, (int, float)) or rate_cap_deg <= 0:
        return {"overall": "STOP", "steps": [],
                "reason": "Invalid rate cap — fail-closed STOP."}

    steps = []
    prev = None
    for i, pose in enumerate(poses):
        if not isinstance(pose, dict) or not pose:
            steps.append({"step": i, "verdict": "STOP",
                          "reason": "Pose is not a non-empty joint map."})
            return {"overall": "STOP", "steps": steps,
                    "reason": f"Stopped at step {i}."}
        joint_ok = True
        detail = None
        for joint, angle in pose.items():
            r = core.check_joint(joint, angle)
            if not r["ok"]:
                joint_ok = False
                detail = r["error"]
                break
        rate_ok = True
        if joint_ok and prev is not None:
            for joint, angle in pose.items():
                if joint in prev and abs(angle - prev[joint]) > rate_cap_deg:
                    rate_ok = False
                    detail = (f"{joint} moves {abs(angle - prev[joint]):.1f}° in one "
                              f"step, over the {rate_cap_deg}° PROPOSAL cap.")
                    break
        gov = core.governor_check(human_in_fall_zone=human_in_fall_zone,
                                  sensor_ok=sensor_ok,
                                  joint_ok=joint_ok and rate_ok)
        verdict = gov["verdict"]
        steps.append({"step": i, "verdict": verdict,
                      "reason": detail or gov["reason"]})
        if verdict != "GO":
            return {"overall": verdict, "steps": steps,
                    "reason": f"Stopped at step {i}: {steps[-1]['reason']}"}
        prev = pose
    return {"overall": "GO", "steps": steps,
            "reason": f"All {len(poses)} steps within PROPOSAL limits and rate cap."}


def _self_test():
    ok_pose = [{"knee_l": 30}, {"knee_l": 40}, {"knee_l": 50}]
    assert check_trajectory(ok_pose)["overall"] == "GO"
    assert check_trajectory([{"knee_l": 200}])["overall"] == "STOP"
    assert check_trajectory([{"knee_l": 30}, {"knee_l": 90}])["overall"] == "STOP"  # rate
    assert check_trajectory([{"nope": 1}])["overall"] == "STOP"
    assert check_trajectory([])["overall"] == "STOP"
    assert check_trajectory(ok_pose, human_in_fall_zone=True)["overall"] == "STOP"
    assert check_trajectory(ok_pose, sensor_ok=False)["overall"] == "HOLD"
    r = check_trajectory([{"knee_l": 30}, {"knee_l": 200}, {"knee_l": 30}])
    assert r["overall"] == "STOP" and len(r["steps"]) == 2  # stops at failing step
    print("motion_governor self-test: 8/8 PASS (SIM ONLY, PROPOSAL limits)")
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(_self_test())
    print("Motion Governor (SIM ONLY). Use --self-test, or import check_trajectory.")
