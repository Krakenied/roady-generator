# Instructions for coding agents

Roady generator builds a map mod for Euro Truck Simulator 2 from the user's own game files. Read `README.md` first: it covers usage, the code layout and the data formats.

## Never commit game data

- No files extracted from the game and nothing built from them: archives, map sectors, `.sii` files, textures, `.pkl` files, `Roady.scs`. Do not weaken `.gitignore` or use `git add -f` to get around it.
- Do not paste contents of game files into code, tests, issues or pull requests. Names and tokens the code has to match are fine.
- No local paths, user names or e-mail addresses in the code or documentation.
- The game folder is read-only. Write only to the work folder and the output file.

## Checks

```
pip install -r requirements.txt -r requirements-dev.txt
python -m ruff check --fix .
python -m black .
```

There is no test suite. A full run is the test, and it needs the game (1.62) with all map DLCs:

```
python generate.py "<game folder>" --work work --out work/Roady.scs
```

- It takes about 11 minutes and several GB of memory per job. Use `--start STEP` to rerun only the changed step and everything after it.
- The last step, `verify`, must print `OK`.
- A refactoring must not change the result: build before and after, then compare the contents of both packages file by file.
- If you cannot run it because the game is missing, say so. Do not claim the change was tested.

## Code

- `generate.py` runs the scripts in `generator/` in the order of `STEPS`, each as a separate process in the work folder. They exchange data only through files there. When you add or rename a step, update `STEPS`.
- The first line of each step says what it writes. Keep it up to date.
- Several modules load large data when imported. Do not import `network`, or anything that imports it, at the top of a script that starts worker processes: every worker would load it again.
- `calibrate.py` must set `ROADY_CALIBRATE` before its other imports.
- Binary offsets were worked out from the 1.62 files. Do not change them by guessing; check against real sectors.
- Use explicit imports, descriptive names and short docstrings. Write code, comments and documentation in English.

## Behaviour to preserve

- Red marks are only for roads the game does not draw and a truck can physically enter. Any manoeuvre counts, including driving the wrong way and reversing. Dead ends count too.
- Roads closed on every side must not be marked. Arrow walls, walls, fences, gates, toll bars and blocks all close a road.
- The middle of a road stays free, so visited and unvisited roads still look different.
- Every DLC whose sectors are changed must be listed in the mod's `dlc_dependencies`.

## License

The code is under MITNC-1.1 (see `LICENSE`). Keep the notices in `LICENSE` and `THIRD_PARTY_NOTICES.txt`, and add a notice when you include third-party code.
