"""map legend: texts and the map window of the game with the legend added"""

import re

from archive import GAME_DIR, Archive
from icons import COLOURS, NAMES

KEYS = ["title", "gravel", "dirt", "cobble", "concrete", "damaged", "hidden"]
POLISH = [
    "Nawierzchnia dróg",
    "szutrowa",
    "gruntowa / piasek / błoto",
    "kostka / bruk",
    "płyty betonowe",
    "zniszczony asfalt",
    "ukryta, środek = nawierzchnia",
]
TRANSLATIONS = {
    "en": [
        "Road surface",
        "gravel",
        "dirt / sand / mud",
        "cobblestone",
        "concrete slabs",
        "damaged asphalt",
        "hidden, centre = surface",
    ],
    "pl_pl": POLISH,
    "de_de": [
        "Straßenbelag",
        "Schotter",
        "Erde / Sand / Schlamm",
        "Kopfsteinpflaster",
        "Betonplatten",
        "beschädigter Asphalt",
        "versteckt, Mitte = Belag",
    ],
    "fr_fr": [
        "Revêtement",
        "gravier",
        "terre / sable / boue",
        "pavés",
        "dalles de béton",
        "asphalte abîmé",
        "cachée, centre = revêtement",
    ],
    "es_es": [
        "Firme de la carretera",
        "grava",
        "tierra / arena / barro",
        "adoquines",
        "losas de hormigón",
        "asfalto dañado",
        "oculta, centro = firme",
    ],
    "it_it": [
        "Fondo stradale",
        "ghiaia",
        "terra / sabbia / fango",
        "ciottolato",
        "lastre di cemento",
        "asfalto rovinato",
        "nascosta, centro = fondo",
    ],
    "cs_cz": [
        "Povrch silnic",
        "štěrk",
        "hlína / písek / bláto",
        "dlažba",
        "betonové panely",
        "poškozený asfalt",
        "skrytá, střed = povrch",
    ],
}
LOCALES = "bg_bg ca_es cs_cz da_dk de_de el_gr en_gb en_us es_es es_la et_ee eu_es fi_fi fr_ca fr_fr gl_es hr_hr hu_hu it_it ja_jp ka_ge ko_kr lt_lt lv_lv mk_mk nl_nl no_no pl_pl pl_si pt_br pt_pt ro_ro ru_ru sk_sk sl_sl sr_sp sr_sr sv_se tr_tr uk_uk vi_vn zh_cn zh_tw".split()


def legend_texts(l):
    """legend texts of a language, English by default"""
    return (
        TRANSLATIONS.get(l)
        or {"fr_ca": TRANSLATIONS["fr_fr"], "es_la": TRANSLATIONS["es_es"], "pl_si": POLISH}.get(l)
        or TRANSLATIONS["en"]
    )


def game_window():
    """ui/world_map_map.sii from the game itself"""
    for n in ("core", "base", "base_share"):
        a = Archive(GAME_DIR + n + ".scs")
        if a.has("ui/world_map_map.sii"):
            return a.read("ui/world_map_map.sii").decode("utf-8-sig").replace("\r\n", "\n")
    raise SystemExit("ui/world_map_map.sii not found in the game archives")


def legend(full):
    """the map window with the legend added"""
    ROWS = [
        ("G", "gravel"),
        ("D", "dirt"),
        ("C", "cobble"),
        ("B", "concrete"),
        ("W", "damaged"),
        ("H", "hidden"),
    ]
    # Every row is built around one axis. The axes are multiples of 5 units, i.e. whole pixels
    # at 1080p (x1.2) and 1440p (x1.6),
    # and all bars are placed at +-the same distance, so rounding is identical above and below.
    X0, Y1, W = 4, 865, 232
    AX = [835 - 20 * i for i in range(6)]
    H = Y1 - 721
    els = [
        (
            "bg",
            "<img src=/material/ui/white.mat xscale=stretch yscale=stretch color=E0202020>",
            X0,
            Y1,
            W,
            H,
            5,
        ),
        (
            "ti",
            "<align vstyle=center><font face=/font/normal.font xscale=0.9 yscale=0.9><color value=FFFFFFFF>@@roady_title@@</color></font></align>",
            X0 + 7,
            Y1,
            W - 10,
            20,
            6,
        ),
    ]
    for i, ((c, t), y) in enumerate(zip(ROWS, AX)):
        col = "FF%02X%02X%02X" % COLOURS[c][::-1]

        def bar(n, cl, lo, hi):
            return els.append(
                (
                    n,
                    "<img src=/material/ui/white.mat xscale=stretch yscale=stretch color=%s>" % cl,
                    X0 + 7,
                    y + hi,
                    24,
                    hi - lo,
                    6,
                )
            )

        k = 3 if c == "H" else 2
        bar("b%d" % i, col, k, 6)
        bar("c%d" % i, col, -6, -k)
        if c != "H":
            bar("m%d" % i, "FF4CC6FF", -2, 2)
        else:
            bar("m%d" % i, "FF%02X%02X%02X" % COLOURS["G"][::-1], -1, 1)
        if c != "H":
            els.append(
                (
                    "i%d" % i,
                    "<img src=/material/ui/map/road/road_n_%s.mat width=28 height=28>" % NAMES[c],
                    X0 + 34,
                    y + 14,
                    28,
                    28,
                    7,
                )
            )
        els.append(
            (
                "t%d" % i,
                "<align vstyle=center><font face=/font/normal.font xscale=0.8 yscale=0.8><color value=FFFFFFFF>@@roady_%s@@</color></font></align>"
                % t,
                X0 + 66,
                y + 10,
                W - 68,
                20,
                6,
            )
        )
    wm = game_window()
    if full:  # same window size as the Full Screen Map mod
        wm, n = re.subn(
            r"(ui_world_map : .*?coords_r: )\d+(\n.*?coords_b: )\d+",
            r"\g<1>1600\g<2>0",
            wm,
            count=1,
            flags=re.S,
        )
        assert n == 1
    wm = wm.replace(
        " my_children: 1\n my_children[0]: _nameless.212a.e2e0\n",
        " my_children: %d\n my_children[0]: _nameless.212a.e2e0\n" % (1 + len(els))
        + "".join(" my_children[%d]: _nameless.naw.%s\n" % (i + 1, e[0]) for i, e in enumerate(els)),
    )
    assert "naw.bg" in wm
    body = "".join(
        'ui::text : _nameless.naw.%s {\n text: "%s"\n coords_l: %d\n coords_r: %d\n coords_t: %d\n coords_b: %d\n area_l: 1\n area_r: 0\n area_t: 0\n area_b: 1\n id: 0\n layer: %d\n tab: -1\n pointer: -1\n my_parent: _nameless.2115.bea0\n}\n\n'
        % (n, t, l, l + w, tp, tp - h, ly)
        for n, t, l, tp, w, h, ly in els
    )
    wm = wm.rstrip()
    assert wm[-1] == "}"
    return (wm[:-1] + body + "}\n").encode("utf8")
