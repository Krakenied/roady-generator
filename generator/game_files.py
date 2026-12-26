"""files of the base game and the map DLCs, materials and model looks"""

import functools
import os
import re
import struct

from archive import GAME_DIR, Archive
from tokens import decode_token

ARCHIVES = ["base", "base_share", "base_map"] + [
    "dlc_" + x for x in "balkan_e balkan_w balt east fr greece iberia iceland it north polar".split()
]
archives = [Archive(GAME_DIR + n + ".scs") for n in ARCHIVES]


@functools.lru_cache(None)
def read_file(p):
    """file contents; a DLC overrides the base game"""
    k = None
    for a in archives[::-1]:
        k = a.key(p)
        if k in a.e:
            return a.raw(k)


@functools.lru_cache(None)
def material(p):
    """(substance, effect, first texture) of a .mat file"""
    b = read_file(p)
    if b is None:
        return ("MISSING", "", "")
    t = b.decode("utf8", "replace")
    s = re.search(r'substance\s*:\s*"?([^"\s]+)', t)
    e = re.search(r'effect\s*:\s*"([^"]+)', t)
    x = re.findall(r'source\s*:\s*"([^"]+)', t)
    return (s[1] if s else "-", e[1] if e else "?", x[0] if x else "")


@functools.lru_cache(None)
def model_looks(p):
    """look name -> materials of a .pmd file"""
    b = read_file(p)
    if b is None:
        return None
    h = struct.unpack_from("<16I", b)
    nm, nl = h[1], h[2]
    looks = [decode_token(q) for q in struct.unpack_from("<%dQ" % nl, b, h[9])]
    of = struct.unpack_from("<%dI" % (nm * nl), b, h[14])

    def s(o):
        return b[o : b.index(b"\0", o)].decode()

    base = os.path.dirname(p)
    ms = [(m if m[:1] == "/" else base + "/" + m) for m in map(s, of)]
    return {l: ms[i * nm : (i + 1) * nm] for i, l in enumerate(looks)}
