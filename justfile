set shell := ["bash", "-euo", "pipefail", "-c"]

# Show the recipes
default:
    @just --list

# Split each source SVG into layers/, one file per printed colour, skipping those already done
flatten:
    for svg in source/*.svg; do \
        target="layers/$(basename "$svg" .svg)-0.svg"; \
        [ "$target" -nt "$svg" ] && [ "$target" -nt flatten.py ] && [ "$target" -nt sign.scad ] && continue; \
        echo "$svg"; \
        python3 flatten.py "$svg" layers; \
    done

# Build every sign into out/, passing any options to OpenSCAD: just build -D width=50
build *options: flatten
    mkdir -p out
    for svg in source/*.svg; do \
        code=$(basename "$svg" .svg); \
        echo "$code"; \
        openscad --quiet --enable=lazy-union -D "code=\"$code\"" {{options}} -o "out/$code.3mf" sign.scad; \
    done

# Download the missing source SVGs, optionally giving Wikimedia an email or URL as contact
fetch contact='':
    while IFS=$'\t' read -r code licence url; do \
        [ -f "source/$code.svg" ] && continue; \
        echo "$code"; \
        curl {{ if contact == '' { '' } else { '--user-agent ' + quote('iso-7010-signs/1.0 (' + contact + ')') } }} --fail --silent --show-error --connect-timeout 20 --remove-on-error -o "source/$code.svg" "$url"; \
        sleep 5; \
    done < source/SOURCES.tsv
    sha256sum source/*.svg > source/SHA256SUMS

# Format the .scad files
fmt:
    git ls-files '*.scad' | xargs topiary format

# Check the .scad formatting without changing it
fmt-check:
    git ls-files '*.scad' | xargs -n1 topiary format --check

# Check the source SVGs against their checksums, the formatting, and the Customizer's sign list
check: fmt-check
    #!/usr/bin/env bash
    set -euo pipefail
    sha256sum --check --quiet source/SHA256SUMS
    params=$(mktemp --suffix=.json)
    trap 'rm "$params"' EXIT
    openscad --export-format param -o "$params" sign.scad
    python3 tests/check_customizer.py "$params"

# Build every sign into a directory, with sign.scad's defaults
_render dir: flatten
    for svg in source/*.svg; do \
        code=$(basename "$svg" .svg); \
        openscad --quiet --hardwarnings --enable=lazy-union -D "code=\"$code\"" -o "{{dir}}/$code.3mf" sign.scad; \
    done

# Build every sign and check its parts, size, shape, cut-out and volumes
test:
    #!/usr/bin/env bash
    set -euo pipefail
    dir=$(mktemp -d)
    trap 'rm -r "$dir"' EXIT
    just _render "$dir"
    python3 tests/check_3mf.py "$dir"/*.3mf
    echo "$(ls "$dir" | wc -l) signs checked"

# Build every sign and compare its colours with a render of its source; needs ImageMagick
compare:
    #!/usr/bin/env bash
    set -euo pipefail
    dir=$(mktemp -d)
    trap 'rm -r "$dir"' EXIT
    just _render "$dir"
    python3 tests/compare_sources.py "$dir"/*.3mf

# Render the README pictures into docs/img/: one sign, and a gallery per category
images: flatten
    #!/usr/bin/env bash
    set -euo pipefail
    openscad --quiet --enable=lazy-union -D 'code="W012"' --imgsize=900,700 --camera=0,0,0,40,0,15,0 --viewall --autocenter --projection=p --colorscheme=Tomorrow -o docs/img/sign.png sign.scad
    for category in $(ls source/*.svg | xargs -n1 basename | cut -c1 | sort -u); do
        codes=$(ls source/"$category"*.svg | xargs -n1 basename -s .svg)
        rows=$(( ($(echo "$codes" | wc -l) + 9) / 10 ))
        # Ten 100 mm signs to a row at a 110 mm pitch, 1130 mm across with the
        # margin; an orthographic view at distance d shows 0.398 d of height.
        height=$(( rows * 110 + 30 ))
        openscad --quiet -D "codes=[$(echo "$codes" | sed 's/.*/"&"/' | paste -sd,)]" \
            --imgsize=1600,$(( 1600 * height / 1130 )) --projection=o --colorscheme=Tomorrow \
            --camera=545,$(( (100 - (rows - 1) * 110) / 2 )),0,0,0,0,$(( height * 1000 / 398 )) \
            -o "docs/img/gallery-$category.png" docs/gallery.scad
    done
