# Gutenprint PRO-10 support: status and findings

Local branch `pro10` in `third_party/gutenprint` (not pushed anywhere; exported to
`patches/gutenprint-pro10.patch`). Build: `tools/build-gutenprint.sh`. Render a job
through the CUPS filter chain: `tools/gp_job.sh INPUT OUT.prn [-o ...]`.

## What the patch does

- Printer entry "PIXMA Pro10" (model 7000010, driver `bjc-PIXMA-PRO-10`), Canon's
  IVEC XML wrapper (`CANON_CAP_XML`), `ESC (r 62 00`, extended `ESC (t`.
- One mode: 1200x1200 dpi photo, Photo Paper Pro Platinum, 2-bit/4-level inks.
- Inks driven: C, M, Y, c, m, k, H (Gray, as a light shade of k, value 0.4).
  Declared but not driven yet: K (matte black), R (red), P, Q (Chroma Optimizer).
- **All 11 channels must be declared** in `ESC (t` and `ESC (L`, or the printer
  silently drops the job (replays R7–R12). New caps field `full_raster_order`
  makes `ESC (L` list all 11; channels without data get blank `ESC (F` blocks.
- `ESC (P` sends size code 0x34 for US 4x6 (Gutenprint looks paper up by size and
  finds `w288h432`, not `w288h432J`) and last byte 0xff; `ESC (m` is one byte, 00.

## Upstream bugs found (affect other Canon models too)

1. **Light/dark shade order** (`canon_setup_channel`). Gutenprint's channel split
   wants shades dark first, as the Epson driver passes them; the Canon driver
   prepended each new shade, reversing the order. Effect: the light ink (c, m, H) got
   `val / dark_value` instead of `val / light_value` (underused), and the dark ink got
   `val / light_value`, which overflows 16 bits above ~50% and wraps. Seen on the
   PRO-10 gray ramp: k jumped 52% → 9% between the two darkest steps, and the green
   patch got 56% cyan instead of 100%. Fixed on our branch for all Canon models;
   needs maintainers' review because it changes output on every Canon printer with
   light inks.
2. `StpiShrinkOutput=Crop/Expand` gives an all-black page (see protocol open questions).

## Next

Red (R) as a hue channel, Chroma Optimizer (P/Q) via Gutenprint's gloss channel,
Matte Black (K) for matte media, more media and sizes, borderless, then ink limits
and color (Phase 8).
