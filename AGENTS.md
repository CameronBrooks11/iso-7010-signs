# AGENTS.md

Instructions for AI coding agents working in this repository.

## Project

Printable ISO 7010 safety signs: `scripts/flatten.py` rewrites each Wikimedia SVG with
every painted area as its own element and indexes their colours, and
`sign.scad` extrudes a plate in the sign's colour with each raised colour
stacked on top, exported as one part per colour in a 3MF per sign.

## Stack

- **OpenSCAD**: `sign.scad`, built with `--enable=lazy-union` so each top-level
  part is its own 3MF object
- **Python 3** (stdlib only): the scripts in `scripts/`, and the tests
- **Inkscape** and **ImageMagick**: `just compare` only, to render the sources
- **topiary** 0.8.0: `.scad` formatting, 4-space indent in `.topiary/`
- **just**, **pre-commit** (gitleaks and whitespace hooks)

## Layout

```
sign.scad                  # the sign, parameters at the top with Customizer comments
scripts/flatten.py         # source/<code>.svg → layers/<code>.svg, one element per painted area, and layers/index.scad
scripts/render.py          # build every sign into a directory, in parallel; just build, and the checks' --all
scripts/fetch.py           # download missing sources, rewrite SHA256SUMS; just fetch
scripts/images.py          # the README pictures; just images
source/                    # downloaded artwork, SOURCES.tsv (licence, URL), SHA256SUMS
tests/check_3mf.py         # reads built 3MFs: parts, size, shape, cut-out; --all builds them first
tests/check_customizer.py  # the sign dropdown matches source/, labels intact
tests/compare_sources.py   # each sign's colours against an Inkscape render of its source; --all builds them first
tests/volumes.tsv          # each sign's plate and raised part volumes, checked to 0.5%
docs/gallery.scad          # signs in a grid; just images renders one per category
docs/img/                  # README pictures, rendered by just images
docs-site.yml              # the docs site: README as home page, sign.scad on a Model page
layers/, out/              # generated, ignored
```

## Commands

```sh
just check           # SHA256SUMS, topiary fmt-check, the Customizer sign list
just test            # build every sign to a temp dir and check each 3MF
just build           # every sign into out/; options pass to OpenSCAD
just fmt             # format the .scad files
just images          # re-render docs/img/
just compare         # each sign's colours against a render of its source; needs Inkscape and ImageMagick
just fetch           # download any SVG in SOURCES.tsv that is missing
```

Run `just check && just test` before committing. Each recipe is one command, or
calls a script in `scripts/`; logic goes in the script, not the justfile.

## Conventions

- `sign.scad` calls `base(code)` and `raised_part(code, k)` as separate
  top-level statements. Wrapping them in one module merges them into a single
  3MF object, which `just test` rejects.
- `palette` and `schemes` in `sign.scad` are the one place colours are defined.
  Each stays on one line of JSON-compatible literals: `scripts/flatten.py` and
  `tests/check_3mf.py` read them from there.
- Raised part k is the area of raised colour k or any colour above it, so a
  higher colour sits on the one below, as drawn, and prints on one extruder.
- A new category needs a row in `schemes`, a band in `FILL` in
  `tests/check_3mf.py` measured from its plates, and a gallery heading in the
  README.
- Re-run `just images` after a change that alters how a sign looks.
- Customizer labels drop parentheses and quotes, and a comma ends an entry:
  write "Drop – fall", not "Drop (fall)". `just check` compares each label
  with what `openscad --export-format param` reports.
- A new sign is a row in `source/SOURCES.tsv` plus `just fetch`, which
  rewrites `SHA256SUMS`, and a `<code>:Name` entry in the list on `code` in
  `sign.scad`. Run `just compare` and look at its build, then record its
  volumes: `python3 tests/check_3mf.py --record out/*.3mf`. The record only
  catches a later change; `just compare` is what catches a sign wrong from the
  start, as E009 was.
- A change to `scripts/flatten.py` that moves a recorded volume fails `just test`.
  Re-record only after looking at what moved, and say why in the commit.
- OpenSCAD's SVG import, as probed on 2026.10, ignores colour, `fill="none"`,
  clip paths and `fill-rule` (it fills even-odd), imports by id an element
  hidden with `display:none`, drops the stroke of a filled shape, fills a
  stroked path that is closed or whose ends meet, and joins the strokes of one
  path's subpaths even-odd, so overlapping strokes leave holes. `scripts/flatten.py`
  works around each, and its docstring says how. It also ignores
  `stroke-miterlimit`, which `scripts/flatten.py` does not work around. `$fn` in `sign.scad` sets how
  finely arcs are drawn; at 96 a circle drawn with arcs is within 0.1% of its
  area.

## Constraints

- Never edit, reformat or re-save a file in `source/`: the SVGs are kept byte
  for byte against `SHA256SUMS` (one has CRLF line endings), and are excluded
  from the whitespace hooks and line-ending normalization for that reason.
- Artwork must be public domain or CC0, with its licence and URL recorded in
  `SOURCES.tsv`; the one exception, M002 (CC BY-SA 3.0), is credited in the
  README. Never add files issued by ISO.
- Do not commit `layers/` or `out/`; the source reproduces them.
- Do not commit secrets or credentials.
- Do not add AI attribution to commits or PR descriptions — no co-author
  trailers, session links, or "generated with" footers.
- Do not let a check report success when it could not run.
