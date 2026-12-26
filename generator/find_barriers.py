"""barriers, walls and fences stored as curves or building schemes -> barriers.pkl"""

import os
import pickle
import re
import struct
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from find_objects import last_node_table
from tokens import encode_token


def read_u64(a, off):
    """64-bit numbers at many offsets at once"""
    r = np.zeros(len(off), "u8")
    for k in range(8):
        r |= a[off + k].astype("u8") << np.uint64(8 * k)
    return r


def scan_sector(x):
    """curves and walls of one file, including those nested in compounds (their nodes are
    stored inside the compound)
    """
    f, b, toks, schemes = x
    a = np.frombuffer(b, "u1")
    n = len(a)
    if n < 300:
        return []
    h = (a[1 : n - 129] == 0) & (a[2 : n - 128] == 0) & (a[3 : n - 127] == 0)
    off = np.arange(n - 130)
    I = []
    c = off[(a[: n - 130] == 44) & h[: n - 130]]
    m = read_u64(a, c + 97)
    k = np.isin(m, toks)
    I += [(44, int(q), int(v)) for q, v in zip(c[k], m[k])]
    c = off[(a[: n - 130] == 2) & h[: n - 130]]
    m = read_u64(a, c + 57)
    k = np.isin(m, schemes)
    I += [(2, int(q), int(v)) for q, v in zip(c[k], m[k])]
    if not I:
        return []
    need = {}
    for t, q, m in I:
        o = 57 if t == 44 else 73
        for z in (q + o, q + o + 8):
            need.setdefault(struct.unpack_from("<Q", b, z)[0], [])
    # top-level nodes first (fast), then a raw search only for the uids nested in compounds
    tb = last_node_table(b)
    TP = {}
    if tb is not None:
        d = tb[2]
        o_ = np.argsort(d["u"])
        U = d["u"][o_]
        K = np.array(list(need), "u8")
        if len(U):
            j = np.clip(np.searchsorted(U, K), 0, len(U) - 1)
            for u, y, g in zip(K.tolist(), (tb[0] + 4 + 56 * o_[j]).tolist(), (U[j] == K).tolist()):
                if g:
                    need[u].append(int(y))
                    TP[u] = 1
    mis = np.array(sorted(u for u in need if u not in TP), "u8")
    if len(mis):
        hi = np.unique((mis >> np.uint64(32)).astype("u4"))
        lo = set(mis.tolist())
        for sh in range(4):
            v = np.frombuffer(b, "<u4", (n - sh) // 4, sh)
            p_ = np.zeros(len(v), bool)
            if len(hi) > 400:
                p_ = np.isin(v, hi)
            else:
                for g in hi:
                    p_ |= v == g
            for y in (np.nonzero(p_)[0] * 4 + sh - 4).tolist():
                if 0 <= y < n - 60:
                    u = struct.unpack_from("<Q", b, y)[0]
                    if u in lo:
                        need[u].append(y)
    out = []
    bad = 0
    for t, q, m in I:
        o = 57 if t == 44 else 73
        bb = struct.unpack_from("<10f", b, q + 12)
        e = []
        for z in (q + o, q + o + 8):
            r = None
            for y in need[struct.unpack_from("<Q", b, z)[0]]:
                if q <= y < q + 130:
                    continue
                v = struct.unpack_from("<3i4f", b, y + 8)
                px = [g / 256.0 for g in v[:3]]
                if (
                    bb[0] - 20 <= px[0] <= bb[5] + 20
                    and bb[2] - 20 <= px[2] <= bb[7] + 20
                    and abs(sum(g * g for g in v[3:]) - 1) < 0.05
                ):
                    r = (tuple(px), tuple(v[3:]))
                    break
            e.append(r)
        if None in e:
            bad += 1
        else:
            out.append((m, e[0][0], e[0][1], e[1][0], e[1][1], b[q + 52 : q + 57]))
    return out + [bad]


if __name__ == "__main__":
    t0 = time.time()
    sectors = pickle.load(open("sectors.pkl", "rb"))
    defs = pickle.load(open("all_defs.pkl", "rb"))
    barrier_names = {}
    for (t, k), (b, f) in defs.items():
        if t.startswith("curve_model"):
            n = (re.findall(r'(?:name|model_desc|path):\s*"(.*?)"', b) or [k])[0].lower()
            if re.search(
                r"barrier|fence|wall|railing|jersey|guard|gate|roadblock|block|concrete", n
            ) and not re.search(
                r"tree|shrub|hedge|decal|creeper|bush|vegetation|water|wharf|shore|river|curb|kerb|pavement|sidewalk|gutter|line|cable|pipe|snow|ground|dirt",
                n,
            ):
                barrier_names[encode_token(k)] = n
    toks = np.array(sorted(barrier_names), "u8")
    arrow_tokens = [encode_token(k) for t, k in pickle.load(open("limiters.pkl", "rb")) if t == 2] + [
        encode_token("dlc_guard%d" % k) for k in (1, 2, 3)
    ]
    # walls and fences placed as "building schemes"
    for (t, k), v in pickle.load(open("object_defs.pkl", "rb")).items():
        n = (v[1] or k).lower()
        if (
            t == 2
            and encode_token(k) not in arrow_tokens
            and re.search(r"barrier|fence|wall|railing|jersey|guard|roadblock|concrete|gate", n)
            and not re.search(
                r"tree|shrub|hedge|bush|decal|foliage|forest|water|wharf|curb|kerb|pavement|sidewalk|gutter|line|cable|pipe|snow|ground|dirt|crop|vine|\bfar\b|farlod|slab|stripe|light|lamp",
                n,
            )
        ):
            barrier_names[encode_token(k)] = n
    schemes = np.array(
        sorted(set(arrow_tokens) | {m for m in barrier_names if m not in set(toks.tolist())}), "u8"
    )
    fs = [
        (f, v[1], toks, schemes)
        for f, v in sectors.items()
        if f.endswith((".aux", ".base")) and len(v[1]) > 200
    ]
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        results = list(ex.map(scan_sector, fs, chunksize=8))
    out = [x for r in results for x in r if not isinstance(x, int)]
    print(
        "curves",
        len(out),
        "without nodes",
        sum(x for r in results for x in r if isinstance(x, int)),
        "types",
        len(barrier_names),
        round(time.time() - t0),
        "s",
    )
    w = [x for x in out if x[0] in arrow_tokens]
    print("arrow walls", len(w))
    pickle.dump((barrier_names, [x for x in out if x[0] not in arrow_tokens], w), open("barriers.pkl", "wb"))
