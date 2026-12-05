#!/usr/bin/env python3
"""Check sign.scad's Customizer list: one entry per source SVG, each label shown as written.

Usage: check_customizer.py params.json  (from openscad --export-format param)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

parameters = json.loads(Path(sys.argv[1]).read_text())["parameters"]
shown = {o["value"]: o["name"] for p in parameters if p["name"] == "code" for o in p["options"]}
line = next(l for l in (ROOT / "sign.scad").read_text(encoding="utf-8").splitlines() if l.startswith("code ="))
written = dict(entry.strip().split(":", 1) for entry in re.search(r"//\s*\[(.*)\]\s*$", line)[1].split(","))
sources = {svg.stem for svg in (ROOT / "source").glob("*.svg")}

problems = [f"{code}: in source/ but not in the Customizer list" for code in sorted(sources - shown.keys())]
problems += [f"{code}: in the Customizer list but not in source/" for code in sorted(shown.keys() - sources)]
# The Customizer drops some characters, such as parentheses and quotes.
problems += [f"{code}: label {written[code]!r} shows as {shown.get(code)!r}" for code in written if written[code] != shown.get(code)]
for problem in problems:
    print(problem)
sys.exit(1 if problems else 0)
