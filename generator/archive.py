"""reader for HashFS (.scs) archives, versions 1 and 2"""

import glob
import os
import struct
import zlib

MASK64 = (1 << 64) - 1
k0 = 0xC3A5C85C97CB3127
k1 = 0xB492B66FBE98F273
k2 = 0x9AE16A3B2F90404F
k3 = 0xC949D7C7509E6557


def read_u64(s, i):
    """little-endian unsigned 64-bit number"""
    return struct.unpack_from("<Q", s, i)[0]


def read_u32(s, i):
    """little-endian unsigned 32-bit number"""
    return struct.unpack_from("<I", s, i)[0]


def rotate_right(v, s):
    """64-bit rotation"""
    return v if s == 0 else ((v >> s) | (v << (64 - s))) & MASK64


def shift_mix(v):
    """mixing step of CityHash"""
    return v ^ (v >> 47)


def hash_16(u, v):
    """hash of two 64-bit numbers"""
    k = 0x9DDFEA08EB382D69
    a = ((u ^ v) * k) & MASK64
    a ^= a >> 47
    b = ((v ^ a) * k) & MASK64
    b ^= b >> 47
    return (b * k) & MASK64


def hash_len_0_to_16(s):
    n = len(s)
    if n > 8:
        a = read_u64(s, 0)
        b = read_u64(s, n - 8)
        return hash_16(a, rotate_right((b + n) & MASK64, n)) ^ b
    if n >= 4:
        return hash_16((n + (read_u32(s, 0) << 3)) & MASK64, read_u32(s, n - 4))
    if n > 0:
        y = s[0] + (s[n >> 1] << 8)
        z = n + (s[n - 1] << 2)
        return (shift_mix(((y * k2) & MASK64) ^ ((z * k3) & MASK64)) * k2) & MASK64
    return k2


def hash_len_17_to_32(s):
    n = len(s)
    a = read_u64(s, 0) * k1 & MASK64
    b = read_u64(s, 8)
    c = read_u64(s, n - 8) * k2 & MASK64
    d = read_u64(s, n - 16) * k0 & MASK64
    return hash_16(
        (rotate_right((a - b) & MASK64, 43) + rotate_right(c, 30) + d) & MASK64,
        (a + rotate_right(b ^ k3, 20) - c + n) & MASK64,
    )


def weak_hash_32(w, x, y, z, a, b):
    """56-byte weak hash from precomputed words"""
    a = (a + w) & MASK64
    b = rotate_right((b + a + z) & MASK64, 21)
    c = a
    a = (a + x + y) & MASK64
    b = (b + rotate_right(a, 44)) & MASK64
    return (a + z) & MASK64, (b + c) & MASK64


def weak_hash_at(s, i, a, b):
    """the same, reading the words from s at i"""
    return weak_hash_32(read_u64(s, i), read_u64(s, i + 8), read_u64(s, i + 16), read_u64(s, i + 24), a, b)


def hash_len_33_to_64(s):
    n = len(s)
    z = read_u64(s, 24)
    a = (read_u64(s, 0) + (n + read_u64(s, n - 16)) * k0) & MASK64
    b = rotate_right((a + z) & MASK64, 52)
    c = rotate_right(a, 37)
    a = (a + read_u64(s, 8)) & MASK64
    c = (c + rotate_right(a, 7)) & MASK64
    a = (a + read_u64(s, 16)) & MASK64
    vf = (a + z) & MASK64
    vs = (b + rotate_right(a, 31) + c) & MASK64
    a = (read_u64(s, 16) + read_u64(s, n - 32)) & MASK64
    z = read_u64(s, n - 8)
    b = rotate_right((a + z) & MASK64, 52)
    c = rotate_right(a, 37)
    a = (a + read_u64(s, n - 24)) & MASK64
    c = (c + rotate_right(a, 7)) & MASK64
    a = (a + read_u64(s, n - 16)) & MASK64
    wf = (a + z) & MASK64
    ws = (b + rotate_right(a, 31) + c) & MASK64
    r = shift_mix(((vf + ws) * k2 + (wf + vs) * k0) & MASK64)
    return shift_mix((r * k0 + vs) & MASK64) * k2 & MASK64


def city_hash_64(s):
    """CityHash64 as used by HashFS for file paths"""
    if isinstance(s, str):
        s = s.encode()
    n = len(s)
    if n <= 16:
        return hash_len_0_to_16(s)
    if n <= 32:
        return hash_len_17_to_32(s)
    if n <= 64:
        return hash_len_33_to_64(s)
    x = read_u64(s, n - 40)
    y = (read_u64(s, n - 16) + read_u64(s, n - 56)) & MASK64
    z = hash_16((read_u64(s, n - 48) + n) & MASK64, read_u64(s, n - 24))
    v = weak_hash_at(s, n - 64, n, z)
    w = weak_hash_at(s, n - 32, (y + k1) & MASK64, x)
    x = (x * k1 + read_u64(s, 0)) & MASK64
    L = (n - 1) & ~63
    i = 0
    while 1:
        x = rotate_right((x + y + v[0] + read_u64(s, i + 8)) & MASK64, 37) * k1 & MASK64
        y = rotate_right((y + v[1] + read_u64(s, i + 48)) & MASK64, 42) * k1 & MASK64
        x ^= w[1]
        y = (y + v[0] + read_u64(s, i + 40)) & MASK64
        z = rotate_right((z + w[0]) & MASK64, 33) * k1 & MASK64
        v = weak_hash_at(s, i, v[1] * k1 & MASK64, (x + w[0]) & MASK64)
        w = weak_hash_at(s, i + 32, (z + w[1]) & MASK64, (y + read_u64(s, i + 16)) & MASK64)
        z, x = x, z
        i += 64
        L -= 64
        if L == 0:
            break
    return hash_16((hash_16(v[0], w[0]) + shift_mix(y) * k1 + z) & MASK64, (hash_16(v[1], w[1]) + x) & MASK64)


class Archive:
    def __init__(self, p):
        self.p = p
        self.f = open(p, "rb")
        h = self.f.read(64)
        assert h[:4] == b"SCS#", h[:4]
        self.ver, self.salt = struct.unpack_from("<HH", h, 4)
        self.e = {}
        if self.ver == 2:
            n, el, mc, ml = struct.unpack_from("<IIII", h, 12)
            es, ms = struct.unpack_from("<QQ", h, 28)
            self.f.seek(es)
            E = zlib.decompress(self.f.read(el))
            self.f.seek(ms)
            self.m = zlib.decompress(self.f.read(ml))
            for i in range(n):
                a, b, c, d = struct.unpack_from("<QIHH", E, i * 16)
                self.e[a] = (b, c, d)
        else:
            n, st = struct.unpack_from("<II", h, 12)
            self.f.seek(st)
            E = self.f.read(n * 32)
            for i in range(n):
                a, o, fl, crc, sz, cs = struct.unpack_from("<QQIIII", E, i * 32)
                self.e[a] = (o, fl, sz, cs)

    def key(self, p):
        """hash of a path, including the salt of this archive"""
        p = p.strip("/")
        return city_hash_64((str(self.salt) if self.salt else "") + p)

    def has(self, p):
        """does the archive contain this path?"""
        return self.key(p) in self.e

    def chunks(self, k):
        """metadata entries (type, offset) of a file, version 2 only"""
        b, c, d = self.e[k]
        r = []
        for i in range(c):
            v = struct.unpack_from("<I", self.m, (b + i) * 4)[0]
            r.append((v >> 24, v & 0xFFFFFF))
        return r

    def raw(self, k):
        """decompressed contents of an entry"""
        if self.ver == 1:
            o, fl, sz, cs = self.e[k]
            self.f.seek(o)
            x = self.f.read(cs)
            return zlib.decompress(x) if fl & 2 else x
        for t, i in self.chunks(k):
            if t in (128, 129):
                a, b, u, o = struct.unpack_from("<IIII", self.m, i * 4)
                comp = a >> 28
                cs = a & 0xFFFFFFF
                self.f.seek(o * 16)
                x = self.f.read(cs)
                if comp == 0:
                    return x
                if comp == 1:
                    return zlib.decompress(x)
                if comp == 2:
                    return zlib.decompress(x, -15)
                if comp == 4:
                    from compression import zstd

                    return zstd.decompress(x)
                raise Exception("comp %d" % comp)
        raise Exception("chunks %s" % self.chunks(k))

    def read(self, p):
        """contents of a file"""
        return self.raw(self.key(p))

    def ls(self, p):
        """(folders, files) in a folder, or None"""
        k = self.key(p)
        if k not in self.e:
            return None
        x = self.raw(k)
        if self.ver == 1:
            r = x.decode().split("\n")
            return [q[1:] for q in r if q[:1] == "*"], [q for q in r if q and q[0] != "*"]
        n = struct.unpack_from("<I", x)[0]
        L = x[4 : 4 + n]
        o = 4 + n
        D = []
        F = []
        for l in L:
            s = x[o : o + l].decode()
            o += l
            (D if s[:1] == "/" else F).append(s.lstrip("/"))
        return D, F

    def walk(self, p=""):
        """paths of all files below a folder"""
        r = self.ls(p)
        if not r:
            return
        for f in r[1]:
            yield (p + "/" + f).strip("/")
        for d in r[0]:
            yield from self.walk((p + "/" + d).strip("/"))


GAME_DIR = os.environ.get("ROADY_GAME", "").replace("\\", "/").rstrip("/") + "/"  # set by generate.py


def all_archives():
    """every readable archive in the game folder"""
    r = []
    for p in sorted(glob.glob(GAME_DIR + "*.scs")):
        try:
            r.append(Archive(p))
        except Exception as e:
            print("ERR", p, repr(e))
    return r
