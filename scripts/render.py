#!/usr/bin/env python3
"""Build every sign into a directory as <code>.3mf, several at a time.

Options after the directory pass to OpenSCAD, such as -D width=50. Run
scripts/flatten.py first, as just does.
Usage: scripts/render.py out [openscad options ...]
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def render(directory, options=()):
    """Build every sign in source/ into directory; return the 3MF paths."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    codes = sorted(svg.stem for svg in (ROOT / "source").glob("*.svg"))

    def one(code):
        target = directory / f"{code}.3mf"
        result = subprocess.run(["openscad", "--quiet", "--hardwarnings", "--enable=lazy-union", "-D", f'code="{code}"',
                                 *options, "-o", str(target), str(ROOT / "sign.scad")], capture_output=True, text=True)
        return code, result

    with ThreadPoolExecutor(os.cpu_count()) as pool:
        results = list(pool.map(one, codes))
    failed = [(code, r) for code, r in results if r.returncode]
    for code, result in failed:
        print(f"{code}: openscad exited {result.returncode}\n{result.stderr}", file=sys.stderr)
    if failed:
        sys.exit(f"{len(failed)} of {len(codes)} signs failed to build")
    return [directory / f"{code}.3mf" for code in codes]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    paths = render(sys.argv[1], sys.argv[2:])
    print(f"{len(paths)} signs built into {sys.argv[1]}")
