# Captures

Raw jobs from Canon's Windows driver, recorded by `tools/capture_sink.py` from the
Windows VM ([vm/README.md](../../vm/README.md)), never printed. They live in
`captures/` at the top of the repository, which is **not published**: it is
git-ignored and stays on the machine that made the captures. Canon's raw output is
not ours to redistribute, and it is large (about 600 MB). What we learned from it
is in [docs/protocol/](../protocol/README.md) and in the colour tables under
`data/`; the batch instructions below say how each set was made, so anyone with the
printer and Canon's driver can record the same jobs.

Tests that compare against a capture are skipped when it is not there
(`tests/conftest.py`).

Batches: [01, baseline](01-baseline.md), [02, page sizes and papers](02-page-sizes.md).

`tools/capture_sink.py` drops each job into `captures/inbox/` as
`<timestamp>.prn` + `<timestamp>.json`.

## Filing a capture

1. Fill in the `.json` sidecar (below) **right after printing**, while the
   driver dialog is still open.
2. Rename both files and move them into a dated folder:

```
captures/2026-12-21/primaries__plain__std__a.prn
captures/2026-12-21/primaries__plain__std__a.json
                    <image>__<media>__<quality>__<variant>
```

`variant` is a short tag for whatever else differs (`bl` borderless, `bw` black
and white, `nomatch` no color matching, `a`/`b` repeats …).

## Sidecar fields

```json
{
  "received_utc": "…", "peer": "…", "bytes": 0, "sha256": "…",
  "source": "canon-windows-driver",
  "driver_version": "Canon PRO-10 series Printer Driver Ver. x.xx",
  "os": "Windows 11 25H2",
  "app": "Edge PDF viewer, Actual size",
  "test_image": "testimages/out/primaries.pdf",
  "settings": {
    "media_type": "Plain Paper",
    "paper_source": "Rear Tray",
    "paper_size": "4x6",
    "orientation": "Portrait",
    "quality": "Standard",
    "borderless": false,
    "bw_photo": false,
    "color_matching": "Driver Matching",
    "chroma_optimizer": null,
    "other": {}
  },
  "notes": ""
}
```

Change **one setting at a time** from a baseline, so `bjparse diff` maps each setting to bytes.
