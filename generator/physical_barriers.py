"""physical barriers (walls, fences, gates, toll bars, blocks): barrier_distance(P) -> (distance,
index) of the first one crossing P
"""

import os
import pickle

import numpy as np
from scipy.spatial import cKDTree

type_names, barrier_curves, arrow_walls = pickle.load(open("barriers.pkl", "rb"))


def _rot(q):
    return np.array(
        [
            -2 * (q[1] * q[3] + q[0] * q[2]),
            2 * (q[0] * q[1] - q[2] * q[3]),
            -(1 - 2 * (q[1] ** 2 + q[2] ** 2)),
        ]
    )


# object types that regularly cross ordinary roads are unreliable; calibrate.py finds them
SKIP = set() if os.environ.get("ROADY_CALIBRATE") else pickle.load(open("ignored_types.pkl", "rb"))
barrier_start, barrier_end, barrier_type = [], [], []
for m, a, qa, b, qb, fl in barrier_curves:
    if m in SKIP or fl[1]:
        continue
    a = np.array(a)
    b = np.array(b)
    l = float(np.linalg.norm(b - a))
    if l < 1.5 or l > 400:
        continue
    n = min(8, int(l // 12) + 1)
    t = np.linspace(0, 1, n + 1)[:, None]
    X = (
        (2 * t**3 - 3 * t**2 + 1) * a
        + (t**3 - 2 * t**2 + t) * _rot(qa) * l
        + (3 * t**2 - 2 * t**3) * b
        + (t**3 - t**2) * _rot(qb) * l
        if n > 1
        else np.array([a, b])
    )
    barrier_start.extend(X[:-1])
    barrier_end.extend(X[1:])
    barrier_type += [m] * n
# free-standing objects (gates, toll bars, containers, blocks...): footprint from the real model
# size, rotated and scaled
model_sizes = pickle.load(open("model_sizes.pkl", "rb"))
_B = 1 << 63
for m, p, q, sc, fl in pickle.load(open("model_positions.pkl", "rb")):
    if m | _B in SKIP:
        continue
    path, mn, mx = model_sizes[m]
    w, x, y, z = q
    c1, s1 = 1 - 2 * (y * y + z * z), 2 * (x * z + w * y)
    c2, s2 = 2 * (x * z - w * y), 1 - 2 * (x * x + y * y)  # world x,z of local x and z axes
    x0, x1 = sorted((mn[0] * sc[0], mx[0] * sc[0]))
    z0, z1 = sorted((mn[2] * sc[2], mx[2] * sc[2]))
    yy = p[1] + max(0.0, mn[1] * abs(sc[1]))

    def f(u, v):
        return (p[0] + c1 * u + s1 * v, yy, p[2] + c2 * u + s2 * v)

    if z1 - z0 < 1.0:
        E_ = [(f(x0, (z0 + z1) / 2), f(x1, (z0 + z1) / 2))]
    elif x1 - x0 < 1.0:
        E_ = [(f((x0 + x1) / 2, z0), f((x0 + x1) / 2, z1))]
    else:
        k_ = [f(x0, z0), f(x1, z0), f(x1, z1), f(x0, z1)]
        E_ = [(k_[i], k_[(i + 1) % 4]) for i in range(4)]
    for u, v in E_:
        barrier_start.append(u)
        barrier_end.append(v)
        barrier_type.append(m | _B)
for m, v in model_sizes.items():
    type_names[m | _B] = v[0]
barrier_start = np.array(barrier_start)
barrier_end = np.array(barrier_end)
barrier_type = np.array(barrier_type, "u8")
_mid = (barrier_start + barrier_end)[:, [0, 2]] / 2
barrier_tree = cKDTree(_mid)


def barrier_distance(P, ext=0.4, ytol=3.0):
    P = np.asarray(P)
    c = P[:, [0, 2]].mean(0)
    r = float(np.hypot(*(P[:, [0, 2]] - c).T).max()) + 14
    k = np.array(barrier_tree.query_ball_point(c, r), int)
    if not len(k):
        return None
    a, b = barrier_start[k], barrier_end[k]
    u = b - a
    L_ = np.hypot(u[:, 0], u[:, 2]) + 1e-6
    e = u / L_[:, None] * ext
    a = a - e
    u = (b + e) - a
    s = 0.0
    for i in range(len(P) - 1):
        p, q = P[i], P[i + 1]
        d = q - p
        den = d[0] * u[:, 2] - d[2] * u[:, 0]
        den[np.abs(den) < 1e-9] = 1e-9
        w = a - p
        t = (w[:, 0] * u[:, 2] - w[:, 2] * u[:, 0]) / den
        v = (w[:, 0] * d[2] - w[:, 2] * d[0]) / den
        y = a[:, 1] + v * u[:, 1]
        ok = (t >= 0) & (t <= 1) & (v >= 0) & (v <= 1) & (np.abs(y - (p[1] + t * d[1])) < ytol)
        if ok.any():
            j = np.nonzero(ok)[0]
            j = j[np.argmin(t[j])]
            return s + float(t[j]) * float(np.hypot(d[0], d[2])), int(k[j])
        s += float(np.hypot(d[0], d[2]))
    return None
