"""Builds the Roady mod from the player's own copy of Euro Truck Simulator 2.

    python generate.py "C:/Program Files (x86)/Steam/steamapps/common/Euro Truck Simulator 2"

Nothing is downloaded and no game file is modified: archives are only read, everything is written to the work folder.
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = [
    # read the game
    "extract_defs",
    "extract_sectors",
    "read_roads",
    "read_junctions",
    "read_nodes",
    "junction_looks",
    "junction_surfaces",
    "read_map_areas",
    # find obstacles
    "read_object_defs",
    "find_objects",
    "find_guard_walls",
    "find_barriers",
    "model_sizes",
    "model_positions",
    "calibrate",
    "check_yards",
    # which hidden roads can be entered
    "passages",
    "reachable",
    # marks and the package
    "visible_marks",
    "hidden_marks",
    "drop_drawn_marks",
    "build",
    "verify",
]
NEEDED = ["base.scs", "base_map.scs", "base_share.scs", "core.scs", "def.scs"] + [
    "dlc_%s.scs" % x for x in "balkan_e balkan_w balt east fr greece iberia iceland it north polar".split()
]


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("game", type=Path, help="folder with base.scs and the DLC archives")
    parser.add_argument("--out", type=Path, default=Path("Roady.scs"), help="result (default: Roady.scs)")
    parser.add_argument(
        "--work", type=Path, default=HERE / "work", help="folder for intermediate data, about 4 GB"
    )
    parser.add_argument(
        "--full-screen-map", action="store_true", help="fit the map window of the Full Screen Map mod"
    )
    parser.add_argument("--author", default="Krakenied")
    parser.add_argument("--version", default="1.1", help="version shown in the mod manager")
    parser.add_argument(
        "--jobs",
        type=int,
        default=4,
        help="parallel processes of the longest step, each needs several GB of memory (default: 4)",
    )
    parser.add_argument("--start", choices=STEPS, default=STEPS[0], help="resume from this step")
    options = parser.parse_args()
    missing = [n for n in NEEDED if not (options.game / n).is_file()]
    if missing:
        parser.error("not found in %s: %s" % (options.game, ", ".join(missing)))
    if options.jobs < 1:
        parser.error("--jobs must be at least 1")
    options.work.mkdir(parents=True, exist_ok=True)
    out = options.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "ROADY_GAME": str(options.game.resolve()), "PYTHONUTF8": "1"}
    env.pop("ROADY_CALIBRATE", None)
    t0 = time.time()

    def start(step, *a):
        return subprocess.Popen(
            [sys.executable, "-u", str(HERE / "generator" / (step + ".py")), *map(str, a)],
            cwd=options.work,
            env=env,
        )

    for k, step in enumerate(STEPS[STEPS.index(options.start) :], STEPS.index(options.start) + 1):
        print("\n[%d/%d] %s  (%d s)" % (k, len(STEPS), step, time.time() - t0), flush=True)
        if step == "passages":
            for f in options.work.glob("edges_*.pkl"):
                f.unlink()
            processes = [start(step, j, options.jobs) for j in range(options.jobs)]
        elif step == "build":
            processes = [
                start(
                    step,
                    out,
                    "--author",
                    options.author,
                    "--version",
                    options.version,
                    *(["--full-screen-map"] if options.full_screen_map else [])
                )
            ]
        elif step == "verify":
            processes = [start(step, out)]
        else:
            processes = [start(step)]
        if any([p.wait() for p in processes]):
            sys.exit("step %s failed; after fixing the cause resume with --start %s" % (step, step))
    print("\nDone in %d min: %s" % ((time.time() - t0) / 60, out))


if __name__ == "__main__":
    main()
