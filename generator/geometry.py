"""model geometry, junction lanes, and the surface under a point"""

import struct

import numpy as np

from game_files import material, model_looks, read_file
from material_surface import surface_category
from tokens import decode_token


def variants(b):
    """variant name -> visibility of every part"""
    h = struct.unpack_from("<16I", b)
    nv, np_, _na, vs = h[4], h[5], h[6], h[7]
    names = [decode_token(q) for q in struct.unpack_from("<%dQ" % nv, b, h[10])] if nv else []
    result = {}
    for v, n in enumerate(names):
        vis = []
        for p in range(np_):
            f, t = struct.unpack_from("<II", b, h[11] + 8 * p)
            x = True
            for a in range(f, t):
                tk, ty, of = struct.unpack_from("<QiI", b, h[13] + 16 * a)
                if decode_token(tk) == "visible":
                    x = bool(struct.unpack_from("<i", b, h[12] + v * vs + of)[0])
            vis.append(x)
        result[n] = vis
    return result


def surface_triangles(p, look, var):
    """triangles with category for visible parts"""
    b = read_file(p)
    g = read_file(p[:-1] + "g")
    L = model_looks(p)
    ms = L.get(look) or list(L.values())[0]
    cs = [(lambda q: surface_category(q[0], q[2]))(material(m)) for m in ms]
    if not any(c in tuple("GDCBW") for c in cs):
        return None
    pc, prt = struct.unpack_from("<II", g, 4)
    po, _, pio = struct.unpack_from("<III", g, 76)
    V = variants(b)
    vis = V.get(var) or (V.get("default") or (list(V.values())[0] if V else None))
    Vt = []
    Cc = []
    for i in range(prt):
        t, n, ix, ln, li = struct.unpack_from("<Q4I", g, po + 24 * i)
        if vis and i < len(vis) and not vis[i]:
            continue
        for k in range(ix, ix + n):
            q = pio + 100 * k
            e, v, um, uc, mi = struct.unpack_from("<IIIIi", g, q)
            st = struct.unpack_from("<i", g, q + 60)[0]
            pof = struct.unpack_from("<i", g, q + 64)[0]
            iof = struct.unpack_from("<i", g, q + 96)[0]
            if not e or not 0 <= mi < len(cs) or cs[mi] is None:
                continue
            a = np.ndarray((v, 3), "<f4", g, pof, (st, 4))
            bb = np.frombuffer(g, "<f4", 6, q + 36)
            if np.abs(a.min(0) - bb[:3]).max() > 0.02 or np.abs(a.max(0) - bb[3:]).max() > 0.02:
                surface_triangles.bad += 1
                continue
            I = np.frombuffer(g, "<u2", e, iof).reshape(-1, 3)
            Vt.append(a[I])
            Cc += [cs[mi]] * len(I)
            surface_triangles.ok += 1
    if not Vt:
        return None
    return np.concatenate(Vt), np.array(Cc)


surface_triangles.bad = surface_triangles.ok = 0


def lane_curves(ppd):
    """curves of all navigation lanes and the exits of a .ppd file"""
    b = read_file(ppd)
    h = struct.unpack_from("<14I", b)
    result = []
    if h[0] != 25:
        return result, []
    for i in range(h[2]):
        f = struct.unpack_from("<6f8ff", b, h[13] + 132 * i + 16)
        s, e = f[0:3], f[3:6]
        L = f[14]

        def d(q):
            return np.array([-2 * (q[1] * q[3] + q[0] * q[2]), 0, -(1 - 2 * (q[1] ** 2 + q[2] ** 2))])

        n = max(2, int(L / 2) + 1)
        t = np.linspace(0, 1, n)[:, None]
        s = np.array(s)
        e = np.array(e)
        m0 = d(f[6:10]) * L
        m1 = d(f[10:14]) * L
        result.append(
            (2 * t**3 - 3 * t**2 + 1) * s
            + (t**3 - 2 * t**2 + t) * m0
            + (3 * t**2 - 2 * t**3) * e
            + (t**3 - t**2) * m1
        )
    nd = [struct.unpack_from("<6f", b, h[12] + 104 * i + 16) for i in range(h[1])]
    return result, nd


def surface_under(T, C, P):
    """category of highest triangle near each point"""
    A, B, D = T[:, 0], T[:, 1], T[:, 2]
    n = np.cross(B - A, D - A)
    u = np.abs(n[:, 1]) > 0.3 * np.linalg.norm(n, axis=1) + 1e-9
    A, B, D, C = A[u], B[u], D[u], C[u]
    mn = np.minimum(np.minimum(A, B), D)
    mx = np.maximum(np.maximum(A, B), D)
    out = []
    for p in P:
        k = np.nonzero((mn[:, 0] <= p[0]) & (mx[:, 0] >= p[0]) & (mn[:, 2] <= p[2]) & (mx[:, 2] >= p[2]))[0]
        if not len(k):
            out.append(None)
            continue
        a, b, c = A[k], B[k], D[k]
        de = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
        de[de == 0] = 1e-12
        l1 = ((b[:, 2] - c[:, 2]) * (p[0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (p[2] - c[:, 2])) / de
        l2 = ((c[:, 2] - a[:, 2]) * (p[0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (p[2] - c[:, 2])) / de
        l3 = 1 - l1 - l2
        i = (l1 > -1e-4) & (l2 > -1e-4) & (l3 > -1e-4)
        y = l1 * a[:, 1] + l2 * b[:, 1] + l3 * c[:, 1]
        i &= np.abs(y - p[1]) < 0.8
        if not i.any():
            out.append(None)
            continue
        kk = np.nonzero(i)[0]
        out.append(str(C[k[kk[np.argmax(y[kk])]]]))
    return out
