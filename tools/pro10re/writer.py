"""Build PRO-10 jobs from our own channel planes, using a captured job as the template.

The template supplies everything except the raster: the IVEC XML wrapper, BJL
block and page setup (media, resolution, ESC (t formats, margins) before the
image, and the page/job end after it. We supply one 2D array of dot levels per
channel at the template's resolution, positioned from the top-left of the
printable area (ESC (p left/top margin).

Raster layout follows Canon's driver (docs/protocol/README.md):
  ESC (e <n>   skip n blank blocks at the top (multi-raster: units of blocks)
  ESC (L       channel order, copied from the template
  per block row, one block per channel in ESC (L order, each holding
  <lines per block> lines: PackBits line with trailing zero bytes trimmed, then 0x80.
  framing "canon":      ESC (N <len32 LE> 'F' <lines>; a blank block is a bare 'F'
  framing "gutenprint": ESC (F <len16 LE> <lines>; a blank block is 0x80 per line
"""

from __future__ import annotations

import numpy as np

from . import packbits, stream


def pack_row(row: np.ndarray, fmt: stream.PixFmt) -> bytes:
    """Pack one row of dot levels: MSB-first, or Canon's 3-pixel code for 6 levels."""
    if int(row.max(initial=0)) > fmt.max_value:
        raise ValueError(f"level {int(row.max())} above max {fmt.max_value} for format {fmt}")
    if fmt.base == 6:
        r = np.concatenate([row.astype(np.uint8), np.zeros((-len(row)) % 3, np.uint8)]).reshape(-1, 3)
        d, f = r % 3, (r >= 3).astype(np.uint8)
        code = (f[:, 0] << 7) | (f[:, 1] << 6) | (f[:, 2] << 5) | (9 * d[:, 0] + 3 * d[:, 1] + d[:, 2])
        return code.astype(np.uint8).tobytes()
    if fmt.base:
        raise NotImplementedError(f"packed format {fmt} not supported by the writer")
    per = fmt.per_byte
    pad = (-len(row)) % per
    r = np.concatenate([row.astype(np.uint8), np.zeros(pad, np.uint8)]).reshape(-1, per)
    shifts = np.arange(8 - fmt.bits, -1, -fmt.bits, dtype=np.uint8)
    return (r << shifts).sum(axis=1).astype(np.uint8).tobytes()


def encode_line(packed: bytes) -> bytes:
    """One line inside a block: PackBits of the trimmed line, then the 0x80 terminator."""
    return packbits.encode(packed.rstrip(b"\0")) + b"\x80"


def _template_parts(template: bytes):
    toks = stream.tokenize(template)
    ends = [t.offset for t in toks[1:]] + [len(template)]
    raster_idx = [i for i, t in enumerate(toks) if t.is_raster]
    if not raster_idx:
        raise ValueError("template has no raster to take the layout from")
    first, last = raster_idx[0], raster_idx[-1]
    # The page setup ends at the ESC (e / ESC (L just before the first block.
    cut = first
    while cut > 0 and toks[cut - 1].kind == "esc(" and toks[cut - 1].cmd in "eL":
        cut -= 1
    L = next(t for t in toks[cut:first] if t.cmd == "L")
    pre = template[:toks[cut].offset]
    post = template[ends[last]:]
    return toks, pre, template[L.offset:ends[toks.index(L)]], post


def build_job(template: bytes, planes: dict[str, np.ndarray], framing: str = "canon",
              strip_xml: bool = False) -> bytes:
    """Make a one-page job: the template's setup, our planes as the raster."""
    job = stream.parse(template)
    order, lpb = job.channel_order, job.lines_per_block
    fmts = job.formats_for()
    unknown = set(planes) - set(order)
    if unknown:
        raise ValueError(f"channels {sorted(unknown)} not in template order {order!r}")
    toks, pre, L_raw, post = _template_parts(template)
    if strip_xml:
        pre = b"".join(
            pre[t.offset:(toks[i + 1].offset if i + 1 < len(toks) else len(pre))]
            for i, t in enumerate(toks) if t.offset < len(pre) and t.kind != "xml")
        post = post.split(b"<?xml", 1)[0]

    height = max(p.shape[0] for p in planes.values())
    rounds = -(-height // lpb)
    blank_row = b"\x80"
    rows_by_round = []
    for r in range(rounds):
        blocks = []
        for ch in order:
            p = planes.get(ch)
            lines = []
            if p is not None:
                for y in range(r * lpb, (r + 1) * lpb):
                    lines.append(encode_line(pack_row(p[y], fmts[ch])) if y < p.shape[0] and p[y].any()
                                 else blank_row)
            else:
                lines = [blank_row] * lpb
            blocks.append(b"".join(lines))
        rows_by_round.append(blocks)
    inked = [i for i, bl in enumerate(rows_by_round) if any(b != blank_row * lpb for b in bl)]
    if not inked:
        raise ValueError("all planes are blank")
    top, bottom = inked[0], inked[-1]

    out = bytearray(pre)
    if top:
        out += b"\x1b(e\x02\x00" + top.to_bytes(2, "big")
    out += L_raw
    for blocks in rows_by_round[top:bottom + 1]:
        for b in blocks:
            if framing == "canon":
                payload = b"F" if b == blank_row * lpb else b"F" + b
                out += b"\x1b(N" + len(payload).to_bytes(4, "little") + payload
            elif framing == "gutenprint":
                out += b"\x1b(F" + len(b).to_bytes(2, "little") + b
            else:
                raise ValueError(f"unknown framing {framing!r}")
    out += post
    return bytes(out)


def planes_of(job: stream.Job, page: int = 0) -> dict[str, np.ndarray]:
    """A parsed job's planes, all the same height (for round trips)."""
    p = job.pages[page]
    fm = job.formats_for()
    planes = {ch: stream.plane(p, ch, fm[ch]) for ch in job.channel_order if ch in p.lines}
    h = max(a.shape[0] for a in planes.values())
    return {ch: np.pad(a, ((0, h - a.shape[0]), (0, 0))) for ch, a in planes.items()}
