#!/usr/bin/env python3
"""Render the README pictures into docs/img/: one sign, and a gallery per category.

Run scripts/flatten.py first, as just does.
Usage: scripts/images.py
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "img"
COLUMNS, PITCH, WIDTH = 10, 110, 1600  # signs per row, mm between them, image pixels across


def openscad(*args):
    subprocess.run(["openscad", "--quiet", "--colorscheme=Tomorrow", *args], check=True)


def main():
    openscad("--enable=lazy-union", "-D", 'code="W012"', "--imgsize=900,700", "--camera=0,0,0,40,0,15,0",
             "--viewall", "--autocenter", "--projection=p", "-o", str(IMG / "sign.png"), str(ROOT / "sign.scad"))
    codes = sorted(svg.stem for svg in (ROOT / "source").glob("*.svg"))
    for category in sorted({code[0] for code in codes}):
        signs = [code for code in codes if code[0] == category]
        rows = (len(signs) + COLUMNS - 1) // COLUMNS
        # Ten 100 mm signs to a row, 1130 mm across with the margin; an
        # orthographic view at distance d shows 0.398 d of height.
        height = rows * PITCH + 30
        centre = (COLUMNS - 1) * PITCH / 2 + 50, (100 - (rows - 1) * PITCH) / 2
        listed = "[" + ",".join(f'"{code}"' for code in signs) + "]"
        openscad("-D", f"codes={listed}", f"--imgsize={WIDTH},{WIDTH * height // 1130}", "--projection=o",
                 f"--camera={centre[0]:g},{centre[1]:g},0,0,0,0,{height * 1000 // 398}",
                 "-o", str(IMG / f"gallery-{category}.png"), str(ROOT / "docs" / "gallery.scad"))


if __name__ == "__main__":
    main()
