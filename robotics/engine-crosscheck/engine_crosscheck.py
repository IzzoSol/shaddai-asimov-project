#!/usr/bin/env python3
"""engine_crosscheck.py: run identical plot scenarios in several physics engines and score each against
closed-form answers. SIM ONLY. Original code, MIT. CPU only.

Engines:
  mujoco  - MuJoCo (pip install mujoco, Apache-2.0), default Euler integrator, dt 1 ms
  ref2d   - our own planar sequential-impulse rigid-body integrator (refsim2d.py), dt 1 ms
  genesis - Genesis (pip install genesis-world + torch, Apache-2.0), CPU backend, loads the SAME MJCF as
            MuJoCo; skipped cleanly when it is not installed or fails to initialize

Scenarios (all in the plot's vertical x-z plane):
  drop     0.2 m, 1 kg box dropped from 1 m, restitution target e = 0.5 -> impact time sqrt(2h/g),
           first bounce apex e^2 h, then settles at rest height 0.1 m
  slide    box launched at 2 m/s on ground with mu = 0.5 -> stop distance v0^2/(2 mu g), time v0/(mu g)
  pendulum 1 kg bob on a 1 m massless arm, released at 1.0 rad -> exact large-amplitude period
           4 sqrt(I/(m g L)) K(sin(theta0/2)), energy conserved
  log      0.1 m radius, 0.6 m long, 2 kg log rolling from rest down a 20 deg plot slope (mu 0.8) ->
           s = 1/2 (2/3) g sin(a) t^2 (rolling without slip), energy conserved
  seedpod  0.05 m, 0.1 kg seed pod (solid sphere) on the same slope -> s = 1/2 (5/7) g sin(a) t^2
Metrics: error vs analytic, energy drift, wall time per simulated second.
Exit codes: 0 ok, 1 a check failed, 2 bad input / mujoco missing.
"""
import argparse, json, math, os, sys, tempfile, time, zlib, struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import refsim2d as R

try:
    import mujoco
except Exception:  # pragma: no cover
    mujoco = None

G = 9.81
DT = 1e-3
SC = {
    "drop": dict(T=3.0, h=1.0, half=0.1, m=1.0, e=0.5, mu=0.5),
    "slide": dict(T=1.5, v0=2.0, half=0.1, m=1.0, mu=0.5),
    "pendulum": dict(T=20.0, L=1.0, m=1.0, r=0.03, th0=1.0),
    "log": dict(T=1.5, r=0.1, len=0.6, m=2.0, slope_deg=20.0, mu=0.8, k=0.5),
    "seedpod": dict(T=1.5, r=0.05, m=0.1, slope_deg=20.0, mu=0.8, k=0.4),
}
SCENARIOS = list(SC)


# ---------------------------------------------------------------- analytic answers
def ellipk(k):
    """Complete elliptic integral of the first kind K(k) via the arithmetic-geometric mean."""
    a, b = 1.0, math.sqrt(1.0 - k * k)
    for _ in range(30):
        a, b = 0.5 * (a + b), math.sqrt(a * b)
    return math.pi / (2.0 * a)


def pendulum_ipivot(p):
    return p["m"] * p["L"] ** 2 + 0.4 * p["m"] * p["r"] ** 2


def analytic(name):
    p = SC[name]
    if name == "drop":
        return dict(t_impact=math.sqrt(2 * p["h"] / G), apex=p["e"] ** 2 * p["h"], z_rest=p["half"])
    if name == "slide":
        return dict(stop_dist=p["v0"] ** 2 / (2 * p["mu"] * G), stop_time=p["v0"] / (p["mu"] * G))
    if name == "pendulum":
        I = pendulum_ipivot(p)
        return dict(period=4 * math.sqrt(I / (p["m"] * G * p["L"])) * ellipk(math.sin(p["th0"] / 2)),
                    period_small=2 * math.pi * math.sqrt(I / (p["m"] * G * p["L"])))
    a = G * math.sin(math.radians(p["slope_deg"])) / (1 + p["k"])
    return dict(accel=a, dist=0.5 * a * p["T"] ** 2, mu_min=math.tan(math.radians(p["slope_deg"])) * p["k"] / (1 + p["k"]))


# ---------------------------------------------------------------- shared MJCF (MuJoCo and Genesis)
def mjcf(name):
    p = SC[name]
    head = ('<mujoco model="xcheck_%s"><compiler angle="radian"/>'
            '<option timestep="%g" gravity="0 0 -%g"/>' % (name, DT, G))
    if name in ("drop", "slide"):
        h = p["half"]
        z0 = p["h"] + h if name == "drop" else h
        # restitution e of a linear spring-damper: zeta = -ln e / sqrt(pi^2 + ln^2 e)
        solref = ' solref="0.01 %.4f"' % (-math.log(p["e"]) / math.sqrt(math.pi ** 2 + math.log(p["e"]) ** 2)) if name == "drop" else ""
        return head + ('<worldbody><geom name="ground" type="plane" size="5 5 0.1" friction="%g 0.005 0.0001"%s/>'
                       '<body name="obj" pos="0 0 %g"><freejoint/><geom type="box" size="%g %g %g" mass="%g" friction="%g 0.005 0.0001"%s/>'
                       '</body></worldbody></mujoco>' % (p["mu"], solref, z0, h, h, h, p["m"], p["mu"], solref))
    if name == "pendulum":
        L, r, m = p["L"], p["r"], p["m"]
        Ic = 0.4 * m * r * r
        return head + ('<worldbody><body name="obj" pos="0 0 2"><joint name="hinge" type="hinge" axis="0 1 0"/>'
                       '<inertial pos="0 0 %g" mass="%g" diaginertia="%g %g %g"/>'
                       '<geom type="sphere" pos="0 0 %g" size="%g" contype="0" conaffinity="0" mass="0"/>'
                       '</body></worldbody></mujoco>' % (-L, m, Ic, Ic, Ic, -L, r))
    a = math.radians(p["slope_deg"])
    r = p["r"]
    cx, cz = r * math.sin(a), r * math.cos(a)  # touching the slope plane at the origin
    if name == "log":
        geom = '<geom type="cylinder" size="%g %g" euler="1.5707963 0 0" mass="%g" friction="%g 0.005 0.0001"/>' % (r, p["len"] / 2, p["m"], p["mu"])
    else:
        geom = '<geom type="sphere" size="%g" mass="%g" friction="%g 0.005 0.0001"/>' % (r, p["m"], p["mu"])
    return head + ('<worldbody><geom name="slope" type="plane" size="10 5 0.1" euler="0 %.9f 0" friction="%g 0.005 0.0001"/>'
                   '<body name="obj" pos="%.9f 0 %.9f"><freejoint/>%s</body></worldbody></mujoco>' % (a, p["mu"], cx, cz, geom))


def initial_qvel(name):
    if name == "slide":
        return [SC["slide"]["v0"], 0, 0, 0, 0, 0]
    return None


def initial_qpos(name):
    if name == "pendulum":
        return [SC["pendulum"]["th0"]]
    return None


# ---------------------------------------------------------------- engines -> planar trajectories
# Each runner returns dict(t, x, z, th, vx, vz, w, ncon, wall) with x, z of the COM (pendulum: th, w
# are the hinge angle / rate) sampled every step.
def _empty(n):
    return {k: np.zeros(n) for k in ("t", "x", "z", "th", "vx", "vz", "w", "ncon")}


def run_mujoco(name):
    if mujoco is None:
        raise RuntimeError("mujoco not installed")
    m = mujoco.MjModel.from_xml_string(mjcf(name))
    d = mujoco.MjData(m)
    if initial_qpos(name):
        d.qpos[:1] = initial_qpos(name)
    if initial_qvel(name):
        d.qvel[:] = initial_qvel(name)
    mujoco.mj_forward(m, d)
    n = int(round(SC[name]["T"] / DT))
    tr = _empty(n)
    bid = m.body("obj").id
    t0 = time.perf_counter()
    for i in range(n):
        mujoco.mj_step(m, d)
        tr["t"][i] = d.time
        tr["x"][i], tr["z"][i] = d.xipos[bid][0], d.xipos[bid][2]
        tr["ncon"][i] = d.ncon
        if name == "pendulum":
            tr["th"][i], tr["w"][i] = d.qpos[0], d.qvel[0]
            Rm = d.xmat[bid].reshape(3, 3)
        else:
            Rm = d.xmat[bid].reshape(3, 3)
            tr["th"][i] = math.atan2(Rm[0, 2], Rm[0, 0])
            tr["vx"][i], tr["vz"][i] = d.qvel[0], d.qvel[2]
            tr["w"][i] = (Rm @ d.qvel[3:6])[1]
    tr["wall"] = time.perf_counter() - t0
    if name != "pendulum":
        tr["th"] = np.unwrap(tr["th"])
    return tr


def ref_world(name):
    p = SC[name]
    w = R.World(dt=DT)
    if name in ("drop", "slide"):
        h = p["half"]
        w.plane((0.0, 1.0), mu=p["mu"], e=p.get("e", 0.0))
        I = p["m"] * (2 * h) ** 2 / 6.0
        z0 = p["h"] + h if name == "drop" else h
        v0 = (p["v0"], 0.0) if name == "slide" else (0.0, 0.0)
        b = w.add(R.Body(p["m"], I, (0.0, z0), vel=v0, shape=("box", h, h)))
    elif name == "pendulum":
        L, th0 = p["L"], p["th0"]
        # hinge at (0, 2); bob hangs at local (0, -L) in a hinge-attached frame rotated by th0
        b = w.add(R.Body(p["m"], 0.4 * p["m"] * p["r"] ** 2, (0.0, 2.0), theta=th0, shape=("disc", p["r"])))
        bx, bz = b.rot(0.0, -L)
        b.p = [bx, 2.0 + bz]
        w.pin(b, (0.0, L), (0.0, 2.0))  # pivot is +L above the bob in the body frame
    else:
        a = math.radians(p["slope_deg"])
        w.plane((math.sin(a), math.cos(a)), mu=p["mu"])
        r = p["r"]
        b = w.add(R.Body(p["m"], p["k"] * p["m"] * r * r, (r * math.sin(a), r * math.cos(a)), shape=("disc", r)))
    return w, b


def run_ref2d(name):
    w, b = ref_world(name)
    n = int(round(SC[name]["T"] / DT))
    tr = _empty(n)
    t0 = time.perf_counter()
    for i in range(n):
        w.step()
        tr["t"][i] = w.t
        tr["x"][i], tr["z"][i] = b.p
        tr["th"][i] = b.th
        tr["vx"][i], tr["vz"][i] = b.v
        tr["w"][i] = b.w
        tr["ncon"][i] = w.n_contacts
    tr["wall"] = time.perf_counter() - t0
    return tr


GENESIS_KEEP_ARMATURE = False
_GS = {"tried": False, "ok": False, "err": None, "mod": None}


def genesis_available():
    if not _GS["tried"]:
        _GS["tried"] = True
        try:
            import genesis as gs  # noqa
            gs.init(backend=gs.cpu, logging_level="warning")
            _GS.update(ok=True, mod=gs)
        except BaseException as e:  # ImportError, missing torch, init failure, SystemExit
            _GS["err"] = "%s: %s" % (type(e).__name__, str(e).splitlines()[0][:160] if str(e) else "")
    return _GS["ok"]


def run_genesis(name):
    if not genesis_available():
        raise RuntimeError("genesis unavailable (%s)" % _GS["err"])
    gs = _GS["mod"]
    fd, path = tempfile.mkstemp(suffix=".xml")
    with os.fdopen(fd, "w") as f:
        f.write(mjcf(name))
    try:
        scene = gs.Scene(sim_options=gs.options.SimOptions(dt=DT, gravity=(0, 0, -G)), show_viewer=False)
        ent = scene.add_entity(gs.morphs.MJCF(file=path))
        scene.build()
        # Genesis adds a default 0.1 kg m^2 armature to hinge dofs; the shared MJCF has none, so zero it
        # (with the default the pendulum period comes out ~+4.9% long, see README)
        if name == "pendulum" and not GENESIS_KEEP_ARMATURE:
            ent.set_dofs_armature(np.zeros(1))
        if initial_qpos(name):
            ent.set_dofs_position(np.array(initial_qpos(name)))
        if initial_qvel(name):
            ent.set_dofs_velocity(np.array(initial_qvel(name), dtype=float))
        n = int(round(SC[name]["T"] / DT))
        tr = _empty(n)
        link = ent.get_link("obj")
        t0 = time.perf_counter()
        for i in range(n):
            scene.step()
            tr["t"][i] = (i + 1) * DT
            if name == "drop":
                c = ent.get_contacts()
                tr["ncon"][i] = len(np.asarray(c["geom_a"]).reshape(-1)) if c else 0
            else:
                tr["ncon"][i] = 1  # only the drop scenario uses the contact count
            pos = np.asarray(link.get_pos()).reshape(-1)[:3]
            if name == "pendulum":
                L = SC[name]["L"]
                th = float(np.asarray(ent.get_dofs_position()).reshape(-1)[0])
                tr["th"][i], tr["w"][i] = th, float(np.asarray(ent.get_dofs_velocity()).reshape(-1)[0])
                tr["x"][i], tr["z"][i] = pos[0] - L * math.sin(th), pos[2] - L * math.cos(th)
            else:
                qd = np.asarray(ent.get_dofs_velocity()).reshape(-1)
                q = np.asarray(link.get_quat()).reshape(-1)  # w, x, y, z
                tr["x"][i], tr["z"][i] = pos[0], pos[2]
                tr["vx"][i], tr["vz"][i] = qd[0], qd[2]
                tr["w"][i] = qd[4]
                qw, qx, qy, qz = q
                tr["th"][i] = math.atan2(2 * (qw * qy + qx * qz), 1 - 2 * (qx * qx + qy * qy))
        tr["wall"] = time.perf_counter() - t0
        return tr
    finally:
        os.unlink(path)


ENGINES = {"mujoco": run_mujoco, "ref2d": run_ref2d, "genesis": run_genesis}


# ---------------------------------------------------------------- scoring
def energy(name, tr):
    p = SC[name]
    if name == "pendulum":
        I = pendulum_ipivot(p)
        return p["m"] * G * tr["z"] + 0.5 * I * tr["w"] ** 2
    if name in ("drop", "slide"):
        I = p["m"] * (2 * p["half"]) ** 2 / 6.0
    else:
        I = p["k"] * p["m"] * p["r"] ** 2
    return p["m"] * G * tr["z"] + 0.5 * p["m"] * (tr["vx"] ** 2 + tr["vz"] ** 2) + 0.5 * I * tr["w"] ** 2


def score(name, tr):
    p, an = SC[name], analytic(name)
    E = energy(name, tr)
    out = {"wall_per_sim_s": tr["wall"] / p["T"]}
    t = tr["t"]
    if name == "drop":
        bottom = tr["z"] - p["half"]
        hit = np.nonzero(tr["ncon"] > 0)[0]
        i0 = int(hit[0]) if len(hit) else len(t) - 1
        # sub-step impact time: interpolate where the free-fall bottom crossed 0
        ti = t[i0]
        if i0 > 0 and bottom[i0 - 1] > 0:
            ti = t[i0 - 1] + DT * bottom[i0 - 1] / max(bottom[i0 - 1] - bottom[i0], 1e-12)
        out["t_impact_s"] = ti
        out["t_impact_err_ms"] = 1e3 * (ti - an["t_impact"])
        E0 = E[0]
        pre = slice(0, max(i0 - 1, 1))
        out["freefall_energy_drift_pct"] = 100 * float(np.max(np.abs(E[pre] - E0)) / E0)
        # first bounce apex: after the body leaves contact, max bottom height until next contact
        after = np.arange(len(t)) > i0
        off = np.nonzero(after & (tr["ncon"] == 0))[0]
        apex = 0.0
        if len(off):
            j0 = off[0]
            rec = np.nonzero((np.arange(len(t)) > j0) & (tr["ncon"] > 0))[0]
            j1 = rec[0] if len(rec) else len(t)
            apex = float(np.max(bottom[j0:j1]))
        out["apex_m"] = apex
        out["apex_err_pct"] = 100 * (apex - an["apex"]) / an["apex"]
        out["restitution_eff"] = math.sqrt(max(apex, 0) / p["h"])
        spd = np.hypot(tr["vx"], tr["vz"])
        moving = np.nonzero(spd > 0.01)[0]
        out["settle_s"] = float(t[moving[-1]]) if len(moving) else 0.0
        out["rest_err_mm"] = 1e3 * (tr["z"][-1] - an["z_rest"])
        out["tilt_end_deg"] = math.degrees(abs(tr["th"][-1]))
        # apex is reported, not gated: each engine maps "e = 0.5" onto its own contact model differently
        out["pass"] = bool(abs(out["t_impact_err_ms"]) < 3 and abs(out["rest_err_mm"]) < 3 and out["settle_s"] < p["T"] - 0.2)
        out["sane"] = bool(abs(out["t_impact_err_ms"]) < 10 and abs(out["rest_err_mm"]) < 10 and 0 < apex < p["h"])
    elif name == "slide":
        v = tr["vx"]
        st = np.nonzero(np.abs(v) < 1e-3)[0]
        i = int(st[0]) if len(st) else len(t) - 1
        out["stop_dist_m"] = float(tr["x"][i])
        out["stop_time_s"] = float(t[i])
        out["stop_dist_err_pct"] = 100 * (out["stop_dist_m"] - an["stop_dist"]) / an["stop_dist"]
        out["stop_time_err_pct"] = 100 * (out["stop_time_s"] - an["stop_time"]) / an["stop_time"]
        out["tilt_max_deg"] = math.degrees(float(np.max(np.abs(tr["th"]))))
        # dissipated energy should equal the friction work mu m g d
        dE = (E[0] - E[i]) if i > 0 else 0.0
        out["friction_work_err_pct"] = 100 * (dE - p["mu"] * p["m"] * G * out["stop_dist_m"]) / max(p["mu"] * p["m"] * G * out["stop_dist_m"], 1e-9)
        out["pass"] = bool(abs(out["stop_dist_err_pct"]) < 5)
        out["sane"] = bool(abs(out["stop_dist_err_pct"]) < 20)
    elif name == "pendulum":
        th = tr["th"]
        up = np.nonzero((th[:-1] < 0) & (th[1:] >= 0))[0]
        tc = t[up] + DT * (-th[up]) / (th[up + 1] - th[up])
        per = float(np.mean(np.diff(tc))) if len(tc) > 1 else float("nan")
        out["period_s"] = per
        out["period_err_pct"] = 100 * (per - an["period"]) / an["period"]
        E0 = p["m"] * G * (2.0 - p["L"] * math.cos(p["th0"]))
        out["energy_drift_pct"] = 100 * float((E[-1] - E0) / (E0 - p["m"] * G * (2.0 - p["L"])))
        out["energy_drift_max_pct"] = 100 * float(np.max(np.abs(E - E0)) / (E0 - p["m"] * G * (2.0 - p["L"])))
        out["amp_end_rad"] = float(np.max(np.abs(th[-int(per / DT):]))) if np.isfinite(per) else float("nan")
        out["pass"] = bool(abs(out["period_err_pct"]) < 1 and abs(out["energy_drift_max_pct"]) < 5)
        out["sane"] = bool(abs(out["period_err_pct"]) < 3 and abs(out["energy_drift_max_pct"]) < 20)
    else:
        a = math.radians(p["slope_deg"])
        # distance from the start pose (before step 1)
        x0, z0 = p["r"] * math.sin(a), p["r"] * math.cos(a)
        s = (tr["x"] - x0) * math.cos(a) - (tr["z"] - z0) * math.sin(a)
        out["dist_m"] = float(s[-1])
        out["dist_err_pct"] = 100 * (s[-1] - an["dist"]) / an["dist"]
        v_along = tr["vx"] * math.cos(a) - tr["vz"] * math.sin(a)
        out["slip_pct"] = 100 * float((v_along[-1] - tr["w"][-1] * p["r"]) / max(v_along[-1], 1e-9))
        Es = p["m"] * G * z0
        drop = p["m"] * G * (z0 - tr["z"][-1])
        out["energy_drift_pct"] = 100 * float((E[-1] - Es) / max(drop, 1e-9))
        off = np.nonzero(tr["ncon"] == 0)[0]
        out["airborne_steps"] = int(len(off))
        out["pass"] = bool(abs(out["dist_err_pct"]) < 3 and abs(out["energy_drift_pct"]) < 5)
        out["sane"] = bool(abs(out["dist_err_pct"]) < 15 and abs(out["energy_drift_pct"]) < 25)
    return out


def run_all(engines=("mujoco", "ref2d", "genesis"), scenarios=SCENARIOS, verbose=True, keep=False):
    res, trs, skipped = {}, {}, {}
    for eng in engines:
        for sc in scenarios:
            try:
                tr = ENGINES[eng](sc)
            except Exception as e:
                skipped[eng] = str(e).splitlines()[0][:200] if str(e) else type(e).__name__
                if verbose:
                    print("  %-8s skipped: %s" % (eng, skipped[eng]))
                break
            r = score(sc, tr)
            res.setdefault(eng, {})[sc] = r
            if keep:
                trs[(eng, sc)] = tr
            if verbose:
                print("  %-8s %-9s %s" % (eng, sc, fmt(sc, r)))
    return res, trs, skipped


def fmt(sc, r):
    w = "wall/sim-s %.3f s" % r["wall_per_sim_s"]
    ok = "ok " if r["pass"] else "FAIL"
    if sc == "drop":
        return "%s impact %+.2f ms | apex %.3f m (%+.1f%%, e_eff %.2f) | settle %.2f s | rest %+.2f mm | %s" % (
            ok, r["t_impact_err_ms"], r["apex_m"], r["apex_err_pct"], r["restitution_eff"], r["settle_s"], r["rest_err_mm"], w)
    if sc == "slide":
        return "%s stop %.4f m (%+.2f%%) in %.3f s (%+.2f%%) | friction work %+.2f%% | %s" % (
            ok, r["stop_dist_m"], r["stop_dist_err_pct"], r["stop_time_s"], r["stop_time_err_pct"], r["friction_work_err_pct"], w)
    if sc == "pendulum":
        return "%s period %.5f s (%+.3f%%) | energy drift end %+.3f%% max %.3f%% | %s" % (
            ok, r["period_s"], r["period_err_pct"], r["energy_drift_pct"], r["energy_drift_max_pct"], w)
    return "%s dist %.4f m (%+.2f%%) | slip %+.2f%% | energy %+.2f%% of drop | %s" % (
        ok, r["dist_m"], r["dist_err_pct"], r["slip_pct"], r["energy_drift_pct"], w)


# ---------------------------------------------------------------- tiny PNG writer (no matplotlib)
FONT = {  # 3x5 glyphs, rows top->bottom, 3 bits each
    "0": (7, 5, 5, 5, 7), "1": (2, 6, 2, 2, 7), "2": (7, 1, 7, 4, 7), "3": (7, 1, 7, 1, 7),
    "4": (5, 5, 7, 1, 1), "5": (7, 4, 7, 1, 7), "6": (7, 4, 7, 5, 7), "7": (7, 1, 1, 1, 1), "8": (7, 5, 7, 5, 7),
    "9": (7, 5, 7, 1, 7), ".": (0, 0, 0, 0, 2), "-": (0, 0, 7, 0, 0), "+": (0, 2, 7, 2, 0), "%": (5, 1, 2, 4, 5),
    " ": (0, 0, 0, 0, 0), ":": (0, 2, 0, 2, 0), "/": (1, 1, 2, 4, 4), "(": (2, 4, 4, 4, 2), ")": (2, 1, 1, 1, 2),
    "A": (2, 5, 7, 5, 5), "B": (6, 5, 6, 5, 6), "C": (7, 4, 4, 4, 7), "D": (6, 5, 5, 5, 6), "E": (7, 4, 6, 4, 7),
    "F": (7, 4, 6, 4, 4), "G": (7, 4, 5, 5, 7), "H": (5, 5, 7, 5, 5), "I": (7, 2, 2, 2, 7), "J": (1, 1, 1, 5, 7),
    "K": (5, 5, 6, 5, 5), "L": (4, 4, 4, 4, 7), "M": (5, 7, 7, 5, 5), "N": (6, 5, 5, 5, 5), "O": (7, 5, 5, 5, 7),
    "P": (7, 5, 7, 4, 4), "Q": (7, 5, 5, 7, 1), "R": (6, 5, 6, 5, 5), "S": (7, 4, 7, 1, 7), "T": (7, 2, 2, 2, 2),
    "U": (5, 5, 5, 5, 7), "V": (5, 5, 5, 5, 2), "W": (5, 5, 7, 7, 5), "X": (5, 5, 2, 5, 5), "Y": (5, 5, 2, 2, 2),
    "Z": (7, 1, 2, 4, 7), "=": (0, 7, 0, 7, 0),
}


def text(img, x, y, s, col, sc=2):
    for ch in s.upper():
        g = FONT.get(ch, FONT[" "])
        for r, bits in enumerate(g):
            for c in range(3):
                if bits >> (2 - c) & 1:
                    img[y + r * sc:y + (r + 1) * sc, x + c * sc:x + (c + 1) * sc] = col
        x += 4 * sc


def line(img, x0, y0, x1, y1, col, th=1):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    xs = np.linspace(x0, x1, n).round().astype(int)
    ys = np.linspace(y0, y1, n).round().astype(int)
    H, W = img.shape[:2]
    for dx in range(-(th // 2), th - th // 2):
        for dy in range(-(th // 2), th - th // 2):
            xx, yy = np.clip(xs + dx, 0, W - 1), np.clip(ys + dy, 0, H - 1)
            img[yy, xx] = col


def write_png(path, img):
    H, W = img.shape[:2]
    raw = b"".join(b"\x00" + img[y].astype(np.uint8).tobytes() for y in range(H))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
                chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


COLS = {"mujoco": (40, 110, 220), "ref2d": (220, 90, 30), "genesis": (40, 160, 70), "analytic": (20, 20, 20)}


def panel(img, x0, y0, w, h, title, series, xr, yr):
    img[y0:y0 + h, x0:x0 + w] = (250, 250, 246)
    img[y0, x0:x0 + w] = img[y0 + h - 1, x0:x0 + w] = (150, 150, 150)
    img[y0:y0 + h, x0] = img[y0:y0 + h, x0 + w - 1] = (150, 150, 150)
    text(img, x0 + 6, y0 + 6, title, (30, 30, 30))
    def X(v): return x0 + 4 + (v - xr[0]) / (xr[1] - xr[0]) * (w - 8)
    def Y(v): return y0 + h - 4 - (v - yr[0]) / (yr[1] - yr[0]) * (h - 26)
    for col, xs, ys, dashed in series:
        k = max(1, len(xs) // 600)
        xs, ys = xs[::k], np.clip(ys[::k], yr[0], yr[1])
        for i in range(len(xs) - 1):
            if dashed and (i // 6) % 2:
                continue
            line(img, X(xs[i]), Y(ys[i]), X(xs[i + 1]), Y(ys[i + 1]), col, 2)


def render(path, trs, res):
    W, H = 1200, 700
    img = np.full((H, W, 3), 255, np.uint8)
    text(img, 12, 10, "ENGINE CROSS-CHECK ON PLOT SCENARIOS  (BLUE MUJOCO  ORANGE REF2D  GREEN GENESIS  DASHED ANALYTIC)", (0, 0, 0))
    engs = sorted({e for e, _ in trs})
    pw, ph = 380, 300
    # drop: bottom height vs t
    s = [(COLS[e], trs[(e, "drop")]["t"], trs[(e, "drop")]["z"] - SC["drop"]["half"], False) for e in engs if (e, "drop") in trs]
    tt = np.linspace(0, analytic("drop")["t_impact"], 100)
    s.append((COLS["analytic"], tt, SC["drop"]["h"] - 0.5 * G * tt ** 2, True))
    panel(img, 10, 40, pw, ph, "BOX DROP: HEIGHT M VS T 0-3 S", s, (0, 3), (-0.02, 1.05))
    # slide: x vs t
    s = [(COLS[e], trs[(e, "slide")]["t"], trs[(e, "slide")]["x"], False) for e in engs if (e, "slide") in trs]
    a = SC["slide"]; tt = np.linspace(0, 1.5, 200); ts = analytic("slide")["stop_time"]
    s.append((COLS["analytic"], tt, np.where(tt < ts, a["v0"] * tt - 0.5 * a["mu"] * G * tt ** 2, analytic("slide")["stop_dist"]), True))
    panel(img, 410, 40, pw, ph, "SLIDE MU 0.5: X M VS T", s, (0, 1.5), (0, 0.5))
    # pendulum: energy drift % vs t
    s = []
    for e in engs:
        if (e, "pendulum") in trs:
            tr = trs[(e, "pendulum")]; E = energy("pendulum", tr); p = SC["pendulum"]
            E0 = p["m"] * G * (2 - p["L"] * math.cos(p["th0"])); swing = E0 - p["m"] * G * (2 - p["L"])
            s.append((COLS[e], tr["t"], 100 * (E - E0) / swing, False))
    s.append((COLS["analytic"], np.array([0, 20.0]), np.zeros(2), True))
    panel(img, 810, 40, pw, ph, "PENDULUM ENERGY DRIFT % VS T 0-20 S", s, (0, 20), (-6, 2))
    # pendulum angle first 5 s
    s = [(COLS[e], trs[(e, "pendulum")]["t"], trs[(e, "pendulum")]["th"], False) for e in engs if (e, "pendulum") in trs]
    panel(img, 10, 370, pw, ph, "PENDULUM ANGLE RAD (1.0 RAD START)", s, (0, 20), (-1.1, 1.1))
    for k, sc in enumerate(("log", "seedpod")):
        p = SC[sc]; aa = math.radians(p["slope_deg"]); x0, z0 = p["r"] * math.sin(aa), p["r"] * math.cos(aa)
        s = []
        for e in engs:
            if (e, sc) in trs:
                tr = trs[(e, sc)]
                s.append((COLS[e], tr["t"], (tr["x"] - x0) * math.cos(aa) - (tr["z"] - z0) * math.sin(aa), False))
        tt = np.linspace(0, p["T"], 100)
        s.append((COLS["analytic"], tt, 0.5 * analytic(sc)["accel"] * tt ** 2, True))
        panel(img, 410 + 400 * k, 370, pw, ph, ("LOG" if sc == "log" else "SEED POD") + " ON 20 DEG SLOPE: S M VS T", s, (0, p["T"]), (0, 3.6))
    write_png(path, img)


# ---------------------------------------------------------------- self-test
def self_test(verbose=True):
    checks = []
    def ck(name, ok, info=""):
        checks.append(ok)
        if verbose:
            print("  [%s] %s %s" % ("ok" if ok else "FAIL", name, info))
    ck("ellipK(0) = pi/2 and K(0.5)", abs(ellipk(0) - math.pi / 2) < 1e-14 and abs(ellipk(0.5) - 1.685750354812596) < 1e-12)
    an = analytic("slide")
    ck("analytic slide d = v0^2/(2 mu g)", abs(an["stop_dist"] - 4 / (2 * 0.5 * G)) < 1e-12, "%.4f m" % an["stop_dist"])
    # ref2d: free fall is exact to O(dt)
    w = R.World(); b = w.add(R.Body(1, 1, (0, 10), shape=("disc", 0.1)))
    for _ in range(500): w.step()
    ck("ref2d free fall z(0.5 s)", abs(b.p[1] - (10 - 0.5 * G * 0.25)) < 0.5 * G * 0.5 * DT * 1.01, "%.5f" % b.p[1])
    # ref2d resting box carries m g in normal impulse and does not sink
    w = R.World(); w.plane((0, 1), mu=0.5); b = w.add(R.Body(2, 2 * 0.04 / 6, (0, 0.1), shape=("box", 0.1, 0.1)))
    for _ in range(1000): w.step()
    ln = sum(v[0] for v in w.cache.values())
    ck("ref2d box at rest: sum normal impulse = m g dt", abs(ln - 2 * G * DT) < 1e-6 and abs(b.p[1] - 0.1) < 1e-3, "%.3e" % (ln / DT))
    # friction cone: box on a 10 deg slope with mu 0.5 sticks, with mu 0.1 slides
    for mu, sticks in ((0.5, True), (0.1, False)):
        a = math.radians(10); w = R.World(); w.plane((math.sin(a), math.cos(a)), mu=mu)
        b = w.add(R.Body(1, 0.04 / 6, (0.1 * math.sin(a), 0.1 * math.cos(a)), theta=a, shape=("box", 0.1, 0.1)))
        for _ in range(500): w.step()
        moved = math.hypot(b.p[0] - 0.1 * math.sin(a), b.p[1] - 0.1 * math.cos(a))
        ck("ref2d box on 10 deg slope mu %.1f %s" % (mu, "sticks" if sticks else "slides"), (moved < 2e-3) == sticks, "%.4f m" % moved)
    # the restitution threshold stops micro-bounces
    r = score("drop", run_ref2d("drop"))
    ck("ref2d drop scores", r["pass"], fmt("drop", r))
    if mujoco is not None:
        m = mujoco.MjModel.from_xml_string(mjcf("log"))
        ck("MJCF log mass / axial inertia = 1/2 m r^2", abs(m.body_mass[1] - 2.0) < 1e-9 and
           abs(min(m.body_inertia[1]) - 0.5 * 2.0 * 0.01) < 1e-9, str(np.round(m.body_inertia[1], 5)))
        r = score("pendulum", run_mujoco("pendulum"))
        ck("mujoco pendulum period within 0.05% of the elliptic-integral answer", abs(r["period_err_pct"]) < 0.05, "%+.4f%%" % r["period_err_pct"])
        r = score("slide", run_mujoco("slide"))
        ck("mujoco slide within 5% of mu g", r["pass"], fmt("slide", r))
    else:
        ck("mujoco installed", False)
    img = np.zeros((20, 30, 3), np.uint8); text(img, 1, 1, "OK 1.5%", (255, 255, 255))
    fd, p = tempfile.mkstemp(suffix=".png"); os.close(fd); write_png(p, img)
    with open(p, "rb") as f: hdr = f.read(24)
    os.unlink(p)
    ck("PNG writer header", hdr[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", hdr[16:24]) == (30, 20))
    ok = sum(checks)
    if verbose:
        print("self-test %d/%d" % (ok, len(checks)))
    return ok == len(checks)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--engines", default="mujoco,ref2d,genesis")
    ap.add_argument("--scenarios", default=",".join(SCENARIOS))
    ap.add_argument("--png", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--genesis-default-armature", action="store_true", help="keep Genesis' default hinge armature")
    a = ap.parse_args(argv)
    if a.self_test:
        return 0 if self_test() else 1
    global GENESIS_KEEP_ARMATURE
    GENESIS_KEEP_ARMATURE = a.genesis_default_armature
    engs = [e for e in a.engines.split(",") if e]
    scs = [s for s in a.scenarios.split(",") if s]
    if any(e not in ENGINES for e in engs) or any(s not in SC for s in scs):
        print("unknown engine or scenario", file=sys.stderr)
        return 2
    if "mujoco" in engs and mujoco is None:
        print("mujoco missing: pip install mujoco", file=sys.stderr)
        return 2
    print("analytic: " + "; ".join("%s %s" % (s, {k: round(v, 5) for k, v in analytic(s).items()}) for s in scs))
    t0 = time.time()
    res, trs, skipped = run_all(engs, scs, keep=bool(a.png))
    print("total %.1f s" % (time.time() - t0))
    if a.png:
        render(a.png, trs, res)
        print("wrote", a.png)
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"results": res, "skipped": skipped, "genesis_error": _GS["err"]}, f, indent=1)
    tol = sum(r["pass"] for e in res.values() for r in e.values())
    tot = sum(len(e) for e in res.values())
    print("within tolerance: %d/%d; gross-error (sanity) failures: %s" % (tol, tot, [
        "%s/%s" % (e, s) for e, rs in res.items() for s, r in rs.items() if not r["sane"]] or "none"))
    if skipped:
        print("skipped engines: " + "; ".join("%s (%s)" % kv for kv in skipped.items()))
    return 0 if all(r["sane"] for e in res.values() for r in e.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
