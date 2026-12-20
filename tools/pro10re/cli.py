"""bjparse: inspect, diff and render Canon BJ raster print jobs.

  bjparse dump   JOB [--raster]        command listing (raster summarized unless --raster)
  bjparse stats  JOB [--json]          per-page, per-channel ink statistics
  bjparse diff   JOB_A JOB_B           compare non-raster commands (what a setting changes)
  bjparse render JOB OUTDIR [--bits K=2,C=1,...]
                                       write one PNG per channel per page (ink = dark)
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

from . import stream


def _hex(b: bytes, limit: int = 48) -> str:
    h = b[:limit].hex(" ")
    return h + (" ..." if len(b) > limit else "")


def _describe(t: stream.Token) -> str:
    args = stream.decode_args(t)
    if t.kind in ("bjl", "xml"):
        return t.text.strip().replace("\n", " | ")[:200]
    parts = []
    if args:
        parts.append(json.dumps(args, separators=(",", ":")))
    if t.data and not t.is_raster:
        parts.append(f"[{len(t.data)}] {_hex(t.data)}")
    return "  ".join(parts)


def cmd_dump(ns) -> int:
    job = stream.parse(Path(ns.job).read_bytes())
    pending_raster = 0
    first_raster_off = 0
    for t in job.tokens:
        if t.kind == "cr" and not ns.raster:
            continue
        if t.is_raster and not ns.raster:
            if not pending_raster:
                first_raster_off = t.offset
            pending_raster += 1
            continue
        if pending_raster:
            print(f"{first_raster_off:08x}  ... {pending_raster} raster commands ...")
            pending_raster = 0
        print(f"{t.offset:08x}  {t.name:<34} {_describe(t)}")
    if pending_raster:
        print(f"{first_raster_off:08x}  ... {pending_raster} raster commands ...")
    for w in job.warnings:
        print("WARNING:", w, file=sys.stderr)
    return 0


def _stats(job: stream.Job, bits_override: dict[str, int]) -> dict:
    bits = job.bits_for()
    bits.update(bits_override)
    return {
        "resolution": job.resolution,
        "channel_order": job.channel_order,
        "lines_per_block": job.lines_per_block,
        "ink_formats": job.ink_formats,
        "bits_assumed": bits,
        "pages": [
            {"index": p.index, "height": p.height, "channels": stream.channel_stats(p, bits)}
            for p in job.pages
        ],
        "warnings": job.warnings,
    }


def _parse_bits(s: str | None) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in (s or "").split(","):
        if item:
            k, v = item.split("=")
            out[k] = int(v)
    return out


def cmd_stats(ns) -> int:
    job = stream.parse(Path(ns.job).read_bytes())
    st = _stats(job, _parse_bits(ns.bits))
    if ns.json:
        print(json.dumps(st, indent=2))
        return 0
    print(f"resolution (x,y): {st['resolution']}  channel order: {st['channel_order']!r}  "
          f"lines/block: {st['lines_per_block']}")
    for i, f in enumerate(st["ink_formats"]):
        print(f"  ESC (t ink #{i}: bits={f['bits']} levels={f['levels']} "
              f"packed={f['packed']} mid=0x{f['mid']:02x}")
    for p in st["pages"]:
        print(f"page {p['index']}: height {p['height']} lines")
        for ch, c in p["channels"].items():
            print(f"  {ch!r}: bits={c['bits']} lines_with_data={c['lines_with_data']} "
                  f"y={c['y_range']} width={c['max_width_px']}px "
                  f"levels={c['inked_pixels_by_level']}")
    for w in st["warnings"]:
        print("WARNING:", w)
    return 0


def cmd_diff(ns) -> int:
    a = stream.parse(Path(ns.a).read_bytes())
    b = stream.parse(Path(ns.b).read_bytes())

    def lines(job):
        out = []
        for t in job.tokens:
            if t.is_raster or t.kind == "cr":
                continue
            out.append(f"{t.name:<34} {_describe(t)}")
        return out

    la, lb = lines(a), lines(b)
    diff = list(difflib.unified_diff(la, lb, ns.a, ns.b, lineterm="", n=1))
    print("\n".join(diff) if diff else "non-raster commands identical")
    return 0


def cmd_render(ns) -> int:
    from PIL import Image  # only needed here

    job = stream.parse(Path(ns.job).read_bytes())
    bits = job.bits_for()
    bits.update(_parse_bits(ns.bits))
    out = Path(ns.outdir)
    out.mkdir(parents=True, exist_ok=True)
    for p in job.pages:
        for ch, rows in sorted(p.lines.items()):
            b = bits.get(ch, 1)
            maxv = (1 << b) - 1
            width = max((len(stream.unpack_line(r, b)) for r in rows.values()), default=0)
            if not width:
                continue
            img = Image.new("L", (width, p.height), 255)
            px = img.load()
            for y, r in rows.items():
                for x, v in enumerate(stream.unpack_line(r, b)):
                    if v:
                        px[x, y] = 255 - (v * 255) // maxv
            name = f"page{p.index}_ch{ord(ch):02x}_{ch if ch.isalnum() else 'x'}.png"
            img.save(out / name)
            print(f"wrote {out / name} ({width}x{p.height}, {b} bit)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bjparse", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("dump")
    p.add_argument("job")
    p.add_argument("--raster", action="store_true", help="list every raster command too")
    p.set_defaults(fn=cmd_dump)
    p = sub.add_parser("stats")
    p.add_argument("job")
    p.add_argument("--json", action="store_true")
    p.add_argument("--bits", help="override bits per channel, e.g. K=2,C=2")
    p.set_defaults(fn=cmd_stats)
    p = sub.add_parser("diff")
    p.add_argument("a")
    p.add_argument("b")
    p.set_defaults(fn=cmd_diff)
    p = sub.add_parser("render")
    p.add_argument("job")
    p.add_argument("outdir")
    p.add_argument("--bits", help="override bits per channel, e.g. K=2,C=2")
    p.set_defaults(fn=cmd_render)
    ns = ap.parse_args(argv)
    return ns.fn(ns)


if __name__ == "__main__":
    sys.exit(main())
