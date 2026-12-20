# PRO-10 protocol notes

Markers: **[P]** confirmed on the PRO-10 (cite the capture). **[G]** from
Gutenprint's `print-canon.c`, not yet confirmed on the PRO-10. **[D]** from
reverse engineering Canon's driver (cite file/function; description only, see
PROVENANCE). **[?]** guess.

## Confirmed from Canon driver captures [P]

Source: `captures/2026-12-20/*` (Photo Paper Pro Platinum, Letter, quality code 02).
Driver version not yet recorded.

**Job wrapper:** each job starts with two IVEC XML documents and ends with one.
No settings in them; all settings are in the binary commands.

```
<ivec:operation>StartJob</ivec:operation> jobID=00000001 bidi=0
<ivec:operation>VendorCmd</ivec:operation> vcn:ijoperation=ModeShift vcn:ijmode=1
ESC [K 00 1f, BJLSTART ControlMode=Common SetTime=YYYYMMDDhhmmss BJLEND, ESC [K 00 0f
ESC (b 01                     compression on
ESC (c 30 1e 02               model 3?, media 0x1e (Pro Platinum, as Gutenprint), 02 = quality?
ESC (d 04 b0 04 b0            1200 x 1200 dpi
ESC (t 80 80 01 + 11 x (02 00 04|03)   11 slots, 2 bits each; slots 0-8: 4 levels, 9-10: 3 levels
ESC (p [46]                   geometry, units 1/600 in: paper 5100x6600 (Letter), printable 4800x6412
ESC (P 00 0d 00 43 01 00 01 00 ff   0d = Letter, 43 = Pro Platinum (Pro9500mk2 used 33)
ESC (l 34 24 00               media 0x24 (Pro Platinum, as Gutenprint)
ESC (q 01, ESC (I 01, ESC (J 10 (16 lines/block), ESC (m 00, ESC (r 62 00
ESC (e n                      skip blank lines (before and between raster bands)
ESC (L "CMYKcmRkHPQ"          11 raster channels
ESC (N <len32> 'F' <lines>    one block per channel in ESC (L order, 16 PackBits lines,
                              each ended by 0x80; payload 'F' alone = all 16 lines blank
ESC (e 00 01, 0x0c, ESC (b 00, ESC @
<ivec:operation>EndJob</ivec:operation>
```

**`ESC (N` is new**: Gutenprint doesn't know it. It's the only command with a
**32-bit** length (`ESC ( N <len32 LE>`). Every one seen has sub-command `F` (a
raster block). The 32-bit framing accounts for every byte of all three captures.

**Channels** (`ESC (L` order; levels from `ESC (t`, assuming non-empty slots map in order):

| Ch | Levels | Ink | Evidence |
|---|---|---|---|
| C | 4 | Cyan [?] | |
| M | 4 | Magenta [?] | |
| Y | 4 | Yellow [?] | |
| K | 4 | Matte Black [?] | empty on Pro Platinum |
| c | 4 | Photo Cyan [?] | |
| m | 4 | Photo Magenta [?] | |
| R | 4 | Red [?] | used only in red-ish patches |
| k | 4 | **Photo Black** [P] | browser header/footer text is printed in k |
| H | 4 | Gray [?] | |
| P | 3 | ? | follows image content, image area only |
| Q | 3 | Chroma Optimizer [?] | covers every inked area evenly, text included |

Only levels 1 and 2 seen so far; level 1 dominates. 11 channels for 10 inks,
so one channel is still unexplained.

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
| `ESC (N` | **PRO-10, not in Gutenprint** | 32-bit length; sub-command `F` = raster block (see above) [P] |

## Raster [G]

- PackBits per line. In `ESC (F` blocks, `0x80` (a PackBits no-op) ends each line.
- Pixels MSB-first, 1/2/4 bits per pixel as `ESC (t` says. Some printers use packed
  formats (3 pixels/5 levels per byte etc., flag `0x20` in the ink info byte).
- `ESC (t` has a fixed number of slots whose layout varies by printer family.
  Gutenprint fills `ESC (L` from the non-empty slots in slot order.
- Gutenprint channel letters: `C M Y K` (dark), `c m y k` (light / photo black),
  `H` (gray?), `R`, `G`. PRO-10 mapping: **unknown, Phase 3**.

## Open questions

- Does the printer *need* the IVEC XML wrapper? (M1 replay, then a replay with it stripped.)
- Channel letters for Red, Gray, Matte vs Photo Black, Chroma Optimizer.
- Bits and levels per ink in each mode; meaning of each level (dot size).
- How Chroma Optimizer coverage is computed (Canon's *Auto* vs *Overall*?).
