#!/usr/bin/env python3
"""Check built signs: a plate and one part per raised colour, the stated size
and heights, the plate's shape, the colours cut out, and the volumes recorded
in volumes.tsv.

Usage: check_3mf.py --all                      build every sign into a temporary directory and check it
       check_3mf.py out/W001.3mf ...           (built with sign.scad's defaults)
       check_3mf.py --record out/W001.3mf ...  rewrite volumes.tsv from these
"""
import json
import re
import sys
import tempfile
import zipfile
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
import xml.etree.ElementTree as ET
from pathlib import Path

WIDTH, PLATE, RAISED = 100, 2, 0.6
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
# OpenSCAD draws an arc as segments, which fall up to about 0.015 mm short of
# its extreme, so a sign with rounded corners is that much under size.
TOLERANCE = 0.05
SCAD = (Path(__file__).parent.parent / "sign.scad").read_text(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from render import render
SCHEMES = {s[0]: s for s in json.loads(re.search(r"^schemes = (.*);$", SCAD, re.M)[1])}
# The share of its bounding box a category's plate fills: a rounded triangle a
# little over half, a circle pi/4, a square all of it. More means something
# outside the border widened the hull.
FILL = {"E": (0.99, 1.01), "F": (0.99, 1.01), "M": (0.77, 0.80), "P": (0.77, 0.80), "W": (0.52, 0.55)}
RECORDED = Path(__file__).with_name("volumes.tsv")
# A build may differ from the record by this fraction of a part's volume, room
# for other OpenSCAD versions. A lost or stray mark moves it more.
VOLUME_TOLERANCE = 0.005


def meshes(path):
    """Yield (bounding box, volume) for each object in a 3MF."""
    model = ET.fromstring(zipfile.ZipFile(path).read("3D/3dmodel.model"))
    for mesh in model.iterfind(".//m:object/m:mesh", NS):
        vertices = [tuple(float(v.get(k)) for k in "xyz") for v in mesh.iterfind("m:vertices/m:vertex", NS)]
        volume = 0.0
        for t in mesh.iterfind("m:triangles/m:triangle", NS):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = (vertices[int(t.get(k))] for k in ("v1", "v2", "v3"))
            volume += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6
        box = [(min(c), max(c)) for c in zip(*vertices)]
        yield box, volume


def problems(path, recorded=None):
    """List what is wrong with one 3MF; with recorded=None, skip the record."""
    code = Path(path).stem
    _, _, raised, aspect = SCHEMES[code[0]]
    parts = list(meshes(path))
    if len(parts) != 1 + len(raised):
        return [f"{len(parts)} objects, expected the plate and {len(raised)} raised"]
    names = ["plate"] + raised
    (plate_box, plate_volume), (art_box, art_volume) = parts[0], parts[1]
    found = []
    (px0, px1), (py0, py1), _ = plate_box
    height = py1 - py0
    if abs(px1 - px0 - WIDTH) > TOLERANCE or (aspect and abs(height - WIDTH * aspect) > TOLERANCE):
        found.append(f"plate is {px1 - px0:.3f} x {height:.3f} mm, expected {WIDTH} wide" + (f" and {WIDTH * aspect} high" if aspect else ""))
    for k, (name, ((x0, x1), (y0, y1), (z0, z1))) in enumerate(zip(names, (box for box, _ in parts))):
        if k and (x0 < px0 - TOLERANCE or x1 > px1 + TOLERANCE or y0 < py0 - TOLERANCE or y1 > py1 + TOLERANCE):
            found.append(f"{name} spans x {x0:.3f} to {x1:.3f}, y {y0:.3f} to {y1:.3f}, outside the plate")
        z = (0, PLATE) if k == 0 else (PLATE + (k - 1) * RAISED, PLATE + k * RAISED)
        if abs(z0 - z[0]) > TOLERANCE or abs(z1 - z[1]) > TOLERANCE:
            found.append(f"{name} spans z {z0:.3f} to {z1:.3f}, expected {z[0]} to {z[1]}")
    if code[0] not in FILL:
        found.append(f"no expected plate shape for category {code[0]} in FILL")
    else:
        fill = (plate_volume / PLATE) / (WIDTH * height)
        low, high = FILL[code[0]]
        if not low < fill < high:
            found.append(f"plate fills {fill:.1%} of its bounding box, expected {low:.0%} to {high:.0%}")
    # The raised footprint against the plate's: near 1 means the plate's colour was not cut out.
    coverage = (art_volume / RAISED) / (plate_volume / PLATE)
    if not 0.05 < coverage < 0.9:
        found.append(f"raised colours cover {coverage:.0%} of the plate")
    # Against the record, which catches artwork clipped or added by flattening.
    if recorded is None:
        pass
    elif code not in recorded:
        found.append(f"no volumes recorded in {RECORDED.name}; check the sign, then --record")
    else:
        for name, (_, volume), expected in zip(names, parts, recorded[code]):
            if abs(volume - expected) > VOLUME_TOLERANCE * expected:
                found.append(f"{name} is {volume:.3f} mm3, recorded {expected:.3f}")
    return found


def read_record():
    recorded = {}
    for number, line in enumerate(RECORDED.read_text().splitlines(), 1):
        code, *volumes = line.split("\t")
        if code[:1] not in SCHEMES or len(volumes) != 1 + len(SCHEMES[code[0]][2]) or code in recorded:
            sys.exit(f"{RECORDED.name}:{number}: expected one row per sign: code, plate, each raised colour")
        recorded[code] = [float(v) for v in volumes]
    return recorded


def main():
    args = sys.argv[1:]
    if args[:1] == ["--record"]:
        # Adds or replaces the rows for the signs given, and only for sound builds.
        if not args[1:]:
            sys.exit("--record needs the 3MFs to record")
        recorded = read_record() if RECORDED.exists() else {}
        for path in args[1:]:
            found = problems(path)
            for problem in found:
                print(f"{path}: {problem}")
            if found:
                sys.exit(f"{RECORDED.name} not changed")
            recorded[Path(path).stem] = [volume for _, volume in meshes(path)]
        rows = ("\t".join([code] + [f"{v:.3f}" for v in volumes]) + "\n" for code, volumes in sorted(recorded.items()))
        RECORDED.write_text("".join(rows))
        sys.exit(0)

    if args == ["--all"]:
        with tempfile.TemporaryDirectory() as tmp:
            sys.exit(check(render(tmp), "checked"))
    sys.exit(check(args))


def check(paths, done=None):
    """Print each problem; return the exit status."""
    recorded = read_record()
    failed = 0
    with ProcessPoolExecutor() as pool:  # reading a mesh is the slow part, and each file is separate
        results = list(pool.map(problems, paths, repeat(recorded), chunksize=8))
    for path, found in zip(paths, results):
        for problem in found:
            print(f"{path}: {problem}")
            failed += 1
    if done:
        print(f"{len(paths)} signs {done}")
    return 1 if failed or not paths else 0


if __name__ == "__main__":
    main()
