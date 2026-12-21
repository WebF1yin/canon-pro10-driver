# PRO-10 protocol notes

Markers: **[P]** confirmed on the PRO-10 (cite the capture). **[G]** from
Gutenprint's `print-canon.c`, not yet confirmed on the PRO-10. **[D]** from
reverse engineering Canon's driver (cite file/function; description only, see
PROVENANCE). **[?]** guess.

## Confirmed from Canon driver captures [P]

Sources: `captures/2026-12-20/` — batch 01 (18 jobs, 4x6, PDF from Edge at actual
size, see [docs/captures/01-baseline.md](../captures/01-baseline.md)) and three earlier Letter jobs.
Canon PRO-10 series driver **1.06** (`p86l-win-pro_10-1_06-ea32_2.exe`,
sha256 `effcf810…f5dba3`). All 18 batch jobs decode with zero unframed bytes, and
the decoded media/quality/borderless settings match the print order exactly.

**Job wrapper:** two IVEC XML documents at the start, one at the end. No
settings in them; all settings are in the binary commands. **Required** (replays
R2/R4, 2026-12-20): without it the printer accepts the IPP job, reports it
completed and prints nothing. The three documents are byte-identical to
Gutenprint's `prexml_iP2700` / `postxml_iP2700` (print-canon.h), which it sends for
models with `CANON_CAP_XML`: the PRO-10 entry needs that flag.

```
<ivec:operation>StartJob</ivec:operation> jobID=00000001 bidi=0
<ivec:operation>VendorCmd</ivec:operation> vcn:ijoperation=ModeShift vcn:ijmode=1
ESC [K 00 1f, BJLSTART ControlMode=Common SetTime=YYYYMMDDhhmmss BJLEND, ESC [K 00 0f
ESC (b 01                     compression on
ESC (c 30 <media> <quality>   30 = Gutenprint model_id 3; quality 02 Standard, 03 High
ESC (d <ydpi BE16> <xdpi BE16>
ESC (t 80 80 01 + 11 slots    ink formats (table below)
ESC (p [46]                   geometry (below)
ESC (P 00 <size> 00 <media> 01 00 01 00 ff
ESC (l 34 <media> 00          34 = model_id 3 << 4 | slot 4 (rear tray; 36 manual, 3a disc)
ESC (q 01, ESC (I 01, ESC (J <lines/block>, ESC (m 00, ESC (r 62 00
ESC (e <n BE16>               skip n *blocks* (top margin and blank bands)
ESC (L <channel letters>
ESC (N <len32> 'F' <lines>    one block per channel in ESC (L order
...
ESC (e 00 01, 0x0c, ESC (b 00, ESC @
<ivec:operation>EndJob</ivec:operation>
```

A blank page (job #1) has the full header and no raster commands at all.

### Media modes

Every Media Type in Canon's driver 1.06, in its menu order (batch 02 part D: Letter,
or the size the driver asked for; Hagaki and disc types on their own sizes). Black:
which black ink carries the black. CO: Chroma Optimizer channels used.

| Media | `(c` | `(l` | `(P` media | dpi | `ESC (t` slots | `ESC (L` | Black | CO |
|---|---|---|---|---|---|---|---|---|
| Plain Paper | `30 00 02` | `34 00 00` | `00` | 600 | 10 × `24 00 06`, empty | `CMYKcmRkHP` | K | none |
| Plain, Fast | `30 00 01` | `34 00 00` | `00` | 600 | header `80 00 01`, 4 × `01 00 02` | `CMYK` | K | none |
| Photo Paper Plus Glossy II | `30 1d 02` | `34 23 00` | `32` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | k | P |
| Glossy II, High | `30 1d 03` | `34 23 00` | `32` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | k | P, Q |
| Photo Paper Pro Platinum N | `30 1e 02` | `34 24 00` | `43` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | k | P, Q |
| Photo Paper Pro Platinum | `30 1e 02` | `34 24 00` | `33` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | k | P, Q |
| Photo Paper Pro Crystal Grade | `30 1e 03` | `34 24 00` | `a3`, `ESC (U` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | k | P, Q |
| Photo Paper Pro Luster | `30 25 02` | `34 28 00` | `3f` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | k | P |
| Photo Paper Plus Semi-gloss | `30 1a 02` | `34 1f 00` | `2a` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | k | P |
| Matte Photo Paper | `30 0a 02` | `34 10 00` | `1c` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | k | none |
| Other Glossy Paper (Wide Margins) | `30 23 03` | `34 2c 00` | `40` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | k | P, Q |
| Other Glossy Paper | `30 24 03` | `34 2d 00` | `3d` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | k | P, Q |
| Fine Art "Museum Etching" | `30 14 02` | `36 19 00` | `31` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | K | none |
| Photo Paper Pro Premium Matte | `30 23 03` | `36 2a 10` | `42`, `ESC (U` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | K | none |
| Premium Fine Art Smooth | `30 23 03` | `36 2a 00` | `9e`, `ESC (U` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | K | none |
| Premium Fine Art Rough | `30 23 03` | `36 2a 10` | `a9`, `ESC (U` | 1200 | 9 × `02 00 04`, 2 × `02 00 03` | `CMYKcmRkHPQ` | K | none |
| Other Fine Art Paper 1 | `30 21 03` | `34 2a 00` | `3a` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | K | none |
| Other Fine Art Paper 2 | `30 22 03` | `34 2b 00` | `3b` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | K | none |
| Canvas | `30 19 03` | `36 1e 00` | `2d` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | K | none |
| Hagaki A | `30 08 02` | `34 09 00` | `38` | 600 | 10 × `24 00 06`, empty | `CMYKcmRkHP` | K | none |
| Ink Jet Hagaki | `30 0d 02` | `34 09 00` | `1b` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | k | none |
| Hagaki | `30 08 02` | `34 09 00` | `07` | 600 | 10 × `24 00 06`, empty | `CMYKcmRkHP` | K | none |
| Printable disc (recommended) | `30 0c 02` | `3a 12 00` | `1f` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | k | none |
| Printable disc (others) | `30 0c 02` | `3a 12 00` | `20` | 600 | 9 × `04 00 10`, `24 00 06`, empty | `CMYKcmRkHP` | k | none |

Lines per block (`ESC (J`) are 16 at 1200 dpi, 8 at 600 dpi. In the 1200 dpi modes
without CO the P and Q channels carry no lines; likewise the unused black.

- Gutenprint already has the codes of Plain, Glossy II, Pro Platinum, Luster,
  Semi-gloss, Matte, Museum Etching, Canvas, the three Hagaki types and both disc
  types (from other Canon models). Pro Platinum N, Crystal Grade, Premium Matte,
  Premium Fine Art Smooth and Rough, Other Glossy Paper (both) and Other Fine Art
  Paper 1 and 2 are new. `(c` byte 2 is not unique: `23` serves Other Glossy (Wide
  Margins), Premium Matte and both Premium Fine Art papers; `(P` media is.
- The media code follows the paper setting, not the size: Pro Platinum sends `33` on
  all 23 sizes (batch 02). The `43` in the first exploratory Letter jobs is **Photo
  Paper Pro Platinum N**.
- **The driver picks quality, tray and size for some papers.** Quality High (`(c`
  byte 3 `03`) for Crystal Grade, both Other Glossy, Premium Matte, both Premium Fine
  Art, both Other Fine Art and Canvas; the Art Paper Margin 30 size for Other Glossy
  (Wide Margins) and every Fine Art Papers entry; the manual feed slot for Museum
  Etching, Premium Matte, both Premium Fine Art and Canvas.
- **`ESC (l` byte 0 is the paper source:** `34` rear tray, `36` manual feed slot,
  `3a` disc tray (Gutenprint's model_id 3 << 4 | slot 4, 6, 0xa). Byte 1 is the media;
  byte 2 is `10` on Premium Matte and Premium Fine Art Rough, `00` otherwise
  (meaning unknown).
- **`ESC (U`** (not in Gutenprint): one per job on Crystal Grade, Premium Matte and
  both Premium Fine Art papers, 1691 bytes, between `ESC (m` and `ESC (r`. Its bytes
  look random (encrypted or compressed). The raster does not depend on it: Crystal
  Grade's raster is byte-identical to Pro Platinum N's, which has no `ESC (U`.
- **Papers that share a raster** (byte-identical planes, different setup bytes):
  Pro Platinum N and Crystal Grade; Luster and Semi-gloss; Museum Etching and Other
  Fine Art Paper 1; Canvas and Other Fine Art Paper 2; Premium Fine Art Smooth and
  Rough; Hagaki and Hagaki A. Within a pair only the setup bytes differ; what the
  printer does differently with them is not known. Museum Etching gives the same
  raster at Standard as Other Fine Art Paper 1 at High.
- **Disc:** `ESC (P` size `5c`, page 3572 × 7560 (1/600 in, 151 × 320 mm), the
  standard margins.
- `(c` byte 3 is the quality: `01` Fast, `02` Standard, `03` High. Canon's driver
  offers only these three, and Fast only on Plain paper. Byte 1 is `32` for
  Grayscale Printing (`30` otherwise); on Plain it still uses the colour inks.
- **High on Pro Platinum and Plain** changes nothing else: on Pro Platinum the
  raster is byte-identical to Standard (job #16 against #8), so the printer does
  the extra passes itself. **High on Glossy II** switches to the Pro Platinum
  format (1200 dpi, 2-bit, 11 channels with Q), with its own ink amounts.
- **Fast on Plain** is 1-bit, CMYK only (Matte Black for K).
- `ESC (P` size `34` = 4x6, `0d` = Letter (Gutenprint's codes). `ESC (t` header
  `80 80 01` is Gutenprint's default.

### Geometry

`ESC (p` has **exactly Gutenprint's `setPageMargins2` layout** (46 bytes):
printable length BE16 and width BE16 in 1/60 in, padding, unit 600, then BE32
left, top, area width, area length, 0, 0, paper width, paper length (1/600 in).

| | first fields | left | top | area | paper |
|---|---|---|---|---|---|
| 4x6 bordered | `01 56` `00 e0` (342, 224) | 80 | 70 | 2240 × 3412 | 2400 × 3600 |
| 4x6 borderless | 0, 0 | −66 | −47 | 2533 × 3766 | 2400 × 3600 |

Bordered margins: left/right 80, top 70, bottom 118 (1/600 in), matching the
"Windows seems to use 9.6 / 8.4 pt" comment in Gutenprint. Borderless overspill
is 66 left, 67 right, 47 top, 119 bottom; Gutenprint's generic borderless values
(−8/−8/−6/−15 pt = −66/−66/−50/−125) are close but not equal.

**Every paper size (batch 02, Pro Platinum, `captures/2026-12-21/sizes__*`):** the
`ESC (P` size code is the same bordered and borderless, and only the size code and
the `ESC (p` geometry change between sizes; media 0x33 throughout. Bordered margins
are 80/80/70/118 (±1 from rounding the paper to 1/600 in) except Letter and Legal,
151/149/70/118 with `ESC (p` byte 7 = 0x07. The Art Paper Margin sizes have their own
size codes and 708–710 (30 mm) at the top and bottom. Borderless overspill is
66/66–67/47/118–119 on every size, and `ESC (p` byte 7 is 0 there even for Letter.

| Size | code | | Size | code | | Size | code |
|---|---|---|---|---|---|---|---|
| A5 | 01 | | 4x6 | 34 | | Letter (Art 30) | 60 |
| A4 | 03 | | 5x7 | 37 | | 11x17 (Art 30) | 8c |
| A3 | 05 | | 8x10 | 49 | | A4 (Art 30) | 5e |
| B5 | 08 | | 10x12 | 48 | | A3 (Art 30) | 5f |
| B4 | 0a | | 14x17 | 47 | | A3+ (Art 30) | 61 |
| Letter | 0d | | L (89x127) | 32 | | Hagaki | 14 |
| Legal | 0f | | 2L (127x178) | 33 | | Hagaki 2 | 39 |
| 11x17 | 11 | | A3+ (329x483) | 2c | | Disc tray K | 5c |

Borderless sizes in Canon's driver: Letter, A4, A3, A3+, 4x6, 5x7, 8x10, 10x12, 14x17,
L, 2L, Hagaki.

**Custom sizes: not captured.** Gutenprint's Canon driver sends size code `00` for a
custom size [G]; the driver (0.5 on) does the same, with the page's own dimensions in `ESC (p`
and the standard margins (extrapolated, untested on paper).

**Borderless enlargement** is the driver's, not the printer's: the job only says where
ink may go. At the default *Amount of Extension* Canon enlarges the page about the
paper's centre by one factor both ways, so that the picture is 42/600 in wider than
the paper on each side: (paper width + 84) / paper width, 1.035 on 4x6, 1.0167 on
Letter, 1.0101 on 14x17 (measured on every borderless size against its bordered
capture, ±0.0005). The slider at its minimum does not enlarge at all (1.000); at its
maximum the overhang is 66, the ink's reach past the side edges (1.055 on 4x6). The
ink area in `ESC (p` is the same at every slider position. The picture also ends up
0.6–1 mm lower than centred (+30 to +49 at 1/1200 in), not yet modelled.

**`ESC (e` counts blocks in multi-raster mode** (16 lines at 1200 dpi, 8 at 600
dpi: 1/75 in either way). Gutenprint already divides its top margin by lines per
block. With this, every decoded patch lands within ~0.02 in of where the chart
puts it, on all media, bordered and borderless. Canon's driver also uses
`ESC (e n` mid-page to skip blank bands; Gutenprint instead sends every block.

**`ESC (N` is new**: Gutenprint doesn't know it. It's the only command with a
**32-bit** length (`ESC ( N <len32 LE>`). Every one seen has sub-command `F` (a
raster block, `F` alone = all lines blank). Gutenprint sends `ESC (F` with a
16-bit length instead; whether the PRO-10 accepts that is for the replay tests.

### Raster formats

- `02 00 04` / `02 00 03`: 2 bits per pixel, MSB first, values 0–3 / 0–2.
- `04 00 10`: 4 bits per pixel (two per byte, high nibble first). Declares 16
  levels; values seen go up to 8 (k on matte), mostly 1–3.
- `24 00 06` (packed flag 0x20, 6 levels): **3 pixels per byte**, proven by
  geometry. **Not** Gutenprint's base-6 table (`twelve2eight2`): Canon sends
  codes up to 237. The code for pixel levels (a, b, c), each 0–5, is

      (a ≥ 3) << 7 | (b ≥ 3) << 6 | (c ≥ 3) << 5 | 9·(a mod 3) + 3·(b mod 3) + (c mod 3)

  Bits 0–4 are three base-3 digits, first pixel most significant, and bits 7, 6, 5
  add 3 to pixels 0, 1, 2. That gives 6 × 6 × 6 = 216 codes. Evidence, from the
  batch 02 fine ramps on Plain and Glossy II:
  - In all 26 captures with packed channels (90 million bytes, 96 distinct
    codes), bits 0–4 never exceed 26. With random codes this would happen
    about once in 100,000 tries.
  - As a ramp darkens, codes arrive in groups that hold every arrangement of
    one set of levels: 1, 3, 9 (one pixel at 1), then 4, 10, 12, …, 26 (2, 2, 2),
    then 56, 84, 136 (2, 2, 3), then 114, 166, 194 (2, 3, 3), then 224 (3, 3, 3,
    solid cyan). Black continues with 225, 227, 233 (3, 3, 4), then
    228, 234, 236 (3, 4, 4), and ends at 237 (4, 4, 4). Each step adds one third
    of a level, as an ordered dither would.
  - Of the six ways to give bits 7, 6, 5 to the pixels, this one gives the
    smallest spread of levels inside a byte (0.80 against 0.99 to 1.21).
  - The mean level of each ramp's main ink rises at every step.

  Level 5 is never sent; the highest is 4 (solid black is 4, 4, 4).
- Dot levels actually used (all Pro Platinum captures): level 3 never appears
  on any channel. Level 2 appears only on k (solid black: about 2/3 of its dots),
  m, and a handful of M/Y/R dots. Every other channel uses only level 1.
- Canon's PackBits (322,552 captured lines) decodes like any PackBits, but its
  choices differ from a plain encoder, so `pro10re.writer` output is 3.4% larger
  and not byte-identical (it parses back pixel-identical). Observed rules:
  leading zero bytes become runs (128 max each); in 2-bit lines the first byte
  after them is always its own 1-byte literal; 2-byte repeats inside a literal
  stay in the literal, but after a run they become a 2-byte run; the last byte of
  a line is often split off a preceding literal (rule not found). In the 4-bit
  lines the leading-zero skip is rounded down to an even byte count and the
  first literal is not split. The printer only needs valid PackBits, so this
  only matters for byte-exact comparison with captures.

### Channels

| Ch | Ink | Evidence |
|---|---|---|
| C | Cyan [P] | dark tones of gray ramp; green/blue patches; not in highlights |
| M | Magenta [P] | single_magenta, red, blue |
| Y | Yellow [P] | single_yellow is ~100 % Y |
| K | **Matte Black** [P] | plain, fine-art, canvas, Hagaki and Hagaki A (single_black/plain is ~100 % K); empty on the photo papers, Matte Photo Paper, Ink Jet Hagaki and discs |
| c | Photo Cyan [P] | highlights of gray ramp; sRGB cyan is mostly c |
| m | Photo Magenta [P] | highlights; skin tones |
| R | Red [P] | single_red: R 0.28, M 0.18 |
| k | **Photo Black** [P] | single_black on Pro Platinum is pure k; every photo paper, also Matte Photo Paper (!), Ink Jet Hagaki and discs |
| H | Gray [P] | single_gray50 is mostly H; gray ramp midtones |
| P | Chroma Optimizer, layer 1 [P] | glossy media only (the Photo Papers menu but Matte); none on matte, fine art, plain, Hagaki or discs |
| Q | Chroma Optimizer, layer 2 [P] | glossy media in the 1200 dpi modes (Pro Platinum, N, Crystal Grade, Other Glossy, Glossy II High) |

Uppercase = full-strength ink, lowercase = light/photo version, as in Gutenprint.

**Physically confirmed (replay R6 ink map, 2026-12-20):** each channel printed
alone on glossy 4x6 gave cyan, magenta, yellow, black, lighter cyan, pink,
red-orange, black, gray, and nothing visible for P and Q (clear ink). So the
table holds; P/Q are CO, the only clear ink. K (Matte Black) does print on
glossy media when sent; Canon's driver just never sends it there.
The black patch on glossy paper uses k alone: no CMY under it.

**P and Q (Chroma Optimizer).** The printer has 10 inks and CO is the only one
not otherwise accounted for, so both are CO data. On Pro Platinum's gray ramp
P is highest in light tones (0.24 of max at 80 % white) and falls to 0 at black,
while Q rises with density (0 in highlights → 0.15 at black). So P evens out
gloss where there is little ink and Q coats the dense areas. Glossy II gets only
P (600 dpi, packed format) and Matte/Plain get neither. Blank paper gets no CO
in any mode (driver default, presumably "Auto").

**How Canon mixes inks** (Pro Platinum, Standard; `primaries` and `gray_ramp`
captures, percent of pixels inked, all level 1 unless noted):

| Patch | Canon's inks |
|---|---|
| Black | k 100% (two-thirds level 2), nothing else |
| Red | R 84%, M 55%, Y 12%, m 11% |
| Green | c 67%, Y 56%, C 4% |
| Blue | C 47%, M 49%, c 29%, m 32% |
| Cyan (sRGB) | c 84%, Y 8%, C 1.5% |
| Magenta (sRGB) | m 90%, M 52%, c 34% |
| Gray ramp 242→191 | c, m, Y only (m ≈ 2×c ≈ 5×Y) |
| Gray ramp 178→89 | H rises 23% → 98%, c/m/Y fade, a little C/M/Y |
| Gray ramp 76→13 | H full then falling, k rises 8% → 95%, C/M/Y 8–18% |

So the driver color-manages sRGB into the gamut: light inks carry the pale
primaries, Red replaces most of the M+Y in reds, Gray carries neutrals, and only
pure black uses level 2.

**Canon's full colour table [P]** (`rgb_cube9` capture: 729 patches, R, G, B each
in 0, 32 … 224, 255; measured by `tools/canon_lut.py`, stored as mean dot level per
channel in `data/canon_proplat_std_cube9.npz`; printed on Letter as Photo Paper Pro
Platinum N, media byte `0x43`, see the Chroma Optimizer point below):

- **Smooth enough for a 9-level cube.** Tetrahedral interpolation of it predicts
  Canon's own 4x6 gray ramp and colour ramps (steps between the nodes) within 0.7%
  ink on average. The one exception is the corner below:
- **Exact black is special.** (0,0,0) is k only (166%: every pixel, two-thirds at
  level 2) plus Q. Its neighbours are not: (0,0,32) is C 77, M 81, k 55; gray 13 is
  C 17, M 13, Y 9, k 95, H 19. Canon special-cases pure black; near-black is a
  rich black.
- **Level 2 means "more than 100%".** A channel reaches level 2 only once every
  pixel holds a level-1 dot (mean level > 1.0), except M, which starts some level-2
  dots from about 0.7.
- **Chroma Optimizer follows the paper setting, not the size.** The cube above comes
  from the first exploratory Letter jobs, which carry `ESC (P` media byte `0x43`, and
  their P/Q table differs from Pro Platinum's: gray 128 gets P 19, Q 25 there, but
  P 32, Q 19 on Pro Platinum. The colour inks are the same. Pro Platinum sends `0x33`
  on Letter as on 4x6 and uses the 4x6 P/Q table (batch 02 media check,
  `captures/2026-12-21/sizes__proplat__std__letter.prn`); `0x43` is Photo Paper Pro
  Platinum N (batch 02 part D). Plus Glossy II likewise uses one
  table on every size (part A, first run). P + Q stays near 50% through the midtones. P/Q are per pixel (flat inside a
  patch, nothing in the white gaps).
- **Halftone: not a tiled matrix.** In a flat area, dot positions repeat only weakly
  at 128 dots (10% agreement against 4% by chance), so this is most likely error
  diffusion with a 128-dot threshold modulation, not an ordered dither we could copy.
  Channels are coordinated for some pairs: Y dots avoid C (overlap 0.16× chance)
  and H (0.08×). Other pairs overlap about as often as chance. P on its own is
  strongly periodic (every third column).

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
IPP as `application/octet-stream` (`tools/send_job.sh`). **M1 (2026-12-20):** an
unmodified Canon capture sent this way printed correctly. No handshake or status
exchange is needed. Replays R3/R5/R6 (2026-12-20): Gutenprint's 16-bit `ESC (F`
blocks print the same as Canon's `ESC (N … F`, and so does a raster re-encoded by
`pro10re.writer`. IPP reports a job `completed` once its data is received, while the
sheet is still printing; a job sent then meets `spool-area-full-report` and a slow
upload. See `replays/LOG.md`.

## Maintenance jobs (not captured)

Canon's maintenance commands are BJL lines: `@Cleaning=1ALL` (cleaning),
`@Cleaning=2ALL` (deep cleaning), `@TestPrint=NozzleCheck` (Canon's GPL cnijfilter
`util_cmd.h`; Gutenprint's `commandtocanon` [G]). Gutenprint sends them in one
`BJLSTART` … `BJLEND` block. A PRO-1 nozzle check from Canon's Windows driver, posted
on Canon's community forum, wraps them like a print job: IVEC `StartJob` / `ModeShift`,
a BJL block `ControlMode=Driver` + `$JobType=Mnt`, one `ControlMode=Common` +
`SetTime=` (+ `SetSilent=OFF`), one with the command, then `EndJob`, with no page and no
`ESC @`. `commandtopro10` sends that framing (without `SetSilent`). On the PRO-10 the nozzle
check and cleaning work this way (2026-12-21) [P]; deep cleaning not yet run.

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
| `ESC (e` | AdvancePaper | skip n raster lines (BE16 or BE32); **n blocks** in multi-raster mode [P] |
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
  `H` (gray?), `R`, `G`. PRO-10 mapping: see the channel table above.

## Open questions

- Which part of the XML wrapper is needed (StartJob, ModeShift ijmode=1,
  EndJob)? Only matters if Gutenprint's existing strings ever need changing.
- **Black on Matte Photo Paper:** Canon's driver sends it in `k` (Photo Black)
  and leaves `K` empty, though it uses `K` on every fine-art paper. Either the printer routes `k` to Matte Black when the
  media code is matte, or Canon really uses Photo Black on that paper. A real
  print would settle it (Matte Black looks much deeper on matte paper).
- How much ink each `24 00 06` level puts down (the code itself is solved,
  see Raster formats). **[D]** No code table is stored in the clear in Canon's
  driver package (PRO-10 series Printer Driver 1.06): the bit layout above
  explains why. The driver keeps its per-media data in `cnb_4100.tbl`,
  "DataBase Management System for Canon Inkjet Printer": an index naming each
  media's ICC profile (`CNBBE*.icm`, about 20), then about 1.3 MB of records
  that are not zlib, deflate, LZMA or bzip2.
- What the `04 00 10` levels mean (dot sizes / counts), and why k reaches 8.
- 2-bit levels 1/2/3: the ink map (R6) shows density rising 1 < 2 < 3, with level 2
  at 50% coverage close to level 1 solid (suggests drop count, not drop size).
  Level 3 prints although Canon never sends it. Measure, don't guess, once there
  is a way to measure.
- How the CO amount is computed, and what the driver's Chroma Optimizer
  setting (Auto / Overall) changes.
- What `ESC (U` holds, and what `ESC (l` byte 2 (`10` on Premium Matte and Premium
  Fine Art Rough) changes.
- Gutenprint's CUPS filter with `StpiShrinkOutput=Crop` or `Expand` gives an
  all-black page on the PRO-10 (k everywhere). The default, Shrink, works but
  scales a 4x6 page unevenly (0.931 × 0.944) into the printable area. Generic
  Gutenprint code, not investigated yet.
