# ISO 7010 warning signs

Printable warning signs generated with OpenSCAD from SVG artwork: a yellow plate
with the black artwork raised on top.

![W012 electricity sign, rendered](docs/img/sign.png)

    just fetch                  # download the artwork, once
    just build                  # every sign, into out/*.3mf
    just build -D width=50      # any parameter in sign.scad

For one sign, open `sign.scad` after a build and pick it by name in the
Customizer.

| Parameter | Default | What                                           |
| --------- | ------- | ---------------------------------------------- |
| `code`    | `W001`  | The sign, a dropdown of all 87 by name         |
| `width`   | 100 mm  | Width of the sign, 20 to 300                   |
| `plate`   | 2 mm    | Thickness of the yellow plate, 0.4 to 6        |
| `raised`  | 0.6 mm  | Height of the black artwork above it, 0.2 to 3 |

Each 3MF holds the plate and the artwork as two coloured parts. On a
single-extruder printer, change filament at the height of the plate (2 mm by
default).

`flatten.py` cuts the yellow out of each SVG first, because OpenSCAD's import
ignores colour. To add a sign, put its SVG in `source/`, add it to the list on
`code` in `sign.scad`, check its build, and record its volumes with
`python3 tests/check_3mf.py --record out/*.3mf`.

Needs OpenSCAD, Inkscape, Python 3 and just. `just check` and `just test` are
the checks; `just images` renders the pictures here.

## The signs

![All 87 signs](docs/img/gallery.png)

## Artwork

The SVGs are public domain or CC0 redrawings of the ISO 7010 signs from Wikimedia
Commons, not files issued by ISO. `source/SOURCES.tsv` lists the licence and URL
of each. Wikimedia asks automated downloads to identify themselves, so
`just fetch <email or URL>` sends a contact.

## Licence

The code is MIT, in `LICENSE`. The artwork keeps its own licence, listed per file
in `source/SOURCES.tsv`.
