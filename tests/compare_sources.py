#!/usr/bin/env python3
"""Check each built sign's colours against an Inkscape render of its source.

For every raised colour of a sign's scheme, its share of the plate in the 3MF
is compared with its share of the source rendered by Inkscape, each pixel
mapped to the nearest palette colour by ImageMagick. A shape lost or added in
flattening moves a share far more than the edges of a render do.

Usage: compare_sources.py --all                build every sign into a temporary directory and compare it
       compare_sources.py out/W001.3mf ...  (built with sign.scad's defaults)
"""
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check_3mf import PLATE, RAISED, SCAD, SCHEMES, meshes, render

ROOT = Path(__file__).resolve().parent.parent
PALETTE = dict(json.loads(re.search(r"^palette = (.*);$", SCAD, re.M)[1]))
PAGE = "#FF00FF"  # not a sign colour, so the page drops out
# Pixels on an edge blend two colours, and some map to a third; at this width
# the widest gap across the 332 signs is 0.006 of the plate, W041's black.
WIDTH = 1200
TOLERANCE = 0.02


def source_shares(code, palette_png, tmp):
    png = Path(tmp) / f"{code}.png"
    subprocess.run(["inkscape", str(ROOT / "source" / f"{code}.svg"), "--export-type=png", f"--export-width={WIDTH}",
                    f"--export-background={PAGE}", f"--export-filename={png}"], check=True, capture_output=True)
    histogram = subprocess.run(["magick", str(png), "-alpha", "off", "+dither", "-remap", str(palette_png),
                                "-format", "%c", "histogram:info:-"], check=True, capture_output=True, text=True).stdout
    counts = {}
    for line in histogram.splitlines():
        count, rest = line.split(":", 1)
        counts[re.search(r"#[0-9A-F]{6}", rest)[0]] = int(count)
    counts.pop(PAGE, None)
    total = sum(counts.values())
    return {name: counts.get(hex.upper(), 0) / total for name, hex in PALETTE.items()}


def problems(path, palette_png, tmp):
    code = Path(path).stem
    raised = SCHEMES[code[0]][2]
    parts = [volume for _, volume in meshes(path)]
    plate = parts[0] / PLATE
    # Part k holds colour k and every colour above it.
    layers = [volume / RAISED / plate for volume in parts[1:]] + [0]
    source = source_shares(code, palette_png, tmp)
    found = []
    for k, name in enumerate(raised):
        ours = layers[k] - layers[k + 1]
        if abs(ours - source[name]) > TOLERANCE:
            found.append(f"{name} covers {ours:.3f} of the plate, {source[name]:.3f} in the source")
    return found


def main():
    paths = sys.argv[1:]
    with tempfile.TemporaryDirectory() as tmp:
        if paths == ["--all"]:
            paths = render(Path(tmp) / "signs")
        palette_png = Path(tmp) / "palette.png"
        swatches = [f"xc:{hex}" for hex in list(PALETTE.values()) + [PAGE]]
        subprocess.run(["magick", "-size", "1x1", *swatches, "+append", str(palette_png)], check=True)
        with ThreadPoolExecutor() as pool:
            results = list(pool.map(lambda p: (p, problems(p, palette_png, tmp)), paths))
    failed = 0
    for path, found in results:
        for problem in found:
            print(f"{path}: {problem}")
            failed += 1
    print(f"{len(paths)} signs compared with their sources")
    sys.exit(1 if failed or not paths else 0)


if __name__ == "__main__":
    main()
