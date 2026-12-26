"""definitions of models, building schemes and curves -> object_defs.pkl, limiters.pkl (arrow
walls), all_defs.pkl
"""

import glob
import pickle
import re

object_defs = {}
for ty, unit, pat in (
    (5, "model_def", "model."),
    (2, "building_scheme", "bld_scheme."),
    (44, "curve_model", "curve_model."),
):
    fs = [
        f
        for f in sorted(glob.glob("def/*/def/world/*.s?i"))
        if re.search({5: r"[\\/]model\.", 2: "building_scheme", 44: "curve_model"}[ty], f)
    ]
    n = 0
    for f in fs:
        t = re.sub(r"#.*", "", open(f, encoding="utf8", errors="replace").read())
        for m in re.finditer(r"^\s*(\w+)\s*:\s*(\w+)\.([a-z0-9_]+)\s*\{(.*?)^\s*\}", t, re.S | re.M):

            def g(k):
                return (re.findall(k + r':\s*"([^"]*)"', m[4]) or [""])[0]

            if ty == 5 and m[1] != "model_def":
                continue
            object_defs[ty, m[3]] = (
                m[1],
                g("name") or g("model_desc") or g("model_path"),
                g("category"),
                re.findall(r'(\w*(?:coll|desc)\w*):\s*"?([^"\n]*)', m[4])[:5],
            )
            n += 1
    print(ty, len(fs), n)
pickle.dump(object_defs, open("object_defs.pkl", "wb"))
limiters = set()
for f in sorted(
    glob.glob("def/*/def/world/building_scheme*.s?i")
    + glob.glob("def/*/def/world/curve_model*.s?i")
    + glob.glob("def/def.scs/def/world/model*.sii")
):
    t = re.sub(r"#.*", "", open(f, encoding="utf8", errors="replace").read())
    for m in re.finditer(r"^\s*(\w+)\s*:\s*(\w+)\.([a-z0-9_]+)\s*\{(.*?)^\s*\}", t, re.S | re.M):
        if re.search(r"player_limiter:\s*true", m[4]):
            limiters.add((44 if "curve" in m[1] else 2 if "building" in m[1] else 5, m[3]))
print("limiters", limiters)
pickle.dump(limiters, open("limiters.pkl", "wb"))
all_defs = {}
for f in sorted(glob.glob("def/*/def/world/*.s?i")):
    t = re.sub(r"#.*", "", open(f, encoding="utf8", errors="replace").read())
    for m in re.finditer(r"(\w+)\s*:\s*([\w]+)\.([a-z0-9_]+)\s*\{(.*?)\}", t, re.S):
        all_defs[m[1], m[3]] = (m[4], f)
print("definitions", len(all_defs))
pickle.dump(all_defs, open("all_defs.pkl", "wb"))
