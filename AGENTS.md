# AGENTS.md

Instructions for AI coding agents working in this repository.

## Project

Printable ISO 7010 warning signs: `flatten.py` cuts the yellow out of each
Wikimedia SVG with Inkscape, and `sign.scad` extrudes a yellow plate with the
black artwork raised on top, exported as a two-part 3MF per sign.

## Stack

- **OpenSCAD**: `sign.scad`, built with `--enable=lazy-union` so each top-level
  part is its own 3MF object
- **Inkscape** and **Python 3** (stdlib only): `flatten.py`
- **topiary** 0.8.0: `.scad` formatting, 4-space indent in `.topiary/`
- **just**, **pre-commit** (gitleaks and whitespace hooks)

## Layout

```
sign.scad                  # the sign, parameters at the top with Customizer comments
flatten.py                 # source/<code>.svg → black/<code>.svg, black area only
source/                    # downloaded artwork, SOURCES.tsv (licence, URL), SHA256SUMS
tests/check_3mf.py         # reads built 3MFs: parts, size, shape, cut-out
tests/check_customizer.py  # the sign dropdown matches source/, labels intact
tests/volumes.tsv          # each sign's plate and artwork volume, checked to 0.5%
docs/gallery.scad          # every sign in a grid, for the README
docs/img/                  # README pictures, rendered by just images
black/, out/               # generated, ignored
```

## Commands

```sh
just check           # SHA256SUMS, topiary fmt-check, the Customizer sign list
just test            # build every sign to a temp dir and check each 3MF
just build           # every sign into out/; options pass to OpenSCAD
just fmt             # format the .scad files
just images          # re-render docs/img/
just fetch           # download any SVG in SOURCES.tsv that is missing
```

Run `just check && just test` before committing.

## Conventions

- `sign.scad` calls `yellow(code)` and `black(code)` as separate top-level
  statements. Wrapping them in one module merges them into a single 3MF
  object, which `just test` rejects.
- Re-run `just images` after a change that alters how a sign looks.
- Customizer labels drop parentheses and quotes, and a comma ends an entry:
  write "Drop – fall", not "Drop (fall)". `just check` compares each label
  with what `openscad --export-format param` reports.
- A new sign is a row in `source/SOURCES.tsv` plus `just fetch`, which
  rewrites `SHA256SUMS`, and a `Wnnn:Name` entry in the list on `code` in
  `sign.scad`. Look at its build, then record its volumes:
  `python3 tests/check_3mf.py --record out/*.3mf`.
- A change to `flatten.py` that moves a recorded volume fails `just test`.
  Re-record only after looking at what moved, and say why in the commit.

## Constraints

- Never edit, reformat or re-save a file in `source/`: the SVGs are kept byte
  for byte against `SHA256SUMS` (one has CRLF line endings), and are excluded
  from the whitespace hooks and line-ending normalization for that reason.
- Artwork must be public domain or CC0, with its licence and URL recorded in
  `SOURCES.tsv`. Never add files issued by ISO.
- Do not commit `black/` or `out/`; the source reproduces them.
- Do not commit secrets or credentials.
- Do not add AI attribution to commits or PR descriptions — no co-author
  trailers, session links, or "generated with" footers.
- Do not let a check report success when it could not run.
