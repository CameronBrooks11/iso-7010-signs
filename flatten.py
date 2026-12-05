#!/usr/bin/env python3
"""Split a coloured sign SVG into one path per printed layer.

OpenSCAD's SVG import ignores colour, so each colour is cut out first. Writes
layers/<code>-0.svg, the sign's outline, then layers/<code>-<k>.svg for each
raised colour k of the sign's scheme in sign.scad: the area showing that colour
or any colour above it. Every file shares the outline's box as its page, 100 mm
wide, so the layers line up when imported.
Usage: flatten.py source/W001.svg layers
"""
import copy
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

SVG = "{http://www.w3.org/2000/svg}"
SHAPES = {SVG + t for t in ("path", "rect", "circle", "ellipse", "polygon", "polyline")}
WIDTH = 100  # mm; sign.scad scales from this


def scad_literal(name):
    """Read a JSON-compatible list assigned on one line of sign.scad."""
    text = (Path(__file__).parent / "sign.scad").read_text(encoding="utf-8")
    return json.loads(re.search(rf"^{name} = (.*);$", text, re.M)[1])


def inkscape(source, actions, targets):
    """Run the actions; Inkscape exits 0 even when an action fails."""
    for target in targets:
        Path(target).unlink(missing_ok=True)
    result = subprocess.run(["inkscape", source, f"--actions={actions}"], check=True, capture_output=True, text=True)
    for target in targets:
        if not Path(target).exists():
            sys.exit(f"inkscape wrote nothing for {target}:\n{result.stderr}")


def inkscape_query(source):
    """Return Inkscape's 'id,x,y,width,height' line for each object."""
    result = subprocess.run(["inkscape", "--query-all", source], check=True, capture_output=True, text=True)
    return result.stdout.splitlines()


def shapes(element, fill="#000000"):
    """Yield (shape, fill) in paint order, with fill inherited from the parents."""
    style = re.search(r"(?:^|;)\s*fill\s*:\s*([^;]+)", element.get("style", ""))
    fill = (style[1] if style else element.get("fill", fill)).strip().lower()
    if element.tag in SHAPES:
        yield element, fill
    elif element.tag in (SVG + "svg", SVG + "g"):
        for child in element:
            yield from shapes(child, fill)


def channels(fill):
    if re.fullmatch(r"#([0-9a-f]{3}){1,2}", fill):
        size = len(fill) // 3
        return [int(fill[i:i + size] * (3 - size), 16) for i in range(1, len(fill), size)]
    if fill.startswith("rgb("):
        return [float(c[:-1]) * 2.55 if c.endswith("%") else float(c) for c in re.split(r"[,\s]+", fill[4:-1].strip())]
    named = {"black": "#000000", "white": "#ffffff"}
    if fill in named:
        return channels(named[fill])
    sys.exit(f"unsupported fill: {fill}")


def colour(fill, palette):
    """The palette colour nearest to a fill."""
    rgb = channels(fill)
    return min(palette, key=lambda name: sum((a - b) ** 2 for a, b in zip(rgb, palette[name])))


source, out = Path(sys.argv[1]), Path(sys.argv[2])
code = source.stem
palette = {name: channels(hex.lower()) for name, hex in scad_literal("palette")}
category, _, raised, aspect = next(s for s in scad_literal("schemes") if s[0] == code[0])
out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    filled = Path(tmp) / "filled.svg"
    prepared = Path(tmp) / "prepared.svg"
    inkscape(source, f"select-all:no-groups;object-stroke-to-path;export-filename:{filled};export-plain-svg;export-do", [filled])

    tree = ET.parse(filled)
    painted = [(s, colour(f, palette)) for s, f in shapes(tree.getroot()) if f != "none"]
    for i, (shape, _) in enumerate(painted):
        shape.set("id", f"painted{i}")
    tree.write(filled)
    boxes = {}
    for line in inkscape_query(filled):
        name, *box = line.split(",")
        if len(box) == 4:  # an empty object has no box
            x, y, w, h = map(float, box)
            boxes[name] = (x, y, x + w, y + h)

    # The sign's outline: the first raised shape, which is the border, any raised
    # shape covering it (the border's stroke), and every other colour, whose face
    # fills the hole in a border drawn as a ring.
    first = next(i for i, (_, c) in enumerate(painted) if c in raised)
    x0, y0, x1, y1 = boxes[f"painted{first}"]

    def covers_border(i):
        if f"painted{i}" not in boxes:
            return False
        a0, b0, a1, b1 = boxes[f"painted{i}"]
        return a0 <= x0 + 1e-3 and b0 <= y0 + 1e-3 and a1 >= x1 - 1e-3 and b1 >= y1 - 1e-3

    # Each result is built from its own copies, placed beside the originals,
    # because a path operation consumes its inputs.
    parents = {child: parent for parent in tree.iter() for child in parent}

    def copies(prefix, chosen):
        for i, shape in enumerate(chosen):
            duplicate = copy.deepcopy(shape)
            duplicate.set("id", f"{prefix}{i}")
            # Strokes are paths by now; one left on a shape would widen the page.
            duplicate.attrib.pop("stroke", None)
            duplicate.set("style", duplicate.get("style", "") + ";stroke:none")
            parent = parents[shape]
            parent.insert(list(parent).index(shape) + 1, duplicate)
        return [f"{prefix}{i}" for i in range(len(chosen))]

    in_outline = [s for i, (s, c) in enumerate(painted) if c not in raised or (i >= first and covers_border(i))]
    # One outline to export, and one to clip each layer with.
    outlines = [copies(f"outline{j}_", in_outline) for j in range(len(raised) + 1)]
    layers = []
    for k in range(1, len(raised) + 1):
        above = raised[k - 1:]
        order = list(painted)
        while order[0][1] not in above:  # nothing beneath it to cut
            order.pop(0)
        layers.append(list(zip(copies(f"layer{k}_", [s for s, _ in order]), (c for _, c in order))))
    tree.write(prepared)

    # select-by-id adds to the selection, and a path operation's result takes
    # the id of one of its inputs, so each result is cleared and renamed.
    actions = []
    for j, ids in enumerate(outlines):
        name = "outline" if j == 0 else f"clip{j}"
        actions += [f"select-by-id:{','.join(ids)}", "object-to-path", "path-union", f"object-set-attribute:id,{name}", "select-clear"]
    for k, shapes_k in enumerate(layers, 1):
        # Paint in order: the layer's colours add to it, any other colour cuts it.
        actions += [f"select-by-id:{shapes_k[0][0]}", "object-to-path"]
        for name, c in shapes_k[1:]:
            actions += [f"select-by-id:{name}", "path-union" if c in raised[k - 1:] else "path-difference"]
        # Then drop anything drawn outside the outline, such as a stray mark (#1).
        actions += [f"object-set-attribute:id,artwork{k}", "select-clear"]
        actions += [f"select-by-id:artwork{k},clip{k}", "path-intersection", f"object-set-attribute:id,layer{k}", "select-clear"]
    actions += ["select-by-id:outline", "fit-canvas-to-selection", "select-clear"]
    built = Path(tmp) / "built.svg"
    inkscape(prepared, ";".join(actions + [f"export-filename:{built}", "export-plain-svg", "export-do"]), [built])
    # One run per export: with all of them in one run, Inkscape 1.2.2 exported
    # the outline and then reported layer1 "not found in document".
    targets = [out / f"{code}-{k}.svg" for k in range(len(raised) + 1)]
    for target, name in zip(targets, ["outline"] + [f"layer{k}" for k in range(1, len(raised) + 1)]):
        inkscape(built, f"export-filename:{target};export-id:{name};export-id-only;export-area-page;export-plain-svg;export-do", [target])

    # Size each page in mm, so the outline spans WIDTH and the layers line up.
    ET.register_namespace("", SVG[1:-1])
    for target in targets:
        page = ET.parse(target)
        root = page.getroot()
        if root.get("viewBox") is None:  # a page sized in user units
            root.set("viewBox", f"0 0 {float(root.get('width'))} {float(root.get('height'))}")
        _, _, w, h = map(float, root.get("viewBox").split())
        root.set("width", f"{WIDTH}mm")
        root.set("height", f"{WIDTH * (aspect or h / w)}mm")
        root.set("preserveAspectRatio", "none")  # a few sources are drawn slightly too tall
        page.write(target)
