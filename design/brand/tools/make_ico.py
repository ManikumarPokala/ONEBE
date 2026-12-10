#!/usr/bin/env python3
"""Pack the favicon PNGs into favicon.ico (PNG-in-ICO, supported by every current browser).

    python3 design/brand/tools/make_ico.py
"""

from __future__ import annotations

import struct
from pathlib import Path

FAVICON = Path(__file__).resolve().parents[1] / "favicon"
SIZES = [16, 32, 48]


def main() -> None:
    images = [(size, (FAVICON / "png" / f"favicon-{size}.png").read_bytes()) for size in SIZES]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries, data = b"", b""
    for size, png in images:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
        data += png
        offset += len(png)
    (FAVICON / "favicon.ico").write_bytes(header + entries + data)
    print(f"favicon/favicon.ico ({', '.join(str(s) for s in SIZES)} px)")


if __name__ == "__main__":
    main()
