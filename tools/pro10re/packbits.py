"""PackBits run-length coding as used in Canon BJ raster data.

Control byte n (signed):
  0..127    copy the next n+1 bytes literally
  -127..-1  repeat the next byte 1-n times
  -128      no-op (Canon multi-raster blocks use 0x80 as a line terminator)
"""

from __future__ import annotations


def decode(data: bytes, stop_at_0x80: bool = False) -> tuple[bytes, int]:
    """Decode PackBits data.

    Returns (decoded bytes, number of input bytes consumed). With
    stop_at_0x80, decoding stops after the first 0x80 control byte, which is how
    lines are delimited inside an ESC (F multi-raster block.
    """
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        i += 1
        if c == 0x80:
            if stop_at_0x80:
                break
            continue
        if c < 0x80:
            count = c + 1
            out += data[i:i + count]
            i += count
        else:
            count = 257 - c
            if i < n:
                out += bytes([data[i]]) * count
            i += 1
    return bytes(out), i


def encode(data: bytes) -> bytes:
    """Encode data with PackBits (runs of 2+ are packed, as Gutenprint does)."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        # Measure a run starting at i.
        run = 1
        while i + run < n and run < 128 and data[i + run] == data[i]:
            run += 1
        if run >= 2:
            out.append(257 - run)
            out.append(data[i])
            i += run
            continue
        # Literal stretch: until the next run of 2+ or 128 bytes.
        start = i
        i += 1
        while i < n and i - start < 128:
            if i + 1 < n and data[i] == data[i + 1]:
                break
            i += 1
        out.append(i - start - 1)
        out += data[start:i]
    return bytes(out)
