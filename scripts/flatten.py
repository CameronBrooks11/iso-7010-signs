#!/usr/bin/env python3
"""Prepare each sign's SVG for OpenSCAD, which does the geometry.

OpenSCAD's SVG import ignores colour, so every painted area becomes its own
element, which sign.scad imports by id and combines in paint order: a shape's
fill and its stroke separately, each with the palette colour nearest its
paint. Writes layers/<code>.svg and layers/index.scad, which lists each sign's
areas in paint order and the box they fill, as OpenSCAD measures it.

This also does what OpenSCAD's import does not, as probed on 2026.10: it fills
a stroked path that is closed or whose ends meet, and drops the stroke of a
filled one, so a stroke is written as an open path that overlaps its own start;
it joins the strokes of one path's subpaths even-odd, so each subpath's stroke
is its own element; it imports shapes with fill="none" and, by id, display:none,
so those are dropped; it ignores clip-path, so each clip is copied out of <defs>
for sign.scad to intersect with; and it fills every path even-odd, so a nonzero
path is split into its contours by winding.
Usage: scripts/flatten.py source/W001.svg ...
"""
import copy
import json
import math
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "layers"
SHAPES = {"path", "rect", "circle", "ellipse", "polygon", "polyline", "line"}
CONTAINERS = {"svg", "g", "a"}
INHERITED = {"fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit",
             "fill-rule", "fill-opacity", "stroke-opacity", "visibility"}
OWN = {"display", "opacity", "clip-path"}
NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def scad_literal(name):
    """Read a JSON-compatible list assigned on one line of sign.scad."""
    text = (ROOT / "sign.scad").read_text(encoding="utf-8")
    return json.loads(re.search(rf"^{name} = (.*);$", text, re.M)[1])


def tag(element):
    return element.tag.split("}")[-1]


# Colours

def channels(paint):
    if re.fullmatch(r"#([0-9a-f]{3}){1,2}", paint):
        size = len(paint) // 3
        return [int(paint[i:i + size] * (3 - size), 16) for i in range(1, len(paint), size)]
    if paint.startswith("rgb("):
        return [float(c[:-1]) * 2.55 if c.endswith("%") else float(c) for c in re.split(r"[,\s]+", paint[4:-1].strip())]
    named = {"black": "#000000", "white": "#ffffff"}
    if paint in named:
        return channels(named[paint])
    sys.exit(f"unsupported paint: {paint}")


def nearest(paint, palette):
    rgb = channels(paint)
    return min(palette, key=lambda name: sum((a - b) ** 2 for a, b in zip(rgb, palette[name])))


# Styles

def declarations_of(text):
    return {k.strip(): v.strip() for k, _, v in (d.partition(":") for d in text.split(";")) if v.strip()}


def css_rules(tree):
    """Rules from <style>, as (selector, declarations): .class, #id or tag only."""
    rules = []
    for style in tree.iter(SVG + "style"):
        for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", style.text or ""):
            declarations = declarations_of(body)
            rules += [(s.strip(), declarations) for s in selectors.split(",")]
    return rules


def own_style(element, rules):
    """Presentation attributes, then CSS rules, then the style attribute."""
    style = {k: v for k, v in element.attrib.items() if k in INHERITED | OWN}
    classes = (element.get("class") or "").split()
    for selector, declarations in rules:
        if (selector[:1] == "." and selector[1:] in classes) or selector == f"#{element.get('id')}" or selector == tag(element):
            style.update(declarations)
    style.update(declarations_of(element.get("style", "")))
    return style


# Path data

def parse_path(d):
    """Absolute segments: ("M", x, y), ("L", x, y), ("C", ...6), ("Q", ...4),
    ("A", rx, ry, rotation, large, sweep, x, y) and ("Z",)."""
    tokens = re.findall(rf"[MmZzLlHhVvCcSsQqTtAa]|{NUMBER}", d)
    segments, i, command = [], 0, None
    x = y = start_x = start_y = 0.0
    last_control = None

    def number():
        nonlocal i
        i += 1
        return float(tokens[i - 1])

    def flag():
        # Arc flags may run into the next number ("01.5"), so take one digit.
        nonlocal i
        token = tokens[i]
        if len(token) > 1:
            tokens[i] = token[1:]
            return int(token[0])
        i += 1
        return int(token)

    while i < len(tokens):
        if re.fullmatch(r"[A-Za-z]", tokens[i]):
            command = tokens[i]
            i += 1
            if command in "Zz":
                segments.append(("Z",))
                x, y = start_x, start_y
                last_control = None
                continue
        relative = command.islower()
        dx, dy = (x, y) if relative else (0.0, 0.0)
        c = command.upper()
        if c == "M":
            x, y = number() + dx, number() + dy
            start_x, start_y = x, y
            segments.append(("M", x, y))
            command = "l" if relative else "L"
            last_control = None
        elif c in "LHV":
            if c == "L":
                x, y = number() + dx, number() + dy
            elif c == "H":
                x = number() + dx
            else:
                y = number() + dy
            segments.append(("L", x, y))
            last_control = None
        elif c in "CS":
            if c == "C":
                x1, y1 = number() + dx, number() + dy
            elif last_control and last_control[2] == "C":
                x1, y1 = 2 * x - last_control[0], 2 * y - last_control[1]
            else:
                x1, y1 = x, y
            x2, y2 = number() + dx, number() + dy
            x, y = number() + dx, number() + dy
            segments.append(("C", x1, y1, x2, y2, x, y))
            last_control = (x2, y2, "C")
        elif c in "QT":
            if c == "Q":
                x1, y1 = number() + dx, number() + dy
            elif last_control and last_control[2] == "Q":
                x1, y1 = 2 * x - last_control[0], 2 * y - last_control[1]
            else:
                x1, y1 = x, y
            x, y = number() + dx, number() + dy
            segments.append(("Q", x1, y1, x, y))
            last_control = (x1, y1, "Q")
        elif c == "A":
            rx, ry, rotation = abs(number()), abs(number()), number()
            large, sweep = flag(), flag()
            x, y = number() + dx, number() + dy
            segments.append(("A", rx, ry, rotation, large, sweep, x, y))
            last_control = None
        else:
            sys.exit(f"unexpected path data after {command!r}: {tokens[i]!r}")
    return segments


def subpaths(segments):
    """Split into lists that each begin with "M"; closed ones end with "Z"."""
    result = []
    for segment in segments:
        if segment[0] == "M":
            result.append([segment])
        elif not result:
            result.append([("M", 0.0, 0.0), segment])
        elif result[-1][-1][0] == "Z":  # drawing on after Z starts from the subpath's start
            result.append([result[-1][0], segment])
        else:
            result[-1].append(segment)
    return [s for s in result if len(s) > 1]


def path_text(segments):
    return " ".join(" ".join([s[0]] + [f"{v:.6g}" if isinstance(v, float) else str(v) for v in s[1:]]) for s in segments)


def arc_points(x0, y0, rx, ry, rotation, large, sweep, x, y, steps=16):
    """Points along an SVG arc, by the spec's endpoint-to-centre conversion."""
    if rx == 0 or ry == 0 or (x0, y0) == (x, y):
        return [(x, y)]
    phi = math.radians(rotation)
    cos, sin = math.cos(phi), math.sin(phi)
    x1 = cos * (x0 - x) / 2 + sin * (y0 - y) / 2
    y1 = -sin * (x0 - x) / 2 + cos * (y0 - y) / 2
    scale = (x1 / rx) ** 2 + (y1 / ry) ** 2
    if scale > 1:
        rx, ry = rx * math.sqrt(scale), ry * math.sqrt(scale)
    numerator = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1
    root = math.sqrt(max(0.0, numerator / (rx * rx * y1 * y1 + ry * ry * x1 * x1)))
    if large == sweep:
        root = -root
    cx1, cy1 = root * rx * y1 / ry, -root * ry * x1 / rx
    cx = cos * cx1 - sin * cy1 + (x0 + x) / 2
    cy = sin * cx1 + cos * cy1 + (y0 + y) / 2
    start = math.atan2((y1 - cy1) / ry, (x1 - cx1) / rx)
    delta = math.atan2((-y1 - cy1) / ry, (-x1 - cx1) / rx) - start
    if sweep and delta < 0:
        delta += 2 * math.pi
    elif not sweep and delta > 0:
        delta -= 2 * math.pi
    return [(cx + rx * math.cos(start + delta * k / steps) * cos - ry * math.sin(start + delta * k / steps) * sin,
             cy + rx * math.cos(start + delta * k / steps) * sin + ry * math.sin(start + delta * k / steps) * cos)
            for k in range(1, steps + 1)]


def sampled(subpath):
    """Points along a subpath, its curves sampled."""
    points = []
    x = y = 0.0
    for s in subpath:
        if s[0] in "ML":
            x, y = s[1], s[2]
            points.append((x, y))
        elif s[0] == "C":
            for k in range(1, 9):
                t = k / 8
                points.append(tuple((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3
                                    for p0, p1, p2, p3 in ((x, s[1], s[3], s[5]), (y, s[2], s[4], s[6]))))
            x, y = s[5], s[6]
        elif s[0] == "Q":
            for k in range(1, 9):
                t = k / 8
                points.append(tuple((1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2
                                    for p0, p1, p2 in ((x, s[1], s[3]), (y, s[2], s[4]))))
            x, y = s[3], s[4]
        elif s[0] == "A":
            points += arc_points(x, y, *s[1:])
            x, y = s[6], s[7]
    return points


def signed_area(subpath):
    points = sampled(subpath)
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def inside(point, polygon):
    """Whether a point is inside a polygon, by ray crossing."""
    x, y = point
    result = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            result = not result
    return result


def nonzero(holder, closed, emit):
    """A nonzero fill as [id, [child ids]] parts, each a contour less its children.

    OpenSCAD fills even-odd. Where contours do not cross, each sits inside a parent,
    and the region inside a contour but outside its children winds by the sum of its
    own direction and its ancestors'; it is filled where that sum is not zero.
    """
    polygons = [sampled(p) for p in closed]
    areas = [signed_area(p) for p in closed]
    parent = []
    for k, polygon in enumerate(polygons):
        around = [j for j in range(len(polygons)) if j != k and abs(areas[j]) > abs(areas[k]) and inside(polygon[0], polygons[j])]
        parent.append(min(around, key=lambda j: abs(areas[j])) if around else None)

    def winding(k):
        return (1 if areas[k] > 0 else -1) + (winding(parent[k]) if parent[k] is not None else 0)

    ids = [emit(holder, p, "fill:#000") for p in closed]
    return [[ids[k], [ids[j] for j in range(len(closed)) if parent[j] == k]] for k in range(len(closed)) if winding(k) != 0]


def open_stroke(subpath, width):
    """A closed subpath as an open one that runs back to its start and repeats
    its first segment, so the two ends overlap inside the stroke. OpenSCAD also
    fills an open path whose ends meet (it filled ends 0.01 apart and stroked
    ends 0.1 apart), so ends within 0.05 count as closed too."""
    if subpath[-1][0] == "Z":
        body = subpath[:-1]
    elif math.dist(subpath[0][1:3], subpath[-1][-2:]) < 0.05:
        body = subpath
    else:
        return subpath
    if len(body) < 2:
        return body
    start, end = body[0][1:3], body[-1][-2:]
    back = [("L",) + tuple(start)] if tuple(end) != tuple(start) else []
    return body + back + [body[1]]


def length(value):
    return float(re.sub(r"[a-z%]+$", "", value.strip()))


def shape_segments(element):
    """A shape's outline as path segments."""
    t = tag(element)

    def get(name):
        return length(element.get(name, "0"))

    if t == "path":
        return parse_path(element.get("d", ""))
    if t == "rect":
        x, y, w, h = get("x"), get("y"), get("width"), get("height")
        rx, ry = element.get("rx"), element.get("ry")
        rx = length(rx) if rx else (length(ry) if ry else 0.0)
        ry = length(ry) if ry else rx
        rx, ry = min(rx, w / 2), min(ry, h / 2)
        if not rx or not ry:
            return [("M", x, y), ("L", x + w, y), ("L", x + w, y + h), ("L", x, y + h), ("Z",)]

        def corner(px, py):
            return ("A", rx, ry, 0.0, 0, 1, px, py)

        return [("M", x + rx, y), ("L", x + w - rx, y), corner(x + w, y + ry), ("L", x + w, y + h - ry),
                corner(x + w - rx, y + h), ("L", x + rx, y + h), corner(x, y + h - ry), ("L", x, y + ry),
                corner(x + rx, y), ("Z",)]
    if t in ("circle", "ellipse"):
        cx, cy = get("cx"), get("cy")
        rx, ry = (get("r"), get("r")) if t == "circle" else (get("rx"), get("ry"))
        return [("M", cx + rx, cy), ("A", rx, ry, 0.0, 0, 1, cx - rx, cy), ("A", rx, ry, 0.0, 0, 1, cx + rx, cy), ("Z",)]
    if t in ("polygon", "polyline"):
        values = [float(v) for v in re.findall(NUMBER, element.get("points", ""))]
        points = list(zip(values[::2], values[1::2]))
        if not points:
            return []
        return [("M",) + points[0]] + [("L",) + p for p in points[1:]] + ([("Z",)] if t == "polygon" else [])
    if t == "line":
        return [("M", get("x1"), get("y1")), ("L", get("x2"), get("y2"))]
    return []


# The walk

def flatten(source):
    code = source.stem
    palette = {name: channels(hex.lower()) for name, hex in scad_literal("palette")}
    raised = next(s for s in scad_literal("schemes") if s[0] == code[0])[2]

    tree = ET.parse(source)
    root = tree.getroot()
    rules = css_rules(tree)
    ids = {e.get("id"): e for e in root.iter() if e.get("id")}
    out = ET.Element(SVG + "svg", {k: v for k, v in root.attrib.items() if k in ("width", "height", "viewBox")})
    areas = []  # [colour, [[id, [hole ids]], ...], [clip ids]]
    clips = {}  # id() of a clipped element -> its clip group's id
    counter = {"s": 0, "c": 0}

    def new_id(prefix):
        counter[prefix] += 1
        return f"{prefix}{counter[prefix] - 1}"

    def emit(parent, segments, style):
        element = ET.SubElement(parent, SVG + "path", {"id": new_id("s"), "d": path_text(segments), "style": style})
        return element.get("id")

    def clip_group(element, parent, url):
        match = re.fullmatch(r"url\(#([^)]+)\)", url.strip())
        target = ids.get(match[1]) if match else None
        if target is None or target.get("clipPathUnits", "userSpaceOnUse") != "userSpaceOnUse":
            sys.exit(f"{code}: unsupported clip-path {url}")
        if id(element) not in clips:
            # In the clipped element's own coordinates, so beside it, with its transform.
            group = ET.SubElement(parent, SVG + "g", {"id": new_id("c")})
            if element.get("transform"):
                group.set("transform", element.get("transform"))
            for child in target.iter():
                if tag(child) in SHAPES and shape_segments(child):
                    clip_shape = ET.SubElement(group, SVG + "path", {"d": path_text(shape_segments(child))})
                    if child.get("transform"):
                        clip_shape.set("transform", child.get("transform"))
            clips[id(element)] = group.get("id")
        return clips[id(element)]

    def walk(element, parent, inherited, clip_ids):
        t = tag(element)
        style = own_style(element, rules)
        if style.get("display") == "none" or style.get("opacity", "1").strip() in ("0", "0.0"):
            return
        mine = dict(inherited)
        mine.update({k: v for k, v in style.items() if k in INHERITED and v != "inherit"})
        if style.get("clip-path", "none") != "none":
            clip_ids = clip_ids + [clip_group(element, parent, style["clip-path"])]
        if t == "use":
            target = ids.get((element.get(XLINK) or element.get("href") or "#")[1:])
            if target is None:
                return
            moves = [element.get("transform") or "", f"translate({element.get('x', '0')},{element.get('y', '0')})"]
            group = ET.SubElement(parent, SVG + "g", {"transform": " ".join(m for m in moves if m)})
            walk(copy.deepcopy(target), group, mine, clip_ids)
            return
        if t in CONTAINERS:
            group = parent
            if element is not root:
                group = ET.SubElement(parent, SVG + "g")
                if element.get("transform"):
                    group.set("transform", element.get("transform"))
            for child in element:
                walk(child, group, mine, clip_ids)
            return
        if t not in SHAPES or mine.get("visibility") == "hidden":
            return
        pieces = subpaths(shape_segments(element))
        if not pieces:
            return
        holder = parent
        if element.get("transform"):
            holder = ET.SubElement(parent, SVG + "g", {"transform": element.get("transform")})
        fill = mine.get("fill", "black").lower()
        if fill != "none" and t != "line" and float(mine.get("fill-opacity", "1")) > 0:
            if fill.startswith("url("):
                sys.exit(f"{code}: unsupported fill {fill}")
            closed = [p if p[-1][0] == "Z" else p + [("Z",)] for p in pieces]
            if mine.get("fill-rule", "nonzero") == "nonzero" and len(closed) > 1:
                parts = nonzero(holder, closed, emit)
            else:
                parts = [[emit(holder, [s for p in closed for s in p], "fill:#000"), []]]
            areas.append([nearest(fill, palette), parts, clip_ids])
        stroke = mine.get("stroke", "none").lower()
        width = length(mine.get("stroke-width", "1"))
        if stroke != "none" and width > 0 and float(mine.get("stroke-opacity", "1")) > 0:
            if stroke.startswith("url("):
                sys.exit(f"{code}: unsupported stroke {stroke}")
            ends = ";".join(f"{k}:{mine[k]}" for k in ("stroke-linecap", "stroke-linejoin", "stroke-miterlimit") if k in mine)
            style = f"fill:none;stroke:#000;stroke-width:{width:.6g}" + (f";{ends}" if ends else "")
            # One element per subpath: OpenSCAD joins the strokes of one path's
            # subpaths even-odd, so where two overlap, as E059's rungs and rails
            # do, the overlap would be a hole.
            parts = [[emit(holder, open_stroke(p, width), style), []] for p in pieces]
            areas.append([nearest(stroke, palette), parts, clip_ids])

    walk(root, out, {}, [])
    if not any(a[0] in raised for a in areas):
        sys.exit(f"{code}: no area in a raised colour")
    ET.register_namespace("", SVG[1:-1])
    ET.ElementTree(out).write(OUT / f"{code}.svg")
    return {"code": code, "areas": areas}


# The index

def scad_row(row):
    def area(a):
        parts = ", ".join(f'["{p[0]}", {json.dumps(p[1])}]' for p in a[1])
        clip_ids = ", ".join(f'"{c}"' for c in a[2])
        return f'["{a[0]}", [{parts}], [{clip_ids}]]'
    frame = ", ".join(f"{v:.9g}" for v in row["frame"])
    return f'["{row["code"]}", [{frame}], [{", ".join(area(a) for a in row["areas"])}]]'


def write_index(rows):
    text = "// Generated by flatten.py: [code, box of all areas [x, y, width, height],\n"
    text += "// areas in paint order as [colour, [[id, [ids of holes cut from it]], ...], [clip ids]]]\n"
    text += "signs = [\n" + ",\n".join(scad_row(rows[c]) for c in sorted(rows)) + "\n];\n"
    (OUT / "index.scad").write_text(text)


def measure(code):
    """The box of the sign's areas, as OpenSCAD's own summary of the geometry gives it."""
    with tempfile.TemporaryDirectory() as tmp:
        scad = Path(tmp) / "frame.scad"
        # use <> does not carry sign.scad's $fn, so set it: curves at another
        # resolution would give another box.
        fn = re.search(r"^\$fn\s*=\s*(\d+)\s*;", (ROOT / "sign.scad").read_text(encoding="utf-8"), re.M)
        if fn is None:
            sys.exit("flatten.py reads $fn from a line '$fn = <number>;' in sign.scad, and found none")
        fn = fn[1]
        scad.write_text(f'use <{ROOT / "sign.scad"}>\n$fn = {fn};\noutline("{code}");\n')
        result = subprocess.run(["openscad", "--quiet", "--summary", "all", "--summary-file", "-",
                                 "-o", str(Path(tmp) / "frame.svg"), str(scad)], capture_output=True, text=True)
    if result.returncode or not result.stdout.strip().startswith("{"):
        sys.exit(f"{code}: openscad could not measure the outline:\n{result.stderr}")
    box = json.loads(result.stdout)["geometry"]["bounding_box"]
    return box["min"][:2] + box["size"][:2]


def main():
    sources = [Path(p) for p in sys.argv[1:]]
    OUT.mkdir(exist_ok=True)
    rows = {p.stem: json.loads(p.read_text()) for p in OUT.glob("*.json")}
    rows = {c: r for c, r in rows.items() if (ROOT / "source" / f"{c}.svg").exists()}
    newest = max(Path(__file__).stat().st_mtime, (ROOT / "sign.scad").stat().st_mtime)
    changed = []
    for source in sources:
        done = OUT / f"{source.stem}.json"
        if (source.stem in rows and (OUT / f"{source.stem}.svg").exists()
                and done.stat().st_mtime > max(source.stat().st_mtime, newest)):
            continue
        print(source)
        rows[source.stem] = flatten(source) | {"frame": [0, 0, 1, 1]}
        changed.append(source.stem)
    write_index(rows)  # outline() in sign.scad reads the areas before their boxes exist
    for code in changed:
        rows[code]["frame"] = measure(code)
        (OUT / f"{code}.json").write_text(json.dumps(rows[code]))
    write_index(rows)


if __name__ == "__main__":
    main()
