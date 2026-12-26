"""Compare declared channels in single-part scanline OpenEXR headers."""
import argparse
import io
import json
import struct
import sys
from pathlib import Path

MAGIC = 20000630
HEADER_LIMIT = 16 * 1024 * 1024
PIXEL_TYPES = {0: "UINT", 1: "HALF", 2: "FLOAT"}


class Invalid(ValueError):
    pass


def exact(stream, n):
    value = stream.read(n)
    if len(value) != n:
        raise Invalid("truncated header")
    return value


def cstring(stream, limit):
    buf = bytearray()
    for _ in range(limit + 1):
        c = exact(stream, 1)
        if c == b"\0":
            return bytes(buf)
        buf += c
    raise Invalid("name too long")


def channel_list(payload, name_limit):
    stream = io.BytesIO(payload)
    result = {}
    while True:
        name = cstring(stream, name_limit)
        if not name:
            if stream.read(1) or not result:
                raise Invalid("empty or trailing channel list data")
            return result
        try:
            name = name.decode("utf-8")
        except UnicodeDecodeError as e:
            raise Invalid("unsupported non-UTF-8 channel name") from e
        if name in result:
            raise Invalid("duplicate channel")
        p, linear, reserved, x, y = struct.unpack("<iB3sii", exact(stream, 16))
        if p not in PIXEL_TYPES or linear not in (0, 1) or reserved != b"\0"*3 or x < 1 or y < 1:
            raise Invalid("invalid channel descriptor")
        result[name] = {"type": PIXEL_TYPES[p], "x_sampling": x,
                        "y_sampling": y, "p_linear": bool(linear)}


def read_channels(path):
    with Path(path).open("rb") as file:
        magic, version = struct.unpack("<II", exact(file, 8))
        if magic != MAGIC:
            raise Invalid("not OpenEXR")
        # v2 single-part scanline; accept only the long-name flag.
        if version & 255 != 2 or version & ~0x4ff:
            raise Invalid("unsupported EXR version or layout (scanline single-part only)")
        limit = 255 if version & 0x400 else 31
        # Read only bounded header data; no pixel decoding or offset-table inspection.
        names = set()
        channels = None
        while True:
            name = cstring(file, limit)
            if file.tell() > HEADER_LIMIT:
                raise Invalid("header too large")
            if not name:
                break
            kind = cstring(file, 31)
            n, = struct.unpack("<i", exact(file, 4))
            if not kind or n < 0 or file.tell() + n > HEADER_LIMIT:
                raise Invalid("invalid attribute length or header too large")
            if name in names:
                raise Invalid("duplicate header attribute")
            names.add(name)
            payload = exact(file, n)
            if name == b"channels":
                if kind != b"chlist":
                    raise Invalid("channels attribute has wrong type")
                channels = channel_list(payload, limit)
        if channels is None:
            raise Invalid("missing channels attribute")
        return channels


def compare(reference, candidate):
    return {"missing": sorted(reference.keys()-candidate.keys()),
            "extra": sorted(candidate.keys()-reference.keys()),
            "changed": {k: {"expected": reference[k], "actual": candidate[k]}
                        for k in sorted(reference.keys() & candidate.keys())
                        if reference[k] != candidate[k]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference")
    parser.add_argument("candidates", nargs="+")
    args = parser.parse_args()
    try:
        reference = read_channels(args.reference)
    except (Invalid, OSError) as e:
        print(json.dumps({"reference_error": str(e)}))
        return 2
    reports = []
    code = 0
    for path in args.candidates:
        try:
            changes = compare(reference, read_channels(path))
            if any(changes.values()):
                code = max(code, 1)
            reports.append({"path": path, **changes})
        except (Invalid, OSError) as e:
            code = 2
            reports.append({"path": path, "error": str(e)})
    print(json.dumps({"reference_channels": reference, "candidates": reports}, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
