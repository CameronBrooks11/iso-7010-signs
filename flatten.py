#!/usr/bin/env python3
"""Reduce a coloured sign SVG to one path holding only its black area.

OpenSCAD's SVG import ignores colour, so the yellow has to be cut out first.
Usage: flatten.py source/W001.svg black/W001.svg
"""
import copy
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

SVG = "{http://www.w3.org/2000/svg}"
SHAPES = {SVG + t for t in ("path", "rect", "circle", "ellipse", "polygon", "polyline")}


def inkscape(source, target, actions):
    """Run the actions and export; Inkscape exits 0 even when an action fails."""
    Path(target).unlink(missing_ok=True)
    result = subprocess.run(
        ["inkscape", source, f"--actions={actions};export-filename:{target};export-plain-svg;export-do"],
        check=True, capture_output=True, text=True,
    )
    if not Path(target).exists():
        sys.exit(f"inkscape wrote nothing for {source}:\n{result.stderr}")


def inkscape_query(source):
    """Return Inkscape's 'id,x,y,width,height' line for each object."""
    result = subprocess.run(["inkscape", "--query-all", source], check=True, capture_output=True, text=True)
    return result.stdout.splitlines()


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
    for i, (shape, _) in enumerate(painted):
        shape.set("id", f"painted{i}")
    tree.write(filled)
    boxes = {}
    for line in inkscape_query(filled):
        name, *box = line.split(",")
        if len(box) == 4:  # an empty object has no box
            x, y, w, h = map(float, box)
            boxes[name] = (x, y, x + w, y + h)

    # The sign's outline: the first black shape, which is the border, any black
    # shape covering it (the border's stroke), and every other colour, whose
    # yellow face fills the hole in a border drawn as a ring. Copies, placed
    # beside the originals.
    first = next(i for i, (_, f) in enumerate(painted) if is_black(f))
    x0, y0, x1, y1 = boxes[f"painted{first}"]

    def covers_border(i):
        if f"painted{i}" not in boxes:
            return False
        a0, b0, a1, b1 = boxes[f"painted{i}"]
        return a0 <= x0 + 1e-3 and b0 <= y0 + 1e-3 and a1 >= x1 - 1e-3 and b1 >= y1 - 1e-3

    outline = [s for i, (s, f) in enumerate(painted) if not is_black(f) or (i >= first and covers_border(i))]
    parents = {child: parent for parent in tree.iter() for child in parent}
    for i, shape in enumerate(outline):
        duplicate = copy.deepcopy(shape)
        duplicate.set("id", f"outline{i}")
        parent = parents[shape]
        parent.insert(list(parent).index(shape) + 1, duplicate)

    while not is_black(painted[0][1]):  # nothing beneath it to cut
        painted.pop(0)
    for i, (shape, _) in enumerate(painted):
        shape.set("id", f"shape{i}")
    tree.write(filled)

    # select-by-id adds to the selection, and a path operation's result takes
    # the id of one of its inputs, so each result is cleared and renamed.
    ids = ",".join(f"outline{i}" for i in range(len(outline)))
    actions = [f"select-by-id:{ids}", "object-to-path", "path-union", "object-set-attribute:id,outline", "select-clear"]
    # Paint in order: black adds to the result, any other colour cuts it.
    actions += ["select-by-id:shape0", "object-to-path"]
    for i, (_, fill) in enumerate(painted[1:], 1):
        actions += [f"select-by-id:shape{i}", "path-union" if is_black(fill) else "path-difference"]
    actions += ["object-set-attribute:id,artwork", "select-clear"]
    # Then drop anything drawn outside the outline, such as a stray mark (#1).
    actions += ["select-by-id:artwork,outline", "path-intersection", "object-set-attribute:id,black"]
    inkscape(filled, target, ";".join(actions + ["export-id:black", "export-id-only"]))
