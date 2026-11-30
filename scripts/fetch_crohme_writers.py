#!/usr/bin/env python3
"""Download the pinned TrainINKML member from RIT, or reuse a captured ZIP range."""

import argparse
import hashlib
import struct
from pathlib import Path
from urllib.request import Request, urlopen
from zlib import decompress

URL = "https://www.cs.rit.edu/~dprl/data/TC11_package_CROHME2019.zip"
START, END, TOTAL = 15653247, 38006112, 381671483
EXPECTED_MEMBER = b"CROHME2013_data/TrainINKML.zip"
EXPECTED_SHA = "1faaeed5ee84573eba3efe0031eb2b0e3132acc2d8e0f9c2ca67b1040c8700c1"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("data/raw/crohme2013-train-inkml.zip")
    )
    parser.add_argument(
        "--range-file", type=Path, help="Captured official HTTP range, if available."
    )
    args = parser.parse_args()
    if args.output.exists():
        digest = hashlib.sha256(args.output.read_bytes()).hexdigest()
        if digest != EXPECTED_SHA:
            raise ValueError(f"Existing file has a different SHA256: {args.output}")
        print(f"{digest}  {args.output} (verified existing file)")
        return
    if args.range_file:
        packet = args.range_file.read_bytes()
    else:
        request = Request(URL, headers={"Range": f"bytes={START}-{END}"})
        with urlopen(request, timeout=60) as response:
            if (
                response.status != 206
                or response.headers["Content-Range"] != f"bytes {START}-{END}/{TOTAL}"
            ):
                raise ValueError("RIT did not return the expected ZIP member range")
            packet = response.read(END - START + 2)
    if len(packet) != END - START + 1 or packet[:4] != b"PK\x03\x04":
        raise ValueError("Invalid ZIP local member range")
    method = struct.unpack_from("<H", packet, 8)[0]
    name_len, extra_len = struct.unpack_from("<HH", packet, 26)
    if method != 8 or packet[30 : 30 + name_len] != EXPECTED_MEMBER:
        raise ValueError("Unexpected ZIP member")
    member = decompress(packet[30 + name_len + extra_len :], -15)
    digest = hashlib.sha256(member).hexdigest()
    if digest != EXPECTED_SHA:
        raise ValueError("TrainINKML ZIP content differs from the pinned SHA256")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as file:
        file.write(member)
    print(f"{digest}  {args.output}")


if __name__ == "__main__":
    main()
