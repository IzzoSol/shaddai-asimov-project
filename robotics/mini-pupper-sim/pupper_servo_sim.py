#!/usr/bin/env python3
"""Mini Pupper-sized servo-level trot sim (stdlib only, CPU, SIM ONLY).

A small DYNAMIC simulation, not a kinematic planner:
  1. rigid-body trunk in 3D (position, quaternion, body-frame angular velocity,
     diagonal box inertia), semi-implicit Euler at 1 kHz
  2. four massless 3-DoF legs (hip abduction, thigh, calf); the foot position
     comes from FK of the ACTUAL servo output angles, so servo error moves the feet
  3. point-foot ground contact: spring-damper normal force (never pulls) and
     Coulomb friction via an anchored tangential spring (stick) that slides when
     |Ft| > mu * Fn; slip distance is measured from the anchor travel
  4. hobby position-servo model per joint: command updated by a 50 Hz PWM frame
     (zero-order hold), internal P loop with deadband (no motion when the error is
     inside the band), output speed limit, and gear backlash (play operator)
  5. open-loop trot (diagonal pairs, duty 0.5, Hermite swing matched to ground speed) with analytic leg IK
     adapted from our own robotics/unitree-go2-gait tool at Mini Pupper scale
  6. reports: stays up or falls (trunk height, tilt, trunk touching the floor),
     forward speed achieved vs commanded, pitch/roll, foot slip, joint torque J^T F
     vs an assumed stall torque, and a servo-quality sweep (deadband x speed limit)
  7. fail-closed: bad inputs are rejected (exit 2); IK failures, joint-limit hits,
     non-finite state, falls and over-torque are reported and fail the run (exit 1)

ALL dimensions, masses, inertias and servo specs below are APPROXIMATE GUESSES for
a ~0.56 kg, 12-servo hobby quadruped, not measured or official Mini Pupper values.
Nothing here runs on hardware or sends anything to a robot.

  python3 pupper_servo_sim.py                    # default trot + sweep + PNG
  python3 pupper_servo_sim.py --vx 0.12 --deadband 3 --speed 5 --no-sweep
  python3 pupper_servo_sim.py --json out.json
  python3 pupper_servo_sim.py --self-test
"""
import argparse
import json
import math
import os
import struct
import sys
import zlib

# --- APPROXIMATE Mini Pupper-scale guesses (not measured) ---
MASS = 0.56                          # kg, whole robot lumped into the trunk (legs massless)
BOX = (0.20, 0.11, 0.05)             # m, trunk box used for inertia and floor-touch check
IXX = MASS / 12 * (BOX[1] ** 2 + BOX[2] ** 2)
IYY = MASS / 12 * (BOX[0] ** 2 + BOX[2] ** 2)
IZZ = MASS / 12 * (BOX[0] ** 2 + BOX[1] ** 2)
HIP_X, HIP_Y = 0.060, 0.040          # m, abduction joint offsets from trunk centre
L1, L2, L3 = 0.020, 0.050, 0.060     # m, abduction offset, thigh, calf
STAND_H = 0.075                      # m, nominal hip height
LIM = {"abd": (-0.6, 0.6), "thigh": (-1.2, 2.2), "calf": (-2.6, -0.3)}  # rad
G = 9.81
DT = 0.001                           # s, physics step
PWM_HZ = 50.0                        # hobby servo frame rate
K_N, C_N = 3000.0, 25.0              # N/m, N s/m  normal contact (per foot)
K_T, C_T = 2500.0, 8.0               # N/m, N s/m  tangential stick spring
MU = 0.6                             # foot/floor friction guess
SERVO = {"deadband_deg": 0.5, "speed_rad_s": 10.5, "backlash_deg": 1.0,
         "kp": 60.0, "stall_nm": 0.30}  # micro-servo class guess (~0.1 s/60 deg)
LEGS = ("FL", "FR", "RL", "RR")
HIP = {"FL": (HIP_X, HIP_Y), "FR": (HIP_X, -HIP_Y), "RL": (-HIP_X, HIP_Y), "RR": (-HIP_X, -HIP_Y)}
SIDE = {"FL": 1, "FR": -1, "RL": 1, "RR": -1}
TROT = {"FL": 0.0, "RR": 0.0, "FR": 0.5, "RL": 0.5}
JN = ("abd", "thigh", "calf")


class IKError(ValueError):
    pass


# ---------------- leg kinematics (adapted from our go2_trot_gait.py, hip frame) ----------------
def fk(q, side):
    a, t, c = q
    px = -L2 * math.sin(t) - L3 * math.sin(t + c)
    pz = -L2 * math.cos(t) - L3 * math.cos(t + c)
    y0 = side * L1
    return (px, y0 * math.cos(a) - pz * math.sin(a), y0 * math.sin(a) + pz * math.cos(a))


def ik(p, side):
    x, y, z = p
    r2 = y * y + z * z
    if r2 < L1 * L1 + 1e-12:
        raise IKError("workspace: foot inside the abduction offset cylinder")
    L = math.sqrt(r2 - L1 * L1)
    a = math.atan2(z, y) - math.atan2(-L, side * L1)
    a = (a + math.pi) % (2 * math.pi) - math.pi
    D = (x * x + L * L - L2 * L2 - L3 * L3) / (2 * L2 * L3)
    if not -1.0 <= D <= 1.0:
        raise IKError(f"workspace: foot out of reach (cos knee = {D:.3f})")
    c = -math.acos(D)
    t = math.atan2(-x, L) - math.atan2(L3 * math.sin(c), L2 + L3 * math.cos(c))
    q = (a, t, c)
    for n, v in zip(JN, q):
        if not LIM[n][0] <= v <= LIM[n][1]:
            raise IKError(f"joint limit: {n} {math.degrees(v):.1f} deg")
    return q


def jac_T_force(q, side, f):
    """Joint torques tau = J^T f (numerical Jacobian of fk)."""
    tau = []
    for j in range(3):
        h = 1e-6
        qp = list(q); qm = list(q); qp[j] += h; qm[j] -= h
        a, b = fk(qp, side), fk(qm, side)
        tau.append(sum((a[i] - b[i]) / (2 * h) * f[i] for i in range(3)))
    return tau


# ---------------- hobby servo ----------------
class Servo:
    """ZOH command (set by the PWM frame), P loop with deadband + speed limit, backlash."""

    def __init__(self, q0, deadband_deg, speed, backlash_deg, kp):
        self.cmd = self.motor = self.out = q0
        self.db = math.radians(deadband_deg); self.vmax = speed
        self.bl = math.radians(backlash_deg); self.kp = kp

    def step(self, dt):
        e = self.cmd - self.motor
        if abs(e) > self.db:
            v = max(-self.vmax, min(self.vmax, self.kp * e))
            self.motor += v * dt
        h = self.bl / 2  # play operator: output only moves when pushed by the gear
        if self.out < self.motor - h: self.out = self.motor - h
        elif self.out > self.motor + h: self.out = self.motor + h
        return self.out


# ---------------- small 3D helpers ----------------
def qmul(a, b):
    return (a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
            a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
            a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
            a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0])


def qrot(q):
    w, x, y, z = q
    return ((1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
            (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
            (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)))


def mv(R, v): return tuple(R[i][0] * v[0] + R[i][1] * v[1] + R[i][2] * v[2] for i in range(3))
def mtv(R, v): return tuple(R[0][i] * v[0] + R[1][i] * v[1] + R[2][i] * v[2] for i in range(3))
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def rpy(R):
    return (math.atan2(R[2][1], R[2][2]), math.asin(max(-1.0, min(1.0, -R[2][0]))), math.atan2(R[1][0], R[0][0]))


# ---------------- gait target (open loop, body frame) ----------------
def foot_target(leg, t, vx, freq, clearance, height, ramp):
    duty = 0.5
    ph = (t * freq - TROT[leg]) % 1.0
    s = vx * duty / freq * ramp           # stride: stance foot sweeps back at vx
    if ph < duty:
        x = s / 2 - s * ph / duty; z = -height
    else:
        u = (ph - duty) / (1 - duty)
        # cubic Hermite: starts and ends at the stance foot speed (-vx in the body frame),
        # so the foot touches down with ~zero ground speed instead of scuffing
        tsw = (1 - duty) / freq; vs = -vx * ramp * tsw
        h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
        x = h00 * (-s / 2) + h10 * vs + h01 * (s / 2) + h11 * vs; z = -height + clearance * ramp * 0.5 * (1 - math.cos(2 * math.pi * u))
    return (x, SIDE[leg] * L1, z), ph < duty


# ---------------- simulation ----------------
def simulate(vx=0.15, freq=2.5, clearance=0.02, height=STAND_H, duration=4.0, settle=0.5,
             deadband_deg=None, speed=None, backlash_deg=None, kp=None, stall_nm=None,
             push=None, gait=True, z0=None, keep_rows=True, contact=True, w0=(0.0, 0.0, 0.0)):
    """Run one sim. push = (t0, t1, (Fx, Fy, Fz)) external force at the CoM in the world frame."""
    for name, v, lo, hi in (("vx", vx, -0.3, 0.3), ("freq", freq, 0.5, 6.0), ("clearance", clearance, 0.0, 0.04),
                            ("height", height, 0.05, 0.095), ("duration", duration, 0.05, 30.0)):
        if not (isinstance(v, (int, float)) and math.isfinite(v) and lo <= v <= hi):
            raise ValueError(f"{name}={v} outside [{lo}, {hi}]")
    sv = dict(SERVO)
    for k, v in (("deadband_deg", deadband_deg), ("speed_rad_s", speed), ("backlash_deg", backlash_deg),
                 ("kp", kp), ("stall_nm", stall_nm)):
        if v is not None:
            if not (math.isfinite(v) and v >= 0): raise ValueError(f"servo {k}={v} must be finite and >= 0")
            sv[k] = v
    if sv["speed_rad_s"] <= 0 or sv["kp"] <= 0: raise ValueError("servo speed and kp must be > 0")

    fails = []
    q_stand = {}
    for leg in LEGS:
        q_stand[leg] = ik((0.0, SIDE[leg] * L1, -height), SIDE[leg])
    servos = {leg: [Servo(q_stand[leg][j], sv["deadband_deg"], sv["speed_rad_s"], sv["backlash_deg"], sv["kp"])
                    for j in range(3)] for leg in LEGS}
    p = [0.0, 0.0, height if z0 is None else z0]
    v = [0.0, 0.0, 0.0]; quat = (1.0, 0.0, 0.0, 0.0); w = list(w0)
    anchor = {leg: None for leg in LEGS}
    rb_prev = {leg: None for leg in LEGS}
    frame = max(1, int(round(1.0 / (PWM_HZ * DT))))
    n = int(round(duration / DT))
    rows, slip, slip_loaded, taus = [], 0.0, 0.0, []
    peak_tau, peak_fn, min_fn_total, fell, fell_why, t_fall = 0.0, 0.0, None, False, "", None
    tilt_max, pitch_sq, roll_sq, n_meas = 0.0, 0.0, 0.0, 0
    slip_log = []
    x_start = None; contacts_per = {leg: 0 for leg in LEGS}
    for k in range(n):
        t = k * DT
        tg = t - settle
        ramp = 0.0 if (not gait or tg <= 0) else min(1.0, tg / 0.5)
        if k % frame == 0:  # 50 Hz PWM frame: new commands, held until the next frame (ZOH)
            for leg in LEGS:
                tgt, _ = foot_target(leg, max(tg, 0.0), vx, freq, clearance, height, ramp)
                try:
                    qc = ik(tgt, SIDE[leg])
                except IKError as e:
                    fails.append(f"t={t:.3f} {leg}: {e}"); qc = [s.cmd for s in servos[leg]]
                for j in range(3): servos[leg][j].cmd = qc[j]
        R = qrot(quat)
        F = [0.0, 0.0, -MASS * G]; tau_b = [0.0, 0.0, 0.0]
        if push and push[0] <= t < push[1]:
            for i in range(3): F[i] += push[2][i]
        fn_total = 0.0; stance_now = {}
        for leg in LEGS:
            qo = [s.step(DT) for s in servos[leg]]
            for j in range(3):
                if not LIM[JN[j]][0] - 1e-9 <= qo[j] <= LIM[JN[j]][1] + 1e-9:
                    fails.append(f"t={t:.3f} {leg} {JN[j]} servo output outside limits")
            fh = fk(qo, SIDE[leg])
            rb = (HIP[leg][0] + fh[0], HIP[leg][1] + fh[1], fh[2])
            rel = (rb[0] - rb_prev[leg][0], rb[1] - rb_prev[leg][1], rb[2] - rb_prev[leg][2]) if rb_prev[leg] else (0, 0, 0)
            rb_prev[leg] = rb
            rw = mv(R, rb)
            pf = (p[0] + rw[0], p[1] + rw[1], p[2] + rw[2])
            wr = cross(w, rb)
            vb = (wr[0] + rel[0] / DT, wr[1] + rel[1] / DT, wr[2] + rel[2] / DT)
            vw = mv(R, vb)
            vf = (v[0] + vw[0], v[1] + vw[1], v[2] + vw[2])
            f = (0.0, 0.0, 0.0)
            if contact and pf[2] < 0.0:
                fn = max(0.0, -K_N * pf[2] - C_N * vf[2])
                if anchor[leg] is None: anchor[leg] = (pf[0], pf[1])
                ax, ay = anchor[leg]
                ftx = -K_T * (pf[0] - ax) - C_T * vf[0]; fty = -K_T * (pf[1] - ay) - C_T * vf[1]
                ft = math.hypot(ftx, fty); cap = MU * fn
                if ft > cap:
                    sc = cap / ft if ft > 0 else 0.0
                    ftx *= sc; fty *= sc
                    na = (pf[0] + (ftx + C_T * vf[0]) / K_T, pf[1] + (fty + C_T * vf[1]) / K_T)
                    if tg > 0:
                        ds = math.hypot(na[0] - ax, na[1] - ay); slip += ds
                        if fn > 0.25 * MASS * G / 2: slip_loaded += ds
                        if keep_rows: slip_log.append((t, leg, ds, fn))
                    anchor[leg] = na
                f = (ftx, fty, fn); fn_total += fn; peak_fn = max(peak_fn, fn)
                stance_now[leg] = True
                if fn > 0: contacts_per[leg] += 1
            else:
                anchor[leg] = None; stance_now[leg] = False
            for i in range(3): F[i] += f[i]
            fb = mtv(R, f)
            tq = cross(rb, fb)
            for i in range(3): tau_b[i] += tq[i]
            # torque the servos must hold (massless leg: J^T of the foot force in the hip frame)
            if fn_total > 0 or f[2] > 0:
                tj = jac_T_force(qo, SIDE[leg], fb)
                tmax = max(abs(x) for x in tj); peak_tau = max(peak_tau, tmax)
                if tg > 0: taus.append(tmax)
        # rigid body
        for i in range(3): v[i] += F[i] / MASS * DT
        for i in range(3): p[i] += v[i] * DT
        I = (IXX, IYY, IZZ)
        Iw = (I[0] * w[0], I[1] * w[1], I[2] * w[2])
        gyro = cross(w, Iw)
        for i in range(3): w[i] += (tau_b[i] - gyro[i]) / I[i] * DT
        dq = qmul(quat, (0.0, w[0], w[1], w[2]))
        quat = tuple(quat[i] + 0.5 * dq[i] * DT for i in range(4))
        nq = math.sqrt(sum(c * c for c in quat)); quat = tuple(c / nq for c in quat)
        if not all(math.isfinite(c) for c in (*p, *v, *w)):
            fails.append(f"t={t:.3f} non-finite state"); fell, fell_why, t_fall = True, "non-finite", t; break
        R = qrot(quat); roll, pitch, yaw = rpy(R)
        if tg > 0 and not fell and contact:
            tilt = max(abs(roll), abs(pitch)); tilt_max = max(tilt_max, tilt)
            pitch_sq += pitch * pitch; roll_sq += roll * roll; n_meas += 1
            low = min(mv(R, (sx * BOX[0] / 2, sy * BOX[1] / 2, -BOX[2] / 2))[2] for sx in (-1, 1) for sy in (-1, 1)) + p[2]
            why = ("trunk touched the floor" if low < 0.0 else "trunk below 60% of stand height" if p[2] < 0.6 * height
                   else "tilt > 35 deg" if tilt > math.radians(35) else "")
            if why:
                fell, fell_why, t_fall = True, why, t
        if tg >= 0.5 and x_start is None: x_start = (t, p[0])
        if keep_rows and k % 10 == 0:
            rows.append({"t": round(t, 4), "x": p[0], "y": p[1], "z": p[2], "vx": v[0], "roll": roll, "pitch": pitch,
                         "yaw": yaw, "fn": fn_total, "stance": dict(stance_now)})
        if tg > 0: min_fn_total = fn_total if min_fn_total is None else min(min_fn_total, fn_total)
        if fell: break
    roll, pitch, yaw = rpy(qrot(quat))
    t_end = (k + 1) * DT
    if x_start and t_end > x_start[0] + 0.2:
        v_avg = (p[0] - x_start[1]) / (t_end - x_start[0])
    else:
        v_avg = 0.0
    walked = max(1e-9, abs(p[0] - (x_start[1] if x_start else 0.0)))
    taus.sort(); p99 = taus[int(0.99 * (len(taus) - 1))] if taus else 0.0
    over_torque = p99 > sv["stall_nm"]
    if fell: fails.append(f"FELL at t={t_fall:.3f}: {fell_why}")
    if over_torque: fails.append(f"p99 joint torque {p99:.3f} N m > assumed stall {sv['stall_nm']} N m")
    return {
        "ok": not fails, "fell": fell, "fell_why": fell_why, "t_fall": t_fall, "fails": fails,
        "servo": sv, "vx_cmd": vx if gait else 0.0, "freq": freq, "duration": duration,
        "vx_avg": v_avg, "speed_ratio": (v_avg / vx) if (gait and vx) else None,
        "y_drift": p[1], "yaw_end_deg": math.degrees(yaw), "z_end": p[2],
        "pitch_rms_deg": math.degrees(math.sqrt(pitch_sq / n_meas)) if n_meas else 0.0,
        "roll_rms_deg": math.degrees(math.sqrt(roll_sq / n_meas)) if n_meas else 0.0,
        "tilt_max_deg": math.degrees(tilt_max), "slip_m": slip, "slip_loaded_m": slip_loaded, "p99_joint_torque_nm": p99, "slip_per_m": slip / walked if gait and vx else None,
        "peak_joint_torque_nm": peak_tau, "peak_foot_fn": peak_fn, "min_total_fn_walking": min_fn_total,
        "rows": rows, "slip_log": slip_log, "pos": tuple(p), "vel": tuple(v), "w": tuple(w), "quat": quat,
    }


def classify(r):
    if r["fell"]: return "fell"
    if r["speed_ratio"] is None or r["speed_ratio"] < 0.5 or r["tilt_max_deg"] > 15: return "poor"
    return "ok"


def sweep(vx=0.15, freq=2.5, deadbands=(0.5, 2.0, 4.0, 6.0, 8.0), speeds=(10.5, 6.0, 4.0, 2.5, 1.5), duration=4.0):
    grid = []
    for db in deadbands:
        row = []
        for sp in speeds:
            r = simulate(vx=vx, freq=freq, deadband_deg=db, speed=sp, duration=duration, keep_rows=False, stall_nm=99)
            row.append({"deadband_deg": db, "speed_rad_s": sp, "class": classify(r), "vx_avg": round(r["vx_avg"], 4),
                        "tilt_max_deg": round(r["tilt_max_deg"], 2), "t_fall": r["t_fall"],
                        "peak_tau": round(r["peak_joint_torque_nm"], 3)})
        grid.append(row)
    return {"deadbands": list(deadbands), "speeds": list(speeds), "grid": grid}


# ---------------- PNG preview (same minimal stdlib writer as our other tools) ----------------
def write_png(path, res, sw, W=800, H=520):
    img = bytearray(b"\x1b\x1f\x26" * (W * H))
    def px(x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < W and 0 <= y < H: img[(y * W + x) * 3:(y * W + x) * 3 + 3] = c
    def line(x0, y0, x1, y1, c, w=1):
        m = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(m + 1):
            t = i / m
            for d in range(-(w // 2), w // 2 + 1):
                px(x0 + (x1 - x0) * t + d, y0 + (y1 - y0) * t, c); px(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + d, c)
    def box(x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1): px(x, y, c)
    rows = res["rows"]; T = rows[-1]["t"] or 1.0
    grey, axis = b"\x55\x5c\x66", b"\x33\x38\x40"
    tx = lambda t: 20 + (520 - 20) * t / T
    # panel 1: forward position actual (white) vs commanded (grey dashed), 20..170
    xmax = max(0.05, max(r["x"] for r in rows), res["vx_cmd"] * max(0.0, T - 0.5))
    yx = lambda x: 170 - 150 * x / xmax
    line(20, 170, 520, 170, grey); line(20, 20, 20, 170, grey)
    for k in range(0, 200, 2):
        t0, t1 = T * k / 200, T * (k + 1) / 200
        c0 = res["vx_cmd"] * max(0.0, t0 - 0.5); c1 = res["vx_cmd"] * max(0.0, t1 - 0.5)
        line(tx(t0), yx(c0), tx(t1), yx(c1), b"\x88\x88\x88")
    for a, b in zip(rows, rows[1:]): line(tx(a["t"]), yx(a["x"]), tx(b["t"]), yx(b["x"]), b"\xf2\xf2\xf2", 2)
    # panel 2: pitch (orange) and roll (blue), +-10 deg, 190..330
    ya = lambda d: 260 - 70 * max(-1.0, min(1.0, math.degrees(d) / 10.0))
    line(20, 260, 520, 260, axis); line(20, 190, 20, 330, grey)
    for a, b in zip(rows, rows[1:]):
        line(tx(a["t"]), ya(a["pitch"]), tx(b["t"]), ya(b["pitch"]), b"\xf0\x8a\x24")
        line(tx(a["t"]), ya(a["roll"]), tx(b["t"]), ya(b["roll"]), b"\x5a\x9b\xe0")
    # panel 3: gait contact diagram, 350..400 (bar = foot loaded)
    col = {"FL": b"\x5a\x9b\xe0", "FR": b"\x4c\xb8\x7a", "RL": b"\xe0\xb0\x40", "RR": b"\xd0\x60\x70"}
    for i, leg in enumerate(LEGS):
        for a, b in zip(rows, rows[1:]):
            if a["stance"].get(leg): box(tx(a["t"]), 350 + 12 * i, tx(b["t"]), 358 + 12 * i, col[leg])
    # panel 4: height trace 420..505
    yz = lambda z: 505 - 85 * z / 0.1
    line(20, 505, 520, 505, grey); line(20, yz(0.075), 520, yz(0.075), axis)
    for a, b in zip(rows, rows[1:]): line(tx(a["t"]), yz(a["z"]), tx(b["t"]), yz(b["z"]), b"\xc0\x80\xf0", 2)
    # right: servo sweep grid (rows = deadband up->down, cols = speed limit fast->slow)
    cls = {"ok": b"\x4c\xb8\x7a", "poor": b"\xe0\xb0\x40", "fell": b"\xd0\x50\x50"}
    nr, nc = len(sw["deadbands"]), len(sw["speeds"])
    cw = min(44, 230 // nc); ch = min(44, 300 // nr)
    for i in range(nr):
        for j in range(nc):
            x0, y0 = 545 + j * (cw + 4), 40 + i * (ch + 4)
            box(x0, y0, x0 + cw, y0 + ch, cls[sw["grid"][i][j]["class"]])
    raw = b"".join(b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3]) for y in range(H))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ---------------- self-test ----------------
def self_test():
    results = []
    def check(name, cond, info=""):
        results.append(bool(cond)); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info else ""))
    # 1 IK o FK round trip
    err = 0.0
    for leg in LEGS:
        for x in (-0.03, 0.0, 0.03):
            for z in (-0.06, -0.075, -0.09):
                q = ik((x, SIDE[leg] * L1 + 0.005, z), SIDE[leg]); pp = fk(q, SIDE[leg])
                err = max(err, abs(pp[0] - x), abs(pp[1] - SIDE[leg] * L1 - 0.005), abs(pp[2] - z))
    check("IK o FK round trip < 1e-9 m", err < 1e-9, f"{err:.1e}")
    # 2 unreachable target rejected
    try: ik((0.0, L1, -0.2), 1); ok = False
    except IKError: ok = True
    check("out-of-reach foot raises IKError", ok)
    # 3 free fall (no contact) matches 0.5 g t^2
    r = simulate(gait=False, duration=0.3, z0=1.0, contact=False, keep_rows=False)
    check("free fall z matches 1 - g t^2/2 within 2 mm", abs(r["pos"][2] - (1 - 0.5 * G * 0.3 ** 2)) < 2e-3, f"{r['pos'][2]:.4f}")
    # 4 torque-free spin: world angular momentum conserved
    r = simulate(gait=False, duration=0.5, z0=1.0, contact=False, keep_rows=False, w0=(0.3, 2.0, 0.5))
    Rm = qrot(r["quat"]); Lb = (IXX * r["w"][0], IYY * r["w"][1], IZZ * r["w"][2]); Lw = mv(Rm, Lb)
    L0 = (IXX * 0.3, IYY * 2.0, IZZ * 0.5)
    dL = math.sqrt(sum((Lw[i] - L0[i]) ** 2 for i in range(3))) / math.sqrt(sum(c * c for c in L0))
    check("torque-free spin conserves world angular momentum < 2%", dL < 0.02, f"{dL * 100:.2f}%")
    # 5 standing: settles near the static spring sag, total normal force = m g
    r = simulate(gait=False, duration=1.5, keep_rows=True)
    sag = MASS * G / (4 * K_N); fn = r["rows"][-1]["fn"]
    check("stand settles at height - mg/4k within 1 mm", abs(r["z_end"] - (STAND_H - sag)) < 1e-3, f"z={r['z_end']:.4f}")
    check("stand: sum of normal forces = m g within 1%", abs(fn - MASS * G) / (MASS * G) < 0.01, f"{fn:.3f} N")
    # 6 friction: a sideways push below mu m g holds, above it slides
    r1 = simulate(gait=False, duration=1.2, push=(0.5, 1.2, (0.4 * MU * MASS * G, 0, 0)), keep_rows=False)
    r2 = simulate(gait=False, duration=1.2, push=(0.5, 1.2, (1.3 * MU * MASS * G, 0, 0)), keep_rows=False)
    check("push 0.4 mu m g: feet stick (< 3 mm)", abs(r1["pos"][0]) < 3e-3, f"{r1['pos'][0] * 1000:.2f} mm")
    check("push 1.3 mu m g: robot slides (> 50 mm)", r2["pos"][0] > 0.05, f"{r2['pos'][0] * 1000:.0f} mm")
    # 7 servo model: speed limit, deadband, backlash
    s = Servo(0.0, 2.0, 5.0, 0.0, 1000.0); s.cmd = 1.0
    for _ in range(100): s.step(0.001)
    check("servo speed limit: 0.1 s at 5 rad/s -> 0.5 rad", abs(s.out - 0.5) < 1e-6, f"{s.out:.4f}")
    s = Servo(0.0, 2.0, 5.0, 0.0, 1000.0); s.cmd = math.radians(1.5)
    for _ in range(200): s.step(0.001)
    check("servo deadband: 1.5 deg step inside 2 deg band -> no motion", s.out == 0.0)
    s = Servo(0.0, 0.0, 5.0, 4.0, 1000.0); s.cmd = 0.3
    for _ in range(200): s.step(0.001)
    up = s.out; s.cmd = 0.3 - math.radians(3)
    for _ in range(200): s.step(0.001)
    check("servo backlash: 4 deg play hides a 3 deg reversal at the output", abs(s.out - up) < 1e-9 and up > 0.25,
          f"{math.degrees(s.out - up):.2f} deg")
    # 8 default trot stays up and walks
    r = simulate(keep_rows=False)
    check("default trot stays up, passes all checks", r["ok"], "; ".join(r["fails"][:2]))
    check("default trot reaches >= 50% of commanded speed", r["speed_ratio"] and r["speed_ratio"] >= 0.5,
          f"{r['vx_avg']:.3f} of {r['vx_cmd']} m/s")
    # 9 bad servo fails closed
    r = simulate(deadband_deg=8.0, speed=1.5, keep_rows=False, stall_nm=99)
    check("8 deg deadband + 1.5 rad/s servo is flagged (fell or poor)", classify(r) != "ok", classify(r))
    # 10 bad input rejected
    try: simulate(vx=float("nan")); ok = False
    except ValueError: ok = True
    check("non-finite command rejected", ok)
    # 11 J^T f matches virtual work
    q = ik((0.01, 0.02, -0.07), 1); f = (0.3, -0.2, 2.0); tau = jac_T_force(q, 1, f)
    dq = (1e-5, -2e-5, 1.5e-5); qa = tuple(q[i] + dq[i] for i in range(3)); pa, pb = fk(qa, 1), fk(q, 1)
    dw = sum(f[i] * (pa[i] - pb[i]) for i in range(3)); dt_ = sum(tau[i] * dq[i] for i in range(3))
    check("J^T f torque matches virtual work", abs(dw - dt_) < 1e-9, f"{abs(dw - dt_):.1e}")
    print(f"{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vx", type=float, default=0.15)
    ap.add_argument("--freq", type=float, default=2.5)
    ap.add_argument("--clearance", type=float, default=0.02)
    ap.add_argument("--height", type=float, default=STAND_H)
    ap.add_argument("--duration", type=float, default=4.0)
    ap.add_argument("--deadband", type=float, default=None, help="servo deadband, deg")
    ap.add_argument("--speed", type=float, default=None, help="servo speed limit, rad/s")
    ap.add_argument("--backlash", type=float, default=None, help="gear backlash, deg")
    ap.add_argument("--no-sweep", action="store_true")
    ap.add_argument("--png", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "previews", "mini_pupper_sim.png"))
    ap.add_argument("--json")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    try:
        r = simulate(a.vx, a.freq, a.clearance, a.height, a.duration, deadband_deg=a.deadband, speed=a.speed,
                     backlash_deg=a.backlash)
    except ValueError as e:
        print(f"REJECTED: {e}"); return 2
    summary = {k: v for k, v in r.items() if k not in ("rows", "slip_log", "quat", "w", "vel")}
    summary["fails"] = r["fails"][:10]; summary["n_fails"] = len(r["fails"])
    print(json.dumps(summary, indent=1, default=lambda o: round(o, 5)))
    sw = None
    if not a.no_sweep:
        sw = sweep(a.vx, a.freq, duration=a.duration)
        print("servo sweep (rows deadband deg, cols speed rad/s):", sw["speeds"])
        for db, row in zip(sw["deadbands"], sw["grid"]):
            print(f"  db {db:4.1f}: " + "  ".join(f"{c['class']:>4}({c['vx_avg']:+.3f})" for c in row))
    if a.png and sw:
        os.makedirs(os.path.dirname(a.png) or ".", exist_ok=True); write_png(a.png, r, sw); print("PNG:", a.png)
    if a.json:
        with open(a.json, "w") as f: json.dump({"run": r, "sweep": sw}, f, default=str)
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
