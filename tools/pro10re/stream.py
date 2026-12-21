"""Tokenizer and decoder for Canon BJ raster ("BJRaster3") print jobs.

Framing, as used by Gutenprint's print-canon.c (verify against PRO-10 captures):

  ESC ( <cmd> <len16 LE> <len bytes>   most commands, including raster data
  ESC ( N <len32 LE> <len bytes>       PRO-10 (not in Gutenprint): 32-bit-length wrapper;
                                        payload byte 0 is a sub-command ('F' = raster block)
  ESC [ <cmd> <len16 LE> <len bytes>   ESC [K = reset / enter control mode
  ESC @                                 end of job
  BJLSTART\\n ... BJLEND\\n              plain-text control block (after ESC [K 00 1f)
  <?xml ...> ... </root>                IVEC XML job control (newer Canon drivers)
  0x0c                                  form feed: end of page
  0x0d                                  carriage return after each ESC (A line

Raster data comes in one of two layouts:
  single-line  ESC (A <channel letter> <PackBits line> then CR; ESC (e <n BE> skips n lines
  multi-line   ESC (I 01, ESC (J <lines per block>, ESC (L <channel letters>, then
               ESC (F blocks: one per channel in ESC (L order, each holding
               <lines per block> PackBits lines, each terminated by 0x80.
               In this mode ESC (e counts whole blocks, not lines (Gutenprint
               divides the top margin by lines per block; PRO-10 captures
               confirm it, for the top margin and blank bands mid-page).

Pixel formats come from the ESC (t slots: <info> <?> <levels>, where info
bits 0-4 are bits per pixel and bit 5 (0x20) means "packed": several pixels
in one byte (Gutenprint: 5 pixels of 3 levels, or 3 pixels of 5 or 6 levels,
as base-<levels> digits, first pixel most significant).

PRO-10 "24 00 06" (3 pixels, 6 levels) is NOT base-6: Canon sends codes up to
237. Bits 0-4 hold three base-3 digits, one per pixel (first pixel most
significant), and bits 7, 6, 5 each add 3 to pixels 0, 1, 2: level = 3 * flag +
digit, 0..5. That is 6 x 6 x 6 = 216 codes; bits 0-4 above 26 never occur
(none in 90 million captured bytes). See docs/protocol/README.md.

Everything here is a hypothesis taken from Gutenprint until a PRO-10 capture
confirms it; record confirmations in docs/protocol/.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import packbits

ESC = 0x1B

# Command names from Gutenprint's print-canon.c comments. "?" = not understood.
ESC_PAREN_NAMES = {
    "$": "SetDuplex",
    "A": "RasterLine",
    "F": "RasterBlock",
    "N": "LongCommand (32-bit length)",
    "I": "MultiRasterEnable",
    "J": "MultiRasterLinesPerBlock",
    "L": "MultiRasterChannelOrder",
    "M": "ESC(M ?",
    "P": "ESC(P media/page format?",
    "S": "ESC(S ?",
    "T": "SetCartridge",
    "a": "SetPageMode",
    "b": "SetDataCompression",
    "c": "SetColor",
    "d": "SetResolution",
    "e": "AdvancePaper",
    "g": "SetPageMargins",
    "l": "SetTray",
    "m": "SetPrintMode",
    "p": "SetPageMargins2",
    "q": "SetPageID",
    "r": "ESC(r X72/direction?",
    "s": "ESC(s ?",
    "t": "SetImage (ink format)",
    "u": "ESC(u duplex long side?",
    "v": "ESC(v ?",
    "w": "ESC(w ?",
}

ESC_BRACKET_NAMES = {"K": "Reset/ControlMode"}


@dataclass
class Token:
    offset: int
    kind: str  # "esc(", "esc[", "esc@", "bjl", "xml", "ff", "cr", "bytes", "truncated"
    cmd: str = ""
    data: bytes = b""
    text: str = ""

    @property
    def name(self) -> str:
        if self.kind == "esc(":
            return f"ESC ({self.cmd} " + ESC_PAREN_NAMES.get(self.cmd, "UNKNOWN")
        if self.kind == "esc[":
            return f"ESC [{self.cmd} " + ESC_BRACKET_NAMES.get(self.cmd, "UNKNOWN")
        return {
            "esc@": "ESC @ EndJob",
            "bjl": "BJL text",
            "xml": "XML (IVEC?)",
            "ff": "FormFeed",
            "cr": "CR",
            "bytes": "unframed bytes",
            "truncated": "TRUNCATED",
        }.get(self.kind, self.kind)

    @property
    def is_raster(self) -> bool:
        return self.kind == "esc(" and (self.cmd in ("A", "F") or self.block_payload is not None)

    @property
    def block_payload(self) -> bytes | None:
        """Line data of a multi-raster block: ESC (F, or ESC (N with sub-command 'F'."""
        if self.kind != "esc(":
            return None
        if self.cmd == "F":
            return self.data
        if self.cmd == "N" and self.data[:1] == b"F":
            return self.data[1:]
        return None

    def signature(self) -> tuple:
        """Identity for diffing: raster payloads are reduced to their channel."""
        if self.cmd == "A" and self.kind == "esc(":
            return (self.kind, "A", self.data[:1])
        if self.block_payload is not None:
            return (self.kind, "F")
        return (self.kind, self.cmd, self.data, self.text)


_XML_ROOT = re.compile(rb"<\?xml[^>]*\?>\s*<([A-Za-z_][\w:.-]*)")


def tokenize(buf: bytes) -> list[Token]:
    toks: list[Token] = []
    i, n = 0, len(buf)
    while i < n:
        b = buf[i]
        if b == ESC and i + 1 < n:
            nb = buf[i + 1]
            if nb in (0x28, 0x5B):  # "(" or "["
                if i + 5 > n:
                    toks.append(Token(i, "truncated", data=buf[i:]))
                    break
                cmd = chr(buf[i + 2])
                kind = "esc(" if nb == 0x28 else "esc["
                # ESC (N carries a 32-bit length (PRO-10 captures); all others 16-bit.
                hdr = 7 if (kind == "esc(" and cmd == "N") else 5
                if i + hdr > n:
                    toks.append(Token(i, "truncated", cmd=cmd, data=buf[i:]))
                    break
                ln = int.from_bytes(buf[i + 3:i + hdr], "little")
                end = i + hdr + ln
                if end > n:
                    toks.append(Token(i, "truncated", cmd=cmd, data=buf[i:]))
                    break
                toks.append(Token(i, kind, cmd=cmd, data=buf[i + hdr:end]))
                i = end
                continue
            if nb == 0x40:
                toks.append(Token(i, "esc@"))
                i += 2
                continue
        if buf.startswith(b"BJLSTART", i):
            end = buf.find(b"BJLEND", i)
            end = n if end < 0 else end + len(b"BJLEND")
            if end < n and buf[end] == 0x0A:
                end += 1
            toks.append(Token(i, "bjl", text=buf[i:end].decode("latin-1")))
            i = end
            continue
        if buf.startswith(b"<?xml", i):
            m = _XML_ROOT.match(buf, i)
            end = -1
            if m:
                close = b"</" + m.group(1) + b">"
                end = buf.find(close, i)
                if end >= 0:
                    end += len(close)
            if end < 0:
                nxt = buf.find(bytes([ESC]), i)
                end = n if nxt < 0 else nxt
            toks.append(Token(i, "xml", text=buf[i:end].decode("utf-8", "replace")))
            i = end
            continue
        if b == 0x0C:
            toks.append(Token(i, "ff"))
            i += 1
            continue
        if b == 0x0D:
            toks.append(Token(i, "cr"))
            i += 1
            continue
        # Unframed run up to the next byte we know how to frame.
        j = i + 1
        while j < n and buf[j] not in (ESC, 0x0C, 0x0D) and not buf.startswith(b"BJLSTART", j) \
                and not buf.startswith(b"<?xml", j):
            j += 1
        toks.append(Token(i, "bytes", data=buf[i:j]))
        i = j
    return toks


def decode_args(tok: Token) -> dict:
    """Decode the arguments of the commands whose layout Gutenprint documents."""
    d = tok.data
    if tok.kind == "esc[" and tok.cmd == "K" and len(d) >= 2:
        return {"mode": {0x0F: "reset", 0x1F: "control-mode"}.get(d[1], f"0x{d[1]:02x}")}
    if tok.kind != "esc(":
        return {}
    c = tok.cmd
    if c == "d" and len(d) >= 4:
        return {"ydpi": int.from_bytes(d[0:2], "big"), "xdpi": int.from_bytes(d[2:4], "big")}
    if c == "e":
        return {"lines": int.from_bytes(d, "big")}
    if c == "t" and d:
        if d[0] == 0x80 and (len(d) - 3) % 3 == 0:
            inks = []
            for k in range(3, len(d), 3):
                info, mid, levels = d[k], d[k + 1], d[k + 2]
                inks.append({"bits": info & 0x1F, "packed": bool(info & 0x20),
                             "mid": mid, "levels": levels})
            return {"extended": True, "hdr": d[1:3].hex(" "), "inks": inks}
        return {"extended": False}
    if c == "L":
        return {"order": d.decode("latin-1")}
    if c == "J" and d:
        return {"lines_per_block": d[0]}
    if c == "I" and d:
        return {"enable": d[0]}
    if c == "q" and d:
        return {"page_id": d[0]}
    if c == "A" and d:
        return {"channel": chr(d[0]), "bytes": len(d) - 1}
    if c == "F":
        return {"bytes": len(d)}
    if c == "N" and d:
        return {"sub": chr(d[0]), "bytes": len(d) - 1}
    return {}


@dataclass
class Page:
    index: int
    # channel letter -> {y: decoded line bytes}
    lines: dict[str, dict[int, bytes]] = field(default_factory=dict)
    height: int = 0

    def put(self, ch: str, y: int, line: bytes) -> None:
        self.lines.setdefault(ch, {})
        prev = self.lines[ch].get(y)
        if prev is not None and line:
            # Same line written twice (e.g. a second pass): OR the dots together.
            m = max(len(prev), len(line))
            a, b = prev.ljust(m, b"\0"), line.ljust(m, b"\0")
            line = bytes(x | z for x, z in zip(a, b))
        self.lines[ch][y] = line
        self.height = max(self.height, y + 1)


@dataclass
class Job:
    tokens: list[Token]
    pages: list[Page]
    channel_order: str = ""
    lines_per_block: int = 0
    ink_formats: list[dict] = field(default_factory=list)
    resolution: tuple[int, int] | None = None
    warnings: list[str] = field(default_factory=list)

    def formats_for(self) -> dict[str, "PixFmt"]:
        """Best guess at the pixel format of each channel.

        ESC (t has a fixed number of ink slots whose layout varies by printer
        family. Gutenprint builds the ESC (L channel order from the non-empty
        slots in slot order, so the k-th non-empty slot is taken to be the k-th
        channel in ESC (L. Consistent with every PRO-10 capture so far.
        """
        used = [f for f in self.ink_formats if f["bits"]]
        if self.channel_order and len(used) == len(self.channel_order):
            return {ch: PixFmt.from_slot(f) for ch, f in zip(self.channel_order, used)}
        return {}

    def bits_for(self) -> dict[str, int]:
        return {ch: f.bits for ch, f in self.formats_for().items()}


def parse(buf: bytes) -> Job:
    toks = tokenize(buf)
    job = Job(tokens=toks, pages=[])
    page = Page(0)
    y = 0
    block_index = 0
    multiraster = False
    for t in toks:
        if t.kind == "truncated":
            job.warnings.append(f"truncated command at offset {t.offset}")
        if t.kind == "ff":
            if page.lines:
                job.pages.append(page)
            page = Page(len(job.pages))
            y = 0
            block_index = 0
            continue
        if t.kind != "esc(":
            continue
        a = decode_args(t)
        if t.cmd == "d" and a:
            job.resolution = (a["xdpi"], a["ydpi"])
        elif t.cmd == "t" and a.get("extended"):
            job.ink_formats = a["inks"]
        elif t.cmd == "L":
            job.channel_order = a["order"]
        elif t.cmd == "J":
            job.lines_per_block = a["lines_per_block"]
        elif t.cmd == "I":
            multiraster = bool(a.get("enable"))
        elif t.cmd == "e":
            y += a["lines"] * (job.lines_per_block if multiraster and job.lines_per_block else 1)
        elif t.cmd == "A" and t.data:
            line, _ = packbits.decode(t.data[1:])
            page.put(chr(t.data[0]), y, line)
        elif t.block_payload is not None:
            data = t.block_payload
            order = job.channel_order
            if not order:
                job.warnings.append(f"ESC (F at {t.offset} before ESC (L; channel unknown")
                order = "?"
            ch = order[block_index % len(order)]
            pos, k = 0, 0
            while pos < len(data):
                line, used = packbits.decode(data[pos:], stop_at_0x80=True)
                page.put(ch, y + k, line)
                pos += used
                k += 1
            block_index += 1
            if block_index % len(order) == 0:
                y += job.lines_per_block or k
    if page.lines:
        job.pages.append(page)
    return job


def unpack_line(line: bytes, bits: int) -> list[int]:
    """Unpack MSB-first packed pixel values."""
    if bits == 8:
        return list(line)
    per_byte = 8 // bits
    mask = (1 << bits) - 1
    out = []
    for byte in line:
        for k in range(per_byte):
            out.append((byte >> (8 - bits * (k + 1))) & mask)
    return out


@dataclass(frozen=True)
class PixFmt:
    """How one channel's pixels are stored in a decoded raster line."""

    bits: int = 1
    base: int = 0    # > 0: packed, several pixels of `base` levels per byte
    levels: int = 0  # ESC (t level count (values 0..levels-1); 0 = unknown

    @classmethod
    def from_slot(cls, f: dict) -> "PixFmt":
        return cls(f["bits"], f["levels"] if f["packed"] else 0, f["levels"])

    @classmethod
    def parse(cls, s: str | int | "PixFmt") -> "PixFmt":
        """'2' -> 2 bit; '4/6' -> 6-level values packed 3 per byte (Canon's code for 6)."""
        if isinstance(s, PixFmt):
            return s
        if isinstance(s, int):
            return cls(s)
        bits, _, base = str(s).partition("/")
        return cls(int(bits), int(base or 0), int(base or 0))

    @property
    def per_byte(self) -> int:
        if self.base:
            n = 1
            while self.base ** (n + 1) <= 256:
                n += 1
            return n
        return 8 // self.bits if self.bits < 8 else 1

    @property
    def max_value(self) -> int:
        if self.levels:
            return self.levels - 1
        if self.base:
            return self.base - 1
        return (1 << self.bits) - 1

    def __str__(self) -> str:
        return f"{self.bits}/{self.base}" if self.base else str(self.bits)


def unpack_np(line: bytes, fmt: "int | str | PixFmt"):
    """Vectorized unpack_line, also handling packed formats: uint8 numpy array."""
    import numpy as np

    fmt = PixFmt.parse(fmt)
    a = np.frombuffer(line, np.uint8)
    if fmt.base == 6:
        # Canon 3-pixel 6-level code: bits 0-4 base-3 digits, bits 7/6/5 add 3.
        t = a & 31
        if t.size and int(t.max()) > 26:
            raise ValueError(f"packed code {int(a[t > 26][0])} is not a Canon 3x6 code")
        digits = np.stack([t // 9, (t // 3) % 3, t % 3], axis=1)
        flags = (a[:, None] >> np.array([7, 6, 5], np.uint8)) & 1
        return (digits + 3 * flags).astype(np.uint8).ravel()
    if fmt.base:
        n = fmt.per_byte
        div = fmt.base ** np.arange(n - 1, -1, -1)
        return ((a[:, None].astype(np.int32) // div) % fmt.base).astype(np.uint8).ravel()
    if fmt.bits == 8:
        return a
    shifts = np.arange(8 - fmt.bits, -1, -fmt.bits, dtype=np.uint8)
    return ((a[:, None] >> shifts) & ((1 << fmt.bits) - 1)).ravel()


def plane(page: Page, ch: str, fmt: "int | str | PixFmt"):
    """One channel of a page as a (height, width) uint8 array of dot levels."""
    import numpy as np

    fmt = PixFmt.parse(fmt)
    rows = page.lines.get(ch, {})
    width = max((len(r) for r in rows.values()), default=0) * fmt.per_byte
    arr = np.zeros((page.height, width), np.uint8)
    for y, r in rows.items():
        if r:
            v = unpack_np(r, fmt)
            arr[y, :len(v)] = v
    return arr


def channel_stats(page: Page, fmts: dict) -> dict[str, dict]:
    """Per channel: dot counts per level and the bounding box of inked pixels.

    fmts maps channel -> PixFmt (or bits as int, or a '4/6' string).
    """
    import numpy as np

    stats = {}
    for ch in sorted(page.lines):
        f = PixFmt.parse(fmts.get(ch, 1))
        a = plane(page, ch, f)
        counts = np.bincount(a.ravel()) if a.size else np.zeros(1)
        ys = np.flatnonzero(a.any(axis=1)) if a.size else []
        xs = np.flatnonzero(a.any(axis=0)) if a.size else []
        stats[ch] = {
            "format": str(f),
            "inked_lines": int(len(ys)),
            "bbox_xyxy": (int(xs[0]), int(ys[0]), int(xs[-1]), int(ys[-1])) if len(ys) else None,
            "inked_pixels_by_level": {int(k): int(v) for k, v in enumerate(counts) if k and v},
            # Mean dot level over the bbox, as a fraction of the top level.
            "mean_level_in_bbox": (float(a[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1].mean() / f.max_value)
                                   if len(ys) else 0.0),
        }
    return stats
