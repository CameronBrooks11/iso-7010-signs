set shell := ["bash", "-euo", "pipefail", "-c"]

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
