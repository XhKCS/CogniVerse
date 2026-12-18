#!/usr/bin/env python3
"""Fetch the official CROHME 2019 convert2symLG package from the RIT archive.

Only the ZIP member ``evaluationTools/convert2symLG.zip`` is downloaded with an
HTTP Range request and extracted to ``.cache/phase1/official/lgeval/convert2symLG``.
The archive index (``reports/phase0/crohme_official_index.json``) provides the
member offset; no full 380 MB archive download is required.
"""

from __future__ import annotations

import argparse
import io
import json
import struct
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen
from zlib import decompress

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.cs.rit.edu/~dprl/data/TC11_package_CROHME2019.zip"
INDEX = ROOT / "reports/phase0/crohme_official_index.json"
DEFAULT_OUT = ROOT / ".cache/phase1/official/lgeval/convert2symLG"


def member_info() -> tuple[int, int]:
    if INDEX.is_file():
        data = json.loads(INDEX.read_text(encoding="utf-8"))
        for entry in data.get("relevant_entries", []):
            if entry.get("name") == "evaluationTools/convert2symLG.zip":
                return int(entry["local_header_offset"]), int(entry["compressed"])
    return 344033400, 15167


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    output = args.output.expanduser().resolve()
    if (output / "tex2symlg").is_file():
        print(f"convert2symLG already exists: {output}")
        return 0
    offset, compressed = member_info()
    request = Request(URL, headers={"Range": f"bytes={offset}-{offset + 65536}"})
    with urlopen(request, timeout=90) as response:
        packet = response.read()
    if packet[:4] != b"PK\x03\x04":
        raise SystemExit("Unexpected ZIP member header from RIT archive")
    name_len, extra_len = struct.unpack_from("<HH", packet, 26)
    method = struct.unpack_from("<H", packet, 8)[0]
    start = 30 + name_len + extra_len
    payload = packet[start : start + compressed]
    if method == 8:
        payload = decompress(payload, -15)
    elif method != 0:
        raise SystemExit(f"Unsupported ZIP compression method: {method}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        archive.extractall(output)
    print(f"extracted convert2symLG to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
