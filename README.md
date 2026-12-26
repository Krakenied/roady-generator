# Roady generator

Builds **Roady**, a map mod for Euro Truck Simulator 2, from your own copy of the game.
Roady marks unusual road surfaces and hidden roads on the world map (M).

| Border | Meaning |
|---|---|
| cyan | gravel |
| pink | dirt, sand, mud |
| green | cobblestone |
| white | concrete slabs |
| blue | damaged asphalt |
| red | a road the game does not draw, but which can be entered; the thin line in the middle shows its surface |

The middle of a road stays free, so visited and unvisited roads still look different.

**This repository contains no game files.** The generator reads them from your installation and never changes them.

## Requirements

- Euro Truck Simulator 2 **1.62** with **all map DLCs**: Going East!, Scandinavia, Vive la France!, Italia, Beyond the Baltic Sea, Road to the Black Sea, Iberia, West Balkans, Greece, Nordic Horizons, Iceland
- Python 3.10 or newer (tested with 3.14 on Windows 11)
- about 4 GB of free disk space and plenty of memory: each process of the longest step loads several GB

## Usage

```
pip install -r requirements.txt
python generate.py "C:/Program Files (x86)/Steam/steamapps/common/Euro Truck Simulator 2"
```

The whole run took 11 minutes on a 12-thread PC. The result is `Roady.scs`. Copy it to `Documents/Euro Truck Simulator 2/mod` and enable it in the mod manager.

| Option | Meaning |
|---|---|
| `--full-screen-map` | fit the map window of the Full Screen Map mod; place Roady above it |
| `--out FILE` | where to write the mod |
| `--work FOLDER` | where to keep intermediate data (default: `work`) |
| `--jobs N` | parallel processes of the longest step (default 4); use less if you run out of memory |
| `--author`, `--version` | texts shown in the mod manager |
| `--start STEP` | resume from a step, for example `--start visible_marks` |

## How it works

1. **Read the game:** archives, map sectors, roads, junctions and their models.
2. **Find surfaces:** from road looks and materials; on junctions, from the geometry under each lane.
3. **Find obstacles:** arrow walls, fences, gates, toll bars, buildings and blocks, at their real size and rotation. Object types that keep blocking ordinary roads are measured unreliably and ignored (`calibrate.py`).
4. **Find hidden roads that can be entered:** a search from the visible network. Any manoeuvre is allowed, including driving the wrong way and reversing.
5. **Build:** marks are added to the map sectors as map areas and signs, together with the legend. `verify.py` then checks that nothing else in the sectors changed.

## Code

`generate.py` runs the scripts in `generator/` one after another, in the order of `STEPS`. Each step reads and writes `.pkl` files in the work folder, and its first line says which. Files that are not steps are shared helpers.

- Coordinates are in metres. `x` and `z` are horizontal, `y` is the height.
- `roads` is a list of `Road` records (`records.py`). `node_table` maps a node uid to `(sector, x, y, z, rotation..., item before, item after, flags)`, with positions in 1/256 m.
- `junctions` is a list of `(sector, offset, node uids)`.
- A mark is `(surface letter, DLC condition, points, half width, kind, directions)`. Letters: G gravel, D dirt, C cobblestone, B concrete, W damaged asphalt, H hidden.

## Contributing

Format and check the code before you open a pull request:

```
pip install -r requirements-dev.txt
python -m ruff check --fix .
python -m black .
```

Black takes care of the layout, Ruff sorts imports and finds unused or undefined names. Both read their settings from `pyproject.toml`. If you change how something is calculated, run the whole generator too; its last step checks the finished package.

## Limitations

- Not compatible with ProMods, RusMap and other mods that change the map.
- Another game version may need changes, because the sector format is read directly.
- Hidden roads are found by analysing data, so single mistakes are possible. Entrances checked by hand are listed in `CLOSED` in `generator/reachable.py`.

## Sharing the result

The built `Roady.scs` contains map sectors modified from the game and its paid DLCs. Do not commit it to this repository; `.gitignore` already excludes it. Check the rules of SCS Software before you publish it anywhere.

## License

The generator is licensed under [MITNC-1.1](LICENSE) (MIT + No Capture License, `LicenseRef-MITNC-1.1`). It is source-available, not an OSI-approved open source license. "NC" means No Capture, not NonCommercial.

It covers only the code in this repository, not the game data or the mod built from it. The port of CityHash keeps its own MIT license, see [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).

This is an unofficial fan project, not affiliated with SCS Software.
