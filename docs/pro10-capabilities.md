# PRO-10: everything the printer does, and what the driver covers

The checklist for "support everything the printer supports". Sources are at the end.
The PRO-10S is the same printer with more network features
(Printer Knowledge forum, DPReview forum), so its manual is used where the PRO-10's
isn't online. The printer's own IPP answer (`ipptool get-printer-attributes`, 2026-12-20,
firmware 1.110) is quoted as **IPP**.

## Paper paths and sizes

| | Rear tray | Manual feed slot | Disc tray |
|---|---|---|---|
| Standard sizes | 4x6, 5x7, 8x10, 10x12, Letter, Legal, 11x17, A5, A4, A3, A3+ (13x19), B5, B4; L (3.5x5) per IPP | 8x10, 10x12, Letter, Legal, 11x17, **14x17**, A4, A3, A3+, B4 | printable 12 cm discs |
| Custom range | 3.50 x 5.00 in to 12.95 x 26.61 in (89 x 127 to 329 x 676 mm) | 8 x 10 in to 14 x 23 in (203.2 x 254 to 355.6 x 584.2 mm) | |
| Paper | plain 64-105 g/m²; other paper up to 200 g/m²; up to 20 sheets of 4x6 | one sheet at a time, 0.1-0.6 mm, up to 350 g/m², no plain paper | one disc |

- B4/B5 are the JIS sizes (257 x 364, 182 x 257 mm) per IPP.
- A custom size set to a full 13 in wide gives a print error. 12.95 in is the maximum
  (Red River).
- IPP advertises `custom_min_89x127mm` and `custom_max_355x676mm`, both trays combined.
- **14x17 from the rear tray:** Canon's spec lists 14x17 for the manual feed slot only,
  and gives the rear tray a 329 mm maximum width. But Canon's driver 1.06 sends 14x17
  with the same paper-source code as every rear-tray size and doesn't ask to switch
  (batch 02 part A), and 14x17 has been fed from the rear tray in practice. The Linux
  driver does what Canon's driver does.

**Driver now (0.6):** every size Canon's driver offers, with Canon's page setup, from the
rear tray (14x17 included); the manual feed slot for the papers Canon feeds from there
(Museum Etching, Canvas, and, extrapolated, Premium Matte and Premium Fine Art Smooth and
Rough). **Custom sizes** from 3.5 x 5 in to 14 x 26.61 in (PPD `*CustomPageSize`,
252-1008 x 360-1916 pt), both trays' range combined. **Extrapolated:** a custom size is
sent with ESC (P size code 0x00, as Gutenprint sends custom sizes to Canon printers, the
standard margins (Art 30 margins on art paper) and never borderless; not captured from
Canon's driver. **Needs:** discs.

## Margins

| Paper | Top | Bottom | Left / right |
|---|---|---|---|
| Standard sizes | 3.0 mm | 5.0 mm | 3.4 mm |
| Letter, Legal | 3.0 mm | 5.0 mm | 6.4 / 6.3 mm |
| Art paper (see media) | 30 mm (35 mm on older drivers) | 30 mm | as above |
| Discs | printable from 17 mm to 1 mm inside the outer edge | | |

The values in our captures' ESC (p match these exactly (1/600 in: 70 top, 118 bottom,
80 sides; Letter 151 / 149). Canon "recommends" keeping 37 mm clear at the top and
bottom for best quality, but prints up to the margins above. Art paper has its own page
sizes in the driver ("... (Art Paper Margin 30)": A4, A3, A3+, 11x17, Letter).

IPP gives AirPrint's rounded margins (5 mm top and bottom; 3.4 mm sides, 6.4 mm from
Letter up), not Canon's.

## Borderless

- **Sizes:** 4x6, 5x7, 8x10, 10x12, Letter, A4, A3, A3+, 14x17 (Canon spec). IPP also
  allows L. Canon's driver 1.06 offers exactly these borderless, plus 2L and Hagaki
  (its *Printer Paper Size* list with Borderless on). **Not:** Legal, 11x17, A5, B5,
  B4, Hagaki 2, the Art Paper Margin sizes.
- **Media:** Pro Platinum, Plus Glossy II, Pro Luster, Plus Semi-gloss, Matte Photo
  Paper. Not plain paper, art paper or discs.
- Canon enlarges the image to cover the strip past the edges (*Amount of Extension*
  slider): by default so the picture is 1.8 mm wider than the paper on each side
  (3.5% on 4x6, 1% on 14x17); none at the slider's minimum, 2.8 mm at its maximum.
  The edges can smudge or print slightly worse at the top and bottom on some papers.

**Driver now (0.6):** all 12 of these borderless, each with the page setup Canon sends
(ink 66 / 67 / 47 / 119 at 1/600 in past left / right / top / bottom; R33 printed on 4x6
with no white edges), and Canon's default enlargement. On the media above, and
**extrapolated** on Pro Platinum N, Crystal Grade and Other Glossy ("?" in the table
below: photo papers, so likely borderless in Canon's driver too; not captured).
**Needs:** the slider.

## Media types (driver names)

Canon's driver 1.06 menu, in its order (batch 02 part D; the setup bytes of each are
in [protocol/README.md](protocol/README.md)). Borderless: Canon's spec; "?" where
neither the spec nor a capture says. The driver's own choices: what it switched to
when the paper was picked (quality, size, paper source).

| Menu | Media type | Borderless | Margins | Driver's own choices | Captured |
|---|---|---|---|---|---|
| | Plain Paper | no | standard | | Letter; ramps, primaries; 4x6 colour cube |
| Photo Papers | Photo Paper Plus Glossy II | yes | standard | | most sizes; 4x6 colour cube, Standard and High |
| | Photo Paper Pro Platinum N | ? | standard | | Letter; Letter colour cube |
| | Photo Paper Pro Platinum | yes | standard | | every size; 4x6 colour cube |
| | Photo Paper Pro Crystal Grade | ? | standard | High | Letter |
| | Photo Paper Pro Luster | yes | standard | | Letter, 4x6; 4x6 colour cube |
| | Photo Paper Plus Semi-gloss | yes | standard | | Letter, 4x6 |
| | Matte Photo Paper | yes | standard | | Letter; 4x6 ramps; 4x6 colour cube |
| | Other Glossy Paper (Wide Margins) | no | 30 mm | High, Art 30 size | Letter; Art 30 colour cube |
| | Other Glossy Paper | ? | standard | High | Letter; 4x6 colour cube |
| Fine Art Papers | Fine Art "Museum Etching" | no | 30 mm | Art 30 size, manual feed | Letter; Art 30 colour cube |
| | Photo Paper Pro Premium Matte | no | 30 mm | High, Art 30 size, manual feed | Letter; Art 30 colour cube |
| | Premium Fine Art Smooth | no | 30 mm | High, Art 30 size, manual feed | Letter; Art 30 colour cube |
| | Premium Fine Art Rough | no | 30 mm | High, Art 30 size, manual feed | Letter |
| | Other Fine Art Paper 1 | no | 30 mm | High, Art 30 size | Letter |
| | Other Fine Art Paper 2 | no | 30 mm | High, Art 30 size | Letter |
| | Canvas | no | 30 mm | High, Art 30 size, manual feed | Letter; Art 30 colour cube |
| Hagaki | Hagaki A, Ink Jet Hagaki, Hagaki | ? | standard | | Hagaki |
| Other Papers | Printable disc (recommended), (others) | no | disc | disc tray | disc |

Over IPP the printer advertises only Pro Platinum, Glossy II, Luster, Semi-gloss and
plain paper ("stationery").

Plain, fine-art, canvas, Hagaki and Hagaki A use Matte Black; Matte Photo Paper, Ink
Jet Hagaki and discs use Photo Black.
At Standard quality the photo papers other than Pro Platinum print at 600 dpi with
4-bit inks and the Chroma Optimizer in the packed `24 00 06` code (decoded: see
[protocol/README.md](protocol/README.md)).

**Driver now (0.6):** every media type but discs, plus "Hawk's Tune (lighter, less
ink)" (Pro Platinum mode, lighter, less ink).

- **As captured** (Canon's setup bytes: ESC (c, (l, (P, (t, the manual feed ESC (r
  `69`; Canon's ink amounts from its part G colour cube, `data/canon_<paper>_cube9.npz`):
  Plain, Plus Glossy II (Standard and High), Pro Platinum N, Pro Platinum (Standard and
  High), Pro Luster, Plus Semi-gloss, Matte, both Other Glossy, Museum Etching, Other
  Fine Art 1 and 2, Canvas. Papers that share a raster in Canon's driver share a table.
- **Extrapolated** (marked "X" in `rastertopro10.c`):
  - Crystal Grade, Premium Matte, Premium Fine Art Smooth and Rough. Canon sends each
    an ESC (U block, which this driver doesn't copy (decision of 2026-12-21). Crystal
    Grade prints in Pro Platinum N's setup at High: Canon sends it Pro Platinum N's
    raster, at High. The other three print in Museum Etching's setup at High (Art 30,
    manual feed), with their own colour cubes (Rough uses Smooth's) moved from 1200 to
    600 dpi.
  - Hagaki A, Ink Jet Hagaki, Hagaki: Canon's setup bytes (captured), with plain
    paper's colour table (Hagaki, Hagaki A: the same mode) or Matte's (Ink Jet Hagaki:
    the same mode and black). No colour cube was captured on them.

## Inks and status

- 10 pigment inks. IPP `marker-names`: Photo Magenta, Photo Cyan, Yellow, Magenta, Red,
  Black (BK, photo black), Cyan, Chroma Optimizer, Matte Black, Gray. Jobs declare 11
  channels (`CMYKcmRkHPQ`).
- Ink levels (`marker-levels`) and warnings (`marker-supply-low-warning`) come over IPP.
  CUPS's ipp/dnssd backend copies them to the queue, so desktop ink-level displays work
  with this driver's queue too.

## Quality and print modes

- Driver: Print Quality High / Standard (per media), *Black and White Photo Print* (grey
  inks only), Grayscale, colour adjustment (done before separation, not in the job).
  IPP: `print-quality-supported` normal, high.
- Captured: Standard on every paper; High on Plain, Plus Glossy II and Pro Platinum, and on
  the papers Canon prints only at High; Fast and Grayscale on plain paper
  (`fine_ramps__plain__fast__letter`, `fine_ramps__plain__std-gray__letter`).
- **Driver now (0.6):**
  - Fast, Standard, High (`cupsPrintQuality` Draft / Normal / High; IPP `print-quality`
    3 / 4 / 5).
  - **Fast**: plain paper only, as in Canon's driver. Canon's setup: ESC (c quality
    01, four inks CMYK at 1 bit, ESC (t `80 00 01` + `01 00 02` per ink. The ink
    amounts are **extrapolated**: Canon's Fast ramps fitted as a non-negative mix of its
    Standard ramps (rms 3 %), applied to the Standard plain-paper cube
    (`tools/plain_modes.py`, `data/plain_fast_cube9.npz`).
  - **High**: on Pro Platinum N, Luster, Semi-gloss, Matte and Museum Etching it is
    **extrapolated**: the Standard setup with quality byte 03, as Canon's High on Pro
    Platinum and plain paper changes only that byte.
  - **Grayscale** (`ColorModel=Gray`, IPP `print-color-mode=monochrome`): ESC (c
    byte 1 is 0x32 instead of 0x30, as captured. Gray = 0.299 R + 0.587 G + 0.114 B (BT.601,
    within 1-2 levels of Canon's). On plain paper, Canon's own gray ink mix (composite C
    M Y K c m R H) from its grayscale ramp (`data/canon_plain_gray_ramp.npz`). On the
    other papers, **extrapolated**: the paper's colour table at R = G = B.
  - **Resolution** (the raster CUPS renders): 300, 600 (default) or 1200 dpi. The dots
    sent are the paper's (1200 or 600 dpi) at any setting; 1200 dpi on a 600 dpi paper is
    averaged 2 x 2. A raster that repeats each 300 dpi pixel prints the 300 dpi job byte
    for byte (`tests/test_modes.py`).
- **Needs:** Black and White Photo Print (grey inks only), the Custom quality slider.

## Maintenance

- On the printer: hold RESUME/CANCEL until the POWER lamp flashes once, then release to
  clean all colours (2-3 minutes). Canon documents Deep Cleaning only from a computer.
- In Canon's driver: Nozzle Check, Cleaning and Deep Cleaning (by ink group: PC/M/Y/PM is
  group 2, MBK/C/R/CO is group 3), Print Head Alignment, Bottom Plate Cleaning, Custom
  Settings (paper abrasion, ink drying wait time), quiet mode.
- Gutenprint's `commandtocanon` sends BJL `@Cleaning=1ALL`, `@Cleaning=1K`,
  `@TestPrint=NozzleCheck`, `@TestPrint=Auto`, in one BJL block with no IVEC wrapper.
  Canon's GPL Linux driver (cnijfilter `util_cmd.h`) has the same commands and
  `@Cleaning=2ALL` (deep cleaning). Linux printer settings show these as
  *Clean print heads* / *Print test page* through `*cupsCommands` in the PPD.
- A PRO-1 nozzle check from Canon's Windows driver, posted on Canon's community forum:
  the IVEC job wrapper, then BJL blocks `ControlMode=Driver` / `$JobType=Mnt`,
  `ControlMode=Common` / `SetTime=…` (and `SetSilent=OFF`), then the command.
- **Driver now (0.6):** `commandtopro10` (CUPS command filter) and `*cupsCommands:
  "Clean PrintSelfTestPage"`: *Clean* → `@Cleaning=1ALL`, `Clean deep` →
  `@Cleaning=2ALL`, *PrintSelfTestPage* → `@TestPrint=NozzleCheck`, framed like the
  PRO-1 trace (without `SetSilent`). `pro10-maintenance nozzle-check | clean |
  deep-clean` sends them from a terminal. Not captured from Canon's PRO-10 driver;
  **confirmed on the printer** (2026-12-21): the nozzle check prints and cleaning runs,
  from KDE's printer settings. Deep cleaning (same framing) not yet run. **Needs:** head alignment, bottom plate
  cleaning, quiet mode, per-group cleaning.

## Connections

USB, Ethernet, Wi-Fi. AirPrint: `document-format-supported` is
`application/octet-stream` (Canon's job format, which this driver sends), `image/jpeg`
and `image/urf` (600 dpi). The driverless queue CUPS builds from that offers 12 sizes and
6 media types with no colour control. This driver is for full sizes, media and colour.

## Sources

- Canon PRO-10S manual: [Media types you can use](https://ij.manual.canon/ij/webmanual/Manual/W/PRO-10S%20series/EN/BG/bg-loading1600.html),
  [Paper sources](https://ij.manual.canon/ij/webmanual/Manual/W/PRO-10S%20series/EN/BG/bg-loading1100.html),
  [Printing area](https://ij.manual.canon/ij/webmanual/Manual/W/PRO-10S%20series/EN/BG/bg-loading2010.html),
  [Other sizes than Letter or Legal](https://ij.manual.canon/ij/webmanual/Manual/W/PRO-10S%20series/EN/BG/bg-loading2020.html),
  [Sizes for art paper](https://ij.manual.canon/ij/webmanual/Manual/W/PRO-10S%20series/EN/BG/bg-loading2040.html),
  [Printable discs](https://ij.manual.canon/ij/webmanual/Manual/W/PRO-10S%20series/EN/BG/bg-loading2060.html),
  [Paper settings on the printer driver](https://ij.manual.canon/ij/webmanual/PrinterDriver/W/PRO-10S%20series/1.0/EN/PPG/dg-c_paper_type.html)
- Canon USA: [Media types, sizes and thicknesses (PRO-10)](https://support.usa.canon.com/kb/s/article/ART153073),
  [Media types you can use (PRO-10)](https://support.usa.canon.com/kb/s/article/ART163127),
  [Cleaning the print head from the printer (PRO-10)](https://support.usa.canon.com/kb/index?page=content&id=ART151241)
- Canon Singapore [PRO-10 specification](https://sg.canon/en/business/pixma-pro-10/specification) (borderless sizes)
- Red River Paper [PRO-10 review](https://www.redrivercatalog.com/infocenter/canon-pro-10-review-introduction-first-look-getting-started.html) (custom-size width limit, art margins, disc tray)
- Canon HK [PRO-10 specification](https://hk.canon/en/business/pixma-pro-10/specification?subCategory=) (custom size range per tray)
- Canon Community: [PRO-10 custom sizes, max size](https://community.usa.canon.com/t5/Professional-Photo-Printers/Pixma-Pro-10-Custom-Sizes-Max-Size/td-p/264110),
  [Scheduled print head cleaning](https://community.usa.canon.com/t5/Professional-Photo-Printers/Scheduled-print-head-cleaning/m-p/268776) (PRO-1 maintenance job trace)
- Canon's GPL Linux driver source, mirrored: [cnijfilter `util_cmd.h`](https://github.com/matthiasbock/canon-pixma-printer-driver/blob/master/maintenance/src/util_cmd.h) (maintenance commands)
- [DPReview PRO-10 review](https://www.dpreview.com/articles/1948160865/canon-pixma-pro-10-printer-review/),
  [Shutterbug](https://www.shutterbug.com/content/canon-pixma-pro-10-13x19%E2%80%9D-pigment-ink-printer)
- PRO-10 vs PRO-10S: [Printer Knowledge forum](https://www.printerknowledge.com/threads/canon-us-pro-10-and-eu-pro-10s-same-printer.14206/),
  [DPReview forum](https://www.dpreview.com/forums/threads/what-is-are-the-difference-s-between-the-pixma-pro-10-100-vs-10s-100s.3802927/)
- Print Studio Pro manual [on fine-art margins](https://ij.manual.canon/ij/webmanual/PrintStudioPro/W/2.2/EN/PSP/psp-101.html) (30 or 35 mm)
- The printer itself: IPP Get-Printer-Attributes at `ipp://PRINTER-IP:631/ipp/printer`
