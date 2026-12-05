#!/usr/bin/env python3
"""Check built signs: two parts, the stated size, a triangular plate, the
yellow cut out, and the volumes recorded in volumes.tsv.

Usage: check_3mf.py out/W001.3mf ...           (built with sign.scad's defaults)
       check_3mf.py --record out/W001.3mf ...  rewrite volumes.tsv from these
"""
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

WIDTH, HEIGHT, PLATE, RAISED = 100, 87.5, 2, 0.6
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
TOLERANCE = 1e-3
RECORDED = Path(__file__).with_name("volumes.tsv")
# A build may differ from the record by this fraction of a part's volume, room
# for other Inkscape and OpenSCAD versions. A lost or stray mark moves it more.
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
    parts = list(meshes(path))
    if len(parts) != 2:
        return [f"{len(parts)} objects, expected the plate and the artwork"]
    (plate_box, plate_volume), (art_box, art_volume) = parts
    found = []
    for name, box, size, z in (
        ("plate", plate_box, (WIDTH, HEIGHT), (0, PLATE)),
        ("artwork", art_box, (WIDTH, HEIGHT), (PLATE, PLATE + RAISED)),
    ):
        (x0, x1), (y0, y1), (z0, z1) = box
        if abs(x1 - x0 - size[0]) > TOLERANCE or abs(y1 - y0 - size[1]) > TOLERANCE:
            found.append(f"{name} is {x1 - x0:.3f} x {y1 - y0:.3f} mm, expected {size[0]} x {size[1]}")
        if abs(z0 - z[0]) > TOLERANCE or abs(z1 - z[1]) > TOLERANCE:
            found.append(f"{name} spans z {z0:.3f} to {z1:.3f}, expected {z[0]} to {z[1]}")
    # A rounded triangle fills a little over half its bounding box: more means
    # something outside the border widened the plate's hull.
    fill = (plate_volume / PLATE) / (WIDTH * HEIGHT)
    if not 0.52 < fill < 0.55:
        found.append(f"plate fills {fill:.1%} of its bounding box, not a triangle's share")
    # The artwork's footprint against the plate's: near 1 means the yellow was not cut out.
    coverage = (art_volume / RAISED) / (plate_volume / PLATE)
    if not 0.05 < coverage < 0.9:
        found.append(f"artwork covers {coverage:.0%} of the plate")
    # Against the record, which catches artwork clipped or added by flattening.
    code = Path(path).stem
    if recorded is None:
        pass
    elif code not in recorded:
        found.append(f"no volumes recorded in {RECORDED.name}; check the sign, then --record")
    else:
        for name, volume, expected in zip(("plate", "artwork"), (plate_volume, art_volume), recorded[code]):
            if abs(volume - expected) > VOLUME_TOLERANCE * expected:
                found.append(f"{name} is {volume:.3f} mm3, recorded {expected:.3f}")
    return found


def read_record():
    recorded = {}
    for number, line in enumerate(RECORDED.read_text().splitlines(), 1):
        code, *volumes = line.split("\t")
        if len(volumes) != 2 or code in recorded:
            sys.exit(f"{RECORDED.name}:{number}: expected one row per sign: code, plate, artwork")
        recorded[code] = [float(v) for v in volumes]
    return recorded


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
    rows = (f"{code}\t{plate:.3f}\t{art:.3f}\n" for code, (plate, art) in sorted(recorded.items()))
    RECORDED.write_text("".join(rows))
    sys.exit(0)

recorded = read_record()
failed = 0
for path in args:
    for problem in problems(path, recorded):
        print(f"{path}: {problem}")
        failed += 1
sys.exit(1 if failed or not args else 0)
