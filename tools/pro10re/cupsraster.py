"""Write CUPS raster (version 3, uncompressed, big-endian) for testing the filter.

Only what rastertopro10 reads is filled in: resolution, page size, width,
height, bits, bytes per line, colour order and space.
"""

from __future__ import annotations

import struct

import numpy as np

CUPS_CSPACE_RGB = 1
HEADER_SIZE = 1796


def page_header(img: np.ndarray, page_pt: tuple[int, int], dpi: int = 300,
                bbox: tuple[float, float, float, float] | None = None, name: str = "") -> bytes:
    """bbox: the imaging box (left, bottom, right, top, points) when the image covers
    only that, as Ghostscript renders for a PPD with margins."""
    h, w = img.shape[:2]
    hdr = bytearray(HEADER_SIZE)
    def put(off, fmt, *v):
        struct.pack_into(">" + fmt, hdr, off, *v)
    put(276, "II", dpi, dpi)                       # HWResolution
    put(340, "I", 1)                               # NumCopies
    put(352, "II", *page_pt)                       # PageSize (points)
    put(372, "IIIIII", w, h, 0, 8, 24, w * 3)      # Width, Height, MediaType, bits/colour, bits/pixel, bytes/line
    put(396, "II", 0, CUPS_CSPACE_RGB)             # chunked, RGB
    put(420, "I", 3)                               # cupsNumColors
    put(428, "ff", *page_pt)                       # cupsPageSize
    if bbox:
        put(284, "IIII", *(round(v) for v in bbox))  # ImagingBoundingBox
        put(312, "II", round(bbox[0]), round(bbox[1]))   # Margins
        put(436, "ffff", *bbox)                   # cupsImagingBBox
    hdr[HEADER_SIZE - 64:HEADER_SIZE - 64 + len(name)] = name.encode()   # cupsPageSizeName
    return bytes(hdr)


def raster(pages: list[tuple], dpi: int = 300) -> bytes:
    """pages: (H x W x 3 uint8 image, (width, height) in points[, bbox[, size name]])
    -> a raster stream, every page at dpi."""
    out = bytearray(b"RaS3")
    for img, pt, *more in pages:
        out += page_header(img, pt, dpi=dpi, bbox=more[0] if more else None,
                           name=more[1] if len(more) > 1 else "")
        out += np.ascontiguousarray(img, np.uint8).tobytes()
    return bytes(out)
