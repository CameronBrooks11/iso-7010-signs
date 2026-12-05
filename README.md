# ISO 7010 warning signs

Printable warning signs generated with OpenSCAD from SVG artwork: a yellow plate
with the black artwork raised on top.

    just fetch                  # download the artwork, once
    just build                  # every sign, into out/*.3mf
    just build -D width=50      # any parameter in sign.scad

For one sign, open `sign.scad` after a build and set `code` in the Customizer.

Each 3MF holds the plate and the artwork as two coloured parts. On a
single-extruder printer, change filament at the height of the plate (2 mm by
default).

`flatten.py` cuts the yellow out of each SVG first, because OpenSCAD's import
ignores colour. To add a sign, put its SVG in `source/`.

Needs OpenSCAD, Inkscape, Python 3 and just.

## Artwork

The SVGs are public domain or CC0 redrawings of the ISO 7010 signs from Wikimedia
Commons, not files issued by ISO. `source/SOURCES.tsv` lists the licence and URL
of each. Wikimedia asks automated downloads to identify themselves, so
`just fetch <email or URL>` sends a contact.
