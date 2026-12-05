# ISO 7010 safety signs

Printable ISO 7010 safety signs generated with OpenSCAD from SVG artwork, each a
plate in the sign's colour with the artwork raised on top. All 332 signs of the
standard are here: safe condition (E), fire protection (F), mandatory (M),
prohibition (P) and warning (W).

![W012 electricity sign, rendered](docs/img/sign.png)

[Pick a sign and preview it in the browser](https://cameronbrooks11.github.io/iso-7010-signs/),
or build them locally:

    just fetch                  # download the artwork, once
    just build                  # every sign, into out/*.3mf
    just build -D width=50      # any parameter in sign.scad

For one sign, open `sign.scad` after a build and pick it by name in the
Customizer.

| Parameter | Default | What                                           |
| --------- | ------- | ---------------------------------------------- |
| `code`    | `W001`  | The sign, a dropdown of all 332 by name        |
| `width`   | 100 mm  | Width of the sign, 20 to 300                   |
| `plate`   | 2 mm    | Thickness of the plate, 0.4 to 6               |
| `raised`  | 0.6 mm  | Height of each raised colour, 0.2 to 3         |

Each 3MF holds the plate and one part per raised colour, each part stacked
`raised` higher than the one before. On a single-extruder printer, change
filament at the top of the plate (2 mm by default) and at the top of each
raised part but the last: a P sign prints white, then black from 2 mm, then red
from 2.6 mm, the red sitting on a band of black.

OpenSCAD's SVG import ignores colour, so `scripts/flatten.py` first rewrites each SVG
with every painted area as its own element and lists their colours in
`layers/index.scad`; `sign.scad` imports the areas by id and combines them in
paint order. The `schemes` list in `sign.scad` gives each category's plate
colour and its raised colours, bottom up.

To add a sign, add its row to `source/SOURCES.tsv` and run `just fetch`, add a
`<code>:Name` entry to the list on `code` in `sign.scad`, check its build, and
record its volumes with `python3 tests/check_3mf.py --record out/*.3mf`.

Needs OpenSCAD, Python 3 (the standard library only) and just. `just check` and
`just test` are the checks; `just images` renders the pictures here. `just
compare` checks each sign's colours against a render of its source by Inkscape,
mapped by ImageMagick, so it needs both; run it after adding signs or changing
`scripts/flatten.py`.

## The signs

### Safe condition (E): white on green

![The 73 safe condition signs](docs/img/gallery-E.png)

### Fire protection (F): white on red

![The 19 fire protection signs](docs/img/gallery-F.png)

### Mandatory (M): white on blue

![The 72 mandatory signs](docs/img/gallery-M.png)

### Prohibition (P): black on white, red ring and bar on top

![The 81 prohibition signs](docs/img/gallery-P.png)

### Warning (W): black on yellow

![The 87 warning signs](docs/img/gallery-W.png)

## Artwork

The SVGs are redrawings of the ISO 7010 signs from Wikimedia Commons, not files
issued by ISO, and all are public domain or CC0 but one; `source/SOURCES.tsv`
lists the licence and URL of each.
M002: [ISO 7010 M002.svg](https://commons.wikimedia.org/wiki/File:ISO_7010_M002.svg) by Mestigoit et al., CC BY-SA 3.0.

Wikimedia asks automated downloads to identify themselves, so
`just fetch <email or URL>` sends a contact.

## Licence

The code is MIT, in `LICENSE`. The artwork keeps its own licence, listed per file
in `source/SOURCES.tsv`.
