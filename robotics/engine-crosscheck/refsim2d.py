"""refsim2d: our own small planar (x-z) rigid-body + contact reference integrator. Original code, MIT.

Bodies move in the vertical x-z plane and rotate about +y (same sign convention as a 3D rotation about y:
local (x, z) -> (c x + s z, -s x + c z)). Shapes: boxes (corner contacts) and discs (cylinder / sphere
cross-section; the moment of inertia is passed in so a disc can stand for a cylinder or a sphere).
Ground = static half-planes n.p >= d with friction mu and restitution e. Pin joints tie a body point to
a world anchor.

Step (semi-implicit Euler, sequential impulses, as in Catto-style game solvers):
  1. v += g dt
  2. build contacts, pre-compute effective masses and the restitution target from the pre-solve
     normal speed; warm-start with last step's accumulated impulses
  3. N iterations: pin joints (2x2 block solve), contact normal (lambda >= 0), Coulomb friction
     (|lambda_t| <= mu lambda_n)
  4. p += v dt, theta += w dt
  5. position-only correction of penetration / joint drift (no velocity bias, so it adds no energy)
Plain Python floats in the inner loop (faster than tiny numpy arrays); numpy for trajectories.
"""
import math
import numpy as np

G = 9.81


def cross(r, p):
    """y-component of r x p for vectors in the x-z plane."""
    return r[1] * p[0] - r[0] * p[1]


class Body:
    def __init__(self, mass, inertia, pos, theta=0.0, vel=(0.0, 0.0), omega=0.0, shape=("disc", 0.1)):
        self.m, self.I = float(mass), float(inertia)
        self.im, self.iI = 1.0 / self.m, 1.0 / self.I
        self.p = [float(pos[0]), float(pos[1])]
        self.th = float(theta)
        self.v = [float(vel[0]), float(vel[1])]
        self.w = float(omega)
        self.shape = shape

    def rot(self, lx, lz):
        c, s = math.cos(self.th), math.sin(self.th)
        return c * lx + s * lz, -s * lx + c * lz

    def points(self):
        """(feature id, world point, offset r from COM, extra radius)"""
        if self.shape[0] == "box":
            hx, hz = self.shape[1], self.shape[2]
            out = []
            for k, (lx, lz) in enumerate(((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))):
                rx, rz = self.rot(lx, lz)
                out.append((k, (self.p[0] + rx, self.p[1] + rz), (rx, rz), 0.0))
            return out
        return [(0, (self.p[0], self.p[1]), (0.0, 0.0), self.shape[1])]

    def energy(self, g=G):
        return self.m * g * self.p[1] + 0.5 * self.m * (self.v[0] ** 2 + self.v[1] ** 2) + 0.5 * self.I * self.w ** 2


class World:
    def __init__(self, dt=1e-3, iters=12, g=G, e_threshold=0.5, slop=5e-4, pos_beta=0.2):
        self.dt, self.iters, self.g = dt, iters, g
        self.bodies, self.planes, self.pins = [], [], []
        self.e_threshold, self.slop, self.pos_beta = e_threshold, slop, pos_beta
        self.cache = {}
        self.t = 0.0
        self.n_contacts = 0

    def add(self, body):
        self.bodies.append(body)
        return body

    def plane(self, normal, d=0.0, mu=0.5, e=0.0):
        nx, nz = normal
        L = math.hypot(nx, nz)
        self.planes.append(((nx / L, nz / L), d, mu, e))

    def pin(self, body, local, anchor):
        self.pins.append([body, (float(local[0]), float(local[1])), (float(anchor[0]), float(anchor[1]))])

    # -- contacts -------------------------------------------------------------------------------------
    def _collide(self):
        cons = []
        for bi, b in enumerate(self.bodies):
            for k, pt, r, rad in b.points():
                for pi, (n, d, mu, e) in enumerate(self.planes):
                    sep = n[0] * pt[0] + n[1] * pt[1] - d - rad
                    if sep < 0.0:
                        # contact point on the body surface
                        rr = (r[0] - rad * n[0], r[1] - rad * n[1])
                        cons.append([bi, (bi, k, pi), n, rr, -sep, mu, e])
        return cons

    def step(self):
        dt, bodies = self.dt, self.bodies
        for b in bodies:
            b.v[1] -= self.g * dt
        raw = self._collide()
        self.n_contacts = len(raw)
        cons = []
        new_cache = {}
        for bi, key, n, r, pen, mu, e in raw:
            b = bodies[bi]
            t = (n[1], -n[0])
            rn, rt = cross(r, n), cross(r, t)
            kn = b.im + rn * rn * b.iI
            kt = b.im + rt * rt * b.iI
            vx = b.v[0] + b.w * r[1]
            vz = b.v[1] - b.w * r[0]
            vn0 = vx * n[0] + vz * n[1]
            target = -e * vn0 if vn0 < -self.e_threshold else 0.0
            ln, lt = self.cache.get(key, (0.0, 0.0))
            if ln or lt:  # warm start
                px, pz = ln * n[0] + lt * t[0], ln * n[1] + lt * t[1]
                b.v[0] += px * b.im
                b.v[1] += pz * b.im
                b.w += cross(r, (px, pz)) * b.iI
            cons.append([b, key, n, t, r, 1.0 / kn, 1.0 / kt, target, mu, ln, lt])
        pins = []
        for pin in self.pins:
            b, loc, anc = pin
            rx, rz = b.rot(*loc)
            u = (rz, -rx)
            k11 = b.im + u[0] * u[0] * b.iI
            k12 = u[0] * u[1] * b.iI
            k22 = b.im + u[1] * u[1] * b.iI
            det = k11 * k22 - k12 * k12
            pins.append((b, (rx, rz), u, (k22 / det, -k12 / det, k11 / det)))
        for _ in range(self.iters):
            for b, r, u, (a11, a12, a22) in pins:
                cvx = b.v[0] + b.w * u[0]
                cvz = b.v[1] + b.w * u[1]
                px, pz = -(a11 * cvx + a12 * cvz), -(a12 * cvx + a22 * cvz)
                b.v[0] += px * b.im
                b.v[1] += pz * b.im
                b.w += (u[0] * px + u[1] * pz) * b.iI
            for c in cons:
                b, key, n, t, r, mn, mt, target, mu, ln, lt = c
                vx = b.v[0] + b.w * r[1]
                vz = b.v[1] - b.w * r[0]
                vn = vx * n[0] + vz * n[1]
                dl = mn * (target - vn)
                new = max(ln + dl, 0.0)
                dl = new - ln
                c[9] = ln = new
                px, pz = dl * n[0], dl * n[1]
                b.v[0] += px * b.im
                b.v[1] += pz * b.im
                b.w += cross(r, (px, pz)) * b.iI
                vx = b.v[0] + b.w * r[1]
                vz = b.v[1] - b.w * r[0]
                vt = vx * t[0] + vz * t[1]
                lim = mu * ln
                new = min(max(lt - mt * vt, -lim), lim)
                dl = new - lt
                c[10] = new
                px, pz = dl * t[0], dl * t[1]
                b.v[0] += px * b.im
                b.v[1] += pz * b.im
                b.w += cross(r, (px, pz)) * b.iI
        for c in cons:
            new_cache[c[1]] = (c[9], c[10])
        self.cache = new_cache
        for b in bodies:
            b.p[0] += b.v[0] * dt
            b.p[1] += b.v[1] * dt
            b.th += b.w * dt
        self._project()
        self.t += dt

    def _project(self):
        """Position-level correction (pseudo-impulses applied to positions only)."""
        for b, loc, anc in self.pins:
            for _ in range(2):
                rx, rz = b.rot(*loc)
                cx, cz = b.p[0] + rx - anc[0], b.p[1] + rz - anc[1]
                u = (rz, -rx)
                k11 = b.im + u[0] * u[0] * b.iI
                k12 = u[0] * u[1] * b.iI
                k22 = b.im + u[1] * u[1] * b.iI
                det = k11 * k22 - k12 * k12
                px = -(k22 * cx - k12 * cz) / det
                pz = -(-k12 * cx + k11 * cz) / det
                b.p[0] += px * b.im
                b.p[1] += pz * b.im
                b.th += (u[0] * px + u[1] * pz) * b.iI
        for bi, key, n, r, pen, mu, e in self._collide():
            corr = self.pos_beta * max(pen - self.slop, 0.0)
            if corr > 0.0:
                b = self.bodies[bi]
                b.p[0] += corr * n[0]
                b.p[1] += corr * n[1]
