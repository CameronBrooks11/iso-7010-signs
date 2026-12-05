#!/usr/bin/env python3
"""Check built signs: two parts, the stated size, and the yellow cut out.

Usage: check_3mf.py out/W001.3mf ...  (built with sign.scad's defaults)
"""
import sys
import zipfile
import xml.etree.ElementTree as ET

WIDTH, HEIGHT, PLATE, RAISED = 100, 87.5, 2, 0.6
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
TOLERANCE = 1e-3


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


def problems(path):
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
    return found


failed = 0
for path in sys.argv[1:]:
    for problem in problems(path):
        print(f"{path}: {problem}")
        failed += 1
sys.exit(1 if failed or len(sys.argv) < 2 else 0)
