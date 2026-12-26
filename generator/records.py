"""records shared by the steps"""

import struct
from typing import NamedTuple


class Road(NamedTuple):
    """one road item of a map sector"""

    sector: str  # file name
    offset: int  # position in the file
    uid: int
    flags: str  # 9 bytes, hexadecimal
    tokens: list  # road look, then other names stored next to it
    materials: list  # looks of the right and left template, road material
    start: int  # node uid
    end: int
    length: float  # metres

    @property
    def flag_bytes(self):
        return bytes.fromhex(self.flags)

    @property
    def look(self):
        return self.tokens[0]

    @property
    def nodes(self):
        return self.start, self.end


def origin_index(sector, offset, node_count):
    """which exit of the junction model belongs to the first node of a junction item"""
    o = 77 + 8 * struct.unpack_from("<I", sector, offset + 73)[0]
    o += 4 + 8 * node_count
    o += 4 + 8 * struct.unpack_from("<I", sector, offset + o)[0] + 8
    return struct.unpack_from("<H", sector, offset + o)[0]
