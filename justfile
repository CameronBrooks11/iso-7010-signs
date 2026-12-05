set shell := ["bash", "-euo", "pipefail", "-c"]

# Build every sign into out/, passing any options to OpenSCAD: just build -D width=50
build *options:
    mkdir -p out
    for svg in source/*.svg; do \
        code=$(basename "$svg" .svg); \
        echo "$code"; \
        python3 flatten.py "$svg" "black/$code.svg"; \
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

# Check the source SVGs against their recorded checksums
check:
    sha256sum --check --quiet source/SHA256SUMS
