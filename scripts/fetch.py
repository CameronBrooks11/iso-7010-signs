#!/usr/bin/env python3
"""Download each SVG listed in source/SOURCES.tsv that source/ lacks, then
rewrite source/SHA256SUMS.

Wikimedia asks automated downloads to identify themselves, so a contact, an
email or a URL, goes into the User-Agent when given. Stops at the first failed
download, leaving no partial file and the checksums as they were.
Usage: scripts/fetch.py [contact]
"""
import hashlib
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "source"
PAUSE = 5  # seconds between downloads


def main():
    contact = sys.argv[1] if len(sys.argv) > 1 else ""
    headers = {"User-Agent": f"iso-7010-signs/1.0 ({contact})"} if contact else {}
    for line in (SOURCE / "SOURCES.tsv").read_text(encoding="utf-8").splitlines():
        code, _licence, url = line.split("\t")
        target = SOURCE / f"{code}.svg"
        if target.exists():
            continue
        print(code, flush=True)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as response:
                data = response.read()
        except OSError as error:  # urllib's HTTP and network errors
            sys.exit(f"{code}: {error}")
        target.write_bytes(data)
        time.sleep(PAUSE)
    sums = "".join(f"{hashlib.sha256(svg.read_bytes()).hexdigest()}  source/{svg.name}\n"
                   for svg in sorted(SOURCE.glob("*.svg")))
    (SOURCE / "SHA256SUMS").write_text(sums)


if __name__ == "__main__":
    main()
