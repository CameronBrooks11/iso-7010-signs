#!/usr/bin/env python3
"""Reduce a coloured sign SVG to one path holding only its black area.

OpenSCAD's SVG import ignores colour, so the yellow has to be cut out first.
Usage: flatten.py source/W001.svg black/W001.svg
"""
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

SVG = "{http://www.w3.org/2000/svg}"
SHAPES = {SVG + t for t in ("path", "rect", "circle", "ellipse", "polygon", "polyline")}


def inkscape(source, target, actions):
    subprocess.run(
        ["inkscape", source, f"--actions={actions};export-filename:{target};export-plain-svg;export-do"],
        check=True, capture_output=True,
    )


def shapes(element, fill="#000000"):
    """Yield (shape, fill) in paint order, with fill inherited from the parents."""
    style = re.search(r"(?:^|;)\s*fill:\s*([^;]+)", element.get("style", ""))
    fill = (style[1] if style else element.get("fill", fill)).strip().lower()
    if element.tag in SHAPES:
        yield element, fill
    elif element.tag in (SVG + "svg", SVG + "g"):
        for child in element:
            yield from shapes(child, fill)


def is_black(fill):
    if fill == "black":
        return True
    if re.fullmatch(r"#([0-9a-f]{3}){1,2}", fill):
        size = len(fill) // 3
        channels = [int(fill[i:i + size] * (3 - size), 16) for i in range(1, len(fill), size)]
    elif fill.startswith("rgb("):
        channels = [float(c[:-1]) * 2.55 if c.endswith("%") else float(c)
                    for c in re.split(r"[,\s]+", fill[4:-1].strip())]
    else:
        sys.exit(f"unsupported fill: {fill}")
    return max(channels) < 0x40


source, target = map(Path, sys.argv[1:])
target.parent.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    filled = Path(tmp) / "filled.svg"
    inkscape(source, filled, "select-all:no-groups;object-stroke-to-path")

    tree = ET.parse(filled)
    painted = [(s, f) for s, f in shapes(tree.getroot()) if f != "none"]
    while not is_black(painted[0][1]):  # nothing beneath it to cut
        painted.pop(0)
    for i, (shape, _) in enumerate(painted):
        shape.set("id", f"shape{i}")
    tree.write(filled)

    # Paint in order: black adds to the result, any other colour cuts it.
    actions = ["select-by-id:shape0", "object-to-path"]
    for i, (_, fill) in enumerate(painted[1:], 1):
        actions += [f"select-by-id:shape{i}", "path-union" if is_black(fill) else "path-difference"]
    inkscape(filled, target, ";".join(actions + ["export-id:shape0", "export-id-only"]))
