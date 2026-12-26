"""64-bit tokens used by the game: up to 12 characters, base 38"""

CH = "\0" + "0123456789abcdefghijklmnopqrstuvwxyz_"


def decode_token(v):
    """number -> text"""
    s = ""
    while v:
        v, r = divmod(v, 38)
        s += CH[r] if r else "?"
    return s


def encode_token(s):
    """text -> number"""
    v = 0
    for c in reversed(s):
        v = v * 38 + CH.index(c)
    return v
