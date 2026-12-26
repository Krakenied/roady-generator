"""surface category of a material"""

import os
import re


# categories: G gravel, D dirt/mud/sand/field, C cobble/paving, B concrete slabs, W broken
# asphalt, A plain, None = transparent/ignored
def surface_category(sub, tex):
    """letter of the surface, X for verges, None when unknown or not a surface"""
    t = os.path.basename(tex).replace(".tobj", "").replace("_difspec", "").lower()
    if (
        t.startswith("decal")
        or re.search(
            r"_decal|decal_|line|crack_|cracks_01_difopa|difopa|overlay|stripe|chevron|white01|placeholder|softdecal|typo|leaves",
            t,
        )
        and not t.startswith("artificial")
    ):
        return None
    if t == "":
        return None
    if t in (
        "dirt_def_dk",
        "dirt_def_swe",
        "dirt_gray_dk",
        "dirt_light_gray",
        "dirt_new_sc",
        "dirt_bus_01",
        "dirt_bus_02",
    ):
        return "A"
    if re.search(
        r"cobble|block_pavement|starblock|hexagonal_pavement|herringbone|crossshape|roundabout_tile|old_city_road|ground_blocks|^pavement$|artificial_tiles",
        t,
    ):
        return "C"
    if re.search(
        r"concrete_panels|plates_full|asphalt2_plates|concrete_slab|artificial_concrete|concrete_mixed|parklot_con2|^tiles_(new|rough)|^asphalt3$|y_ground_path[45]",
        t,
    ):
        return "B"
    if t in ("asphalt_old", "4_blke"):
        return "W"
    if (
        re.search(r"gravel|pebble|rock_flat|^dirt_3_(blkw|ger|blke|ibe)$|small_stones|stones_", t)
        and "grass" not in t
    ):
        return "G"
    if re.search(r"^dirt|mud|sand|soil|ground_|^ground|village|field|dirtroad|rocky_(dirt|land)", t):
        return "D"
    if sub == "gravel":
        return "G"
    if sub in ("dirt", "grass", "soft") and re.search("grass|groundplants|hay|forest", t):
        return "X"  # verge
    if sub == "dirt":
        return "A" if "asphalt" in t else "D"
    if sub in ("road", "road_dirt", "road_coarse", "concrete"):
        return "A"
    if re.search("grass|ter_|groundplants", t):
        return "X"
    return "A" if re.search("asphalt|asp_", t) else None
