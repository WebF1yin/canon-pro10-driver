# PRO-10 protocol notes

Markers: **[P]** confirmed on the PRO-10 (cite the capture). **[G]** from
Gutenprint's `print-canon.c`, not yet confirmed on the PRO-10. **[D]** from
reverse engineering Canon's driver (cite file/function; description only, see
PROVENANCE). **[?]** guess.

## Printer facts [P] (IPP Get-Printer-Attributes, 2026-12-20)

```
printer-device-id: MFG:Canon;CMD:BJL,BJRaster3,BSCCe,NCCe,IVEC,IVECPLI,URF;
  SOJ:BJNP2,BJNPe;MDL:PRO-10 series;CLS:PRINTER;VER:1.110;CID:CA_IVEC1TYPE3_IJP;
  URF:CP1,PQ4-5,RS600,SRGB24,W8,OB9,OFU0
document-format-supported: application/octet-stream, image/jpeg, image/urf
media-type-supported: stationery, photographic, photo-paper-plus-glossy-ii,
  photo-paper-pro-platinum, photo-paper-plus-semi-gloss, photo-paper-pro-luster
media-source-supported: auto, rear, manual
media-supported: 4x6, letter, A4, 3.5x5, 5x7, A5, B5, 8x10, legal, A3, B4,
  ledger, custom 89x127 mm … 355x676 mm
marker-names: Photo Magenta, Photo Cyan, Yellow, Magenta, Red, Black(BK),
  Cyan, Chroma Optimizer, Matte Black, Gray
```

The IPP firmware mishandles `requested-attributes=all,media-col-database`: it
returns only the media database. Ask for `all` on its own.

**Transport [P]:** TCP 80, 515 (LPD) and 631 (IPP) open. Native jobs go over
IPP as `application/octet-stream` (`tools/send_job.sh`). Not yet tested with a real job.

## Job structure [G]

```
ESC [K 02 00 00 1f                         enter control mode
BJLSTART\nControlMode=Common\n...\nBJLEND\n   plain-text settings
ESC [K 02 00 00 0f                         reset
ESC (b ESC (q ESC (d ESC (t ESC (c ESC (p ESC (P ESC (l ESC (r ...   page setup
ESC (I ESC (J ESC (L                       multi-line raster setup (if used)
raster data ...
0x0c                                       end of page
ESC (b 00, ESC @                           end of job
```

Framing: `ESC ( <cmd> <len16 little-endian> <len bytes>`. Arguments inside are
mostly **big-endian** (e.g. `ESC (d` = ydpi16, xdpi16; `ESC (e` = line count).

## Commands [G]

| Cmd | Gutenprint name | Notes |
|---|---|---|
| `ESC [K` | reset | `00 0f` reset, `00 1f` before a BJL block |
| `ESC ($` | SetDuplex | |
| `ESC (a` | SetPageMode | |
| `ESC (b` | SetDataCompression | `01` = PackBits on, `00` at end of job |
| `ESC (c` | SetColor | |
| `ESC (d` | SetResolution | ydpi BE16, xdpi BE16 |
| `ESC (e` | AdvancePaper | skip n raster lines (BE16 or BE32) |
| `ESC (g` | SetPageMargins | |
| `ESC (l` | SetTray | media source / type |
| `ESC (m` | SetPrintMode | |
| `ESC (M` | ? | |
| `ESC (p` | SetPageMargins2 | page and printable-area geometry |
| `ESC (P` | ? | media / page format |
| `ESC (q` | SetPageID | |
| `ESC (r` | ? | |
| `ESC (S` | ? | |
| `ESC (T` | SetCartridge | |
| `ESC (t` | SetImage | ink format: `80 xx xx` then 3 bytes per ink slot (bits, ?, levels) |
| `ESC (I` `(J` `(L` | multi-raster | enable, lines per block, channel letters |
| `ESC (A` | raster line | channel letter + PackBits line, then CR |
| `ESC (F` | raster block | one channel's lines, each PackBits-coded and ended by `0x80` |

## Raster [G]

- PackBits per line. In `ESC (F` blocks, `0x80` (a PackBits no-op) ends each line.
- Pixels MSB-first, 1/2/4 bits per pixel as `ESC (t` says. Some printers use packed
  formats (3 pixels/5 levels per byte etc., flag `0x20` in the ink info byte).
- `ESC (t` has a fixed number of slots whose layout varies by printer family.
  Gutenprint fills `ESC (L` from the non-empty slots in slot order.
- Gutenprint channel letters: `C M Y K` (dark), `c m y k` (light / photo black),
  `H` (gray?), `R`, `G`. PRO-10 mapping: **unknown, Phase 3**.

## Open questions

- Does the Windows driver wrap jobs in IVEC XML? Does the printer need it?
- Channel letters for Red, Gray, Matte vs Photo Black, Chroma Optimizer.
- Bits and levels per ink in each mode; meaning of each level (dot size).
- How Chroma Optimizer coverage is computed (Canon's *Auto* vs *Overall*?).
