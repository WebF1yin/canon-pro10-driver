"""bjparse: inspect, diff and render Canon BJ raster print jobs.

  bjparse dump   JOB [--raster]        command listing (raster summarized unless --raster)
  bjparse stats  JOB [--json]          per-page, per-channel ink statistics
  bjparse diff   JOB_A JOB_B           compare non-raster commands (what a setting changes)
  bjparse render JOB OUTDIR [--scale 4] [--bits K=2,P=4/6,...]
                                       one coverage PNG per channel per page (ink = dark)
                                       plus an approximate color preview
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


def _stats(job: stream.Job, fmt_override: dict[str, stream.PixFmt]) -> dict:
    fmts = job.formats_for()
    fmts.update(fmt_override)
    return {
        "resolution": job.resolution,
        "channel_order": job.channel_order,
        "lines_per_block": job.lines_per_block,
        "ink_formats": job.ink_formats,
        "formats_assumed": {ch: str(f) for ch, f in fmts.items()},
        "pages": [
            {"index": p.index, "height": p.height, "channels": stream.channel_stats(p, fmts)}
            for p in job.pages
        ],
        "warnings": job.warnings,
    }


def _parse_bits(s: str | None) -> dict[str, stream.PixFmt]:
    """'K=2,P=4/6' -> {'K': 2 bit, 'P': 4-bit values packed base 6}."""
    out: dict[str, stream.PixFmt] = {}
    for item in (s or "").split(","):
        if item:
            k, v = item.split("=")
            out[k] = stream.PixFmt.parse(v)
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
        print(f"  ESC (t slot #{i}: bits={f['bits']} levels={f['levels']} "
              f"packed={f['packed']} mid=0x{f['mid']:02x}")
    for p in st["pages"]:
        print(f"page {p['index']}: height {p['height']} lines")
        for ch, c in p["channels"].items():
            print(f"  {ch!r}: fmt={c['format']} inked_lines={c['inked_lines']} "
                  f"bbox(x0,y0,x1,y1)={c['bbox_xyxy']} "
                  f"mean={c['mean_level_in_bbox']:.3f} levels={c['inked_pixels_by_level']}")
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


# Rough transmittance (R, G, B) of each ink at full coverage, for previews only.
# Channel meanings are hypotheses until confirmed (docs/protocol/).
PREVIEW_INKS = {
    "C": (0.05, 0.60, 0.90), "M": (0.85, 0.05, 0.45), "Y": (1.00, 0.92, 0.05),
    "K": (0.08, 0.08, 0.08), "k": (0.05, 0.05, 0.06), "c": (0.55, 0.85, 0.97),
    "m": (0.97, 0.60, 0.82), "R": (0.92, 0.12, 0.10), "H": (0.45, 0.45, 0.45),
}


def cmd_render(ns) -> int:
    import numpy as np
    from PIL import Image

    job = stream.parse(Path(ns.job).read_bytes())
    fmts = job.formats_for()
    fmts.update(_parse_bits(ns.bits))
    out = Path(ns.outdir)
    out.mkdir(parents=True, exist_ok=True)
    s = max(1, ns.scale)
    for p in job.pages:
        H = p.height // s
        W = 0
        cover = {}
        for ch in sorted(p.lines):
            f = stream.PixFmt.parse(fmts.get(ch, 1))
            a = stream.plane(p, ch, f)
            if not a.size or not a.any():
                continue
            maxv = f.max_value
            # Block-average coverage (0..1) at 1/scale resolution.
            h, w = (a.shape[0] // s) * s, (a.shape[1] // s) * s
            cov = (a[:h, :w].reshape(h // s, s, w // s, s).mean(axis=(1, 3)) / maxv)
            cover[ch] = cov
            W = max(W, cov.shape[1])
            img = Image.fromarray((255 - np.clip(cov * 255 * ns.gain, 0, 255)).astype(np.uint8))
            name = f"page{p.index}_ch{ord(ch):02x}_{ch if ch.isalnum() else 'x'}.png"
            img.save(out / name)
            print(f"wrote {out / name} ({img.width}x{img.height}, 1/{s} scale, format {f})")
        # Approximate color composite of the known inks.
        rgb = np.ones((H, W, 3))
        for ch, cov in cover.items():
            t = PREVIEW_INKS.get(ch)
            if t is None:
                continue
            c = np.zeros((H, W))
            c[:cov.shape[0], :cov.shape[1]] = np.clip(cov[:H], 0, 1)
            rgb *= 1 - c[..., None] * (1 - np.array(t))
        comp = Image.fromarray((rgb * 255).astype(np.uint8))
        comp.save(out / f"page{p.index}_preview.png")
        skipped = sorted(set(cover) - set(PREVIEW_INKS))
        print(f"wrote {out / f'page{p.index}_preview.png'} (approximate colors; "
              f"not included: {''.join(skipped) or 'none'})")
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
    p.add_argument("--bits", help="override channel formats, e.g. K=2,P=4/6 (4 bit packed base 6)")
    p.set_defaults(fn=cmd_stats)
    p = sub.add_parser("diff")
    p.add_argument("a")
    p.add_argument("b")
    p.set_defaults(fn=cmd_diff)
    p = sub.add_parser("render")
    p.add_argument("job")
    p.add_argument("outdir")
    p.add_argument("--bits", help="override channel formats, e.g. K=2,P=4/6 (4 bit packed base 6)")
    p.add_argument("--scale", type=int, default=4, help="downscale factor (default 4)")
    p.add_argument("--gain", type=float, default=1.0, help="darken channel planes for visibility")
    p.set_defaults(fn=cmd_render)
    ns = ap.parse_args(argv)
    return ns.fn(ns)


if __name__ == "__main__":
    sys.exit(main())
