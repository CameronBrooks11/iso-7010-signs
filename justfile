set shell := ["bash", "-euo", "pipefail", "-c"]

# Show the recipes
default:
    @just --list

# Prepare each source SVG for OpenSCAD in layers/, skipping those already done
flatten:
    python3 scripts/flatten.py source/*.svg

# Build every sign into out/, passing any options to OpenSCAD: just build -D width=50
build *options: flatten
    python3 scripts/render.py out {{ options }}

# Download the missing source SVGs, optionally giving Wikimedia an email or URL as contact
fetch contact='':
    python3 scripts/fetch.py {{ quote(contact) }}

# Format the .scad files
fmt:
    git ls-files '*.scad' | xargs topiary format

# Check the .scad formatting without changing it
fmt-check:
    git ls-files '*.scad' | xargs -n1 topiary format --check

# Check the source SVGs against their checksums, the formatting, and the Customizer's sign list
check: fmt-check
    sha256sum --check --quiet source/SHA256SUMS
    python3 tests/check_customizer.py

# Build every sign and check its parts, size, shape, cut-out and volumes
test: flatten
    python3 tests/check_3mf.py --all

# Build every sign and compare its colours with a render of its source; needs Inkscape and ImageMagick
compare: flatten
    python3 tests/compare_sources.py --all

# Render the README pictures into docs/img/: one sign, and a gallery per category
images: flatten
    python3 scripts/images.py
