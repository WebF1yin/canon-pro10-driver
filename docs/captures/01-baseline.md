# Batch 01: baseline and ink identification

**Status: captured 2026-12-20**, driver 1.06, all 17 plus an extra #18
(primaries, Pro Platinum, Standard, **borderless**). Filed in
`captures/2026-12-20/` as `<image>__<media>__<quality>__<a|bl>`; every job's
decoded settings matched this list. Findings: `docs/protocol/README.md`.

Print these **in this order** from the VM with the capture sink running. I match
the files to this list by arrival order and check each against its decoded settings.

**How to print**
- Open the **PDF** (not the PNG) from `http://10.0.2.2:8001/` in Edge.
- In Edge's print dialog: printer *Canon PRO-10 series*, paper size **4 x 6**,
  *More settings → Scale: **Actual size***.
- Media type and quality: set them under *Settings → Bluetooth & devices →
  Printers & scanners → Canon PRO-10 series → Printing preferences* before each
  group. Edge uses those.
- Everything else at driver defaults: rear tray, bordered, color/intensity Auto.
- Note the driver version once (Printing preferences → *Maintenance* tab → *About*,
  or the driver's `.inf`/installer name).

| # | File | Media type | Quality |
|---|---|---|---|
| 1 | blank.pdf | Photo Paper Pro Platinum | Standard |
| 2 | single_black.pdf | Photo Paper Pro Platinum | Standard |
| 3 | single_gray50.pdf | Photo Paper Pro Platinum | Standard |
| 4 | single_cyan.pdf | Photo Paper Pro Platinum | Standard |
| 5 | single_magenta.pdf | Photo Paper Pro Platinum | Standard |
| 6 | single_yellow.pdf | Photo Paper Pro Platinum | Standard |
| 7 | single_red.pdf | Photo Paper Pro Platinum | Standard |
| 8 | primaries.pdf | Photo Paper Pro Platinum | Standard |
| 9 | gray_ramp.pdf | Photo Paper Pro Platinum | Standard |
| 10 | color_ramps.pdf | Photo Paper Pro Platinum | Standard |
| 11 | geometry.pdf | Photo Paper Pro Platinum | Standard |
| 12 | primaries.pdf | **Matte Photo Paper** | Standard |
| 13 | gray_ramp.pdf | **Matte Photo Paper** | Standard |
| 14 | primaries.pdf | **Plain Paper** | Standard |
| 15 | primaries.pdf | **Photo Paper Plus Glossy II** | Standard |
| 16 | primaries.pdf | Photo Paper Pro Platinum | **High** |
| 17 | single_black.pdf | **Plain Paper** | Standard |

**What each part answers**
- 1–7: which channel is which ink (each single colour lights up specific channels).
- 8–11: separation, gray handling, geometry and margins on glossy paper.
- 12–15: what changes with media: Matte Black vs Photo Black, whether P/Q
  (Chroma Optimizer?) disappear on matte and plain paper, media codes.
- 16: what the quality setting changes.
- 17: the job we'll replay to the real printer for milestone M1 (one small black
  square on cheap paper).
