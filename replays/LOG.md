# Replay log

Jobs sent to the real PRO-10 with `tools/send_job.sh`. Generated `.prn` files are
git-ignored; rebuild them with the command given (the output sha256 must match).
Captures and the rewrite tool are deterministic.

## R1 — 2026-12-20 — M1: unmodified Canon capture ✅

- Job: `captures/2026-12-20/single_black__proplat__std__a.prn` (sha256 `03fdb192329623ff…`), sent as is.
- Paper: 4x6 glossy photo paper, rear tray. IPP job 27: `completed`, `job-completed-successfully`
  (the printer reports `job-media-sheets-completed = 0` even for a printed sheet).
- Result: 1 in black square, centered, deep even black (user photo). **The printer needs
  no handshake or status exchange: a one-way IPP Print-Job with the raw job is enough.**

## R2 — Test A: no XML wrapper, Gutenprint-style `ESC (F` blocks, square moved up 2 in

- Build: `bjparse rewrite captures/2026-12-20/single_black__proplat__std__a.prn
  replays/A_noxml_escF_up2in.prn --strip-xml --esc-f --top-shift -150`
  → 805000 bytes, sha256 `2af642f44408b1ef…`. Raster identical to R1, shifted 150 blocks.
- Expect: square at 0.50–1.50 in from the leading edge (R1's was 2.50–3.50 in).
- Sent 16:10:26 (IPP job 32, `completed` after 11 s, printer straight back to idle).
- Result: ❌ **no sheet at all.** The printer discards a job without the XML wrapper (see R4).

## R3 — Test B: XML kept, `ESC (F` blocks only, square moved up 1.5 in

- Build: `uv run tools/bjparse.py rewrite captures/2026-12-20/single_black__proplat__std__a.prn
  replays/B_xml_escF_up1.5in.prn --esc-f --top-shift -113`
  → 805943 bytes, sha256 `d5c18f939d5b99be…`.
- Isolates Gutenprint's block framing (`ESC (F` 16-bit length, blank blocks as 0x80 per line).
- Expect: square 1.00–2.00 in from the leading edge.
- Sent 16:09:37 (IPP job 30, completed).
- Result: ✅ square printed 1.0–2.0 in from the leading edge, deep even black, same as R1
  (photo `replays/photos/2026-12-20_B.jpg`). **Gutenprint's `ESC (F` framing works on the PRO-10.**

## R4 — Test C: no XML wrapper only (Canon `ESC (N` blocks), square moved up 1 in

- Build: `uv run tools/bjparse.py rewrite captures/2026-12-20/single_black__proplat__std__a.prn
  replays/C_noxml_escN_up1in.prn --strip-xml --top-shift -75`
  → 802471 bytes, sha256 `6659a8848c15334b…`.
- Isolates the IVEC XML StartJob/ModeShift/EndJob wrapper (Gutenprint sends none).
- Expect: square 1.50–2.50 in from the leading edge.
- Sent 16:10:12 (IPP job 31, `completed` after 10 s, printer straight back to idle).
- Result: ❌ **no sheet at all.** Only the XML wrapper differs from R1, so **the IVEC XML
  wrapper is required.** It is byte-identical to Gutenprint's `CANON_CAP_XML` strings.

## R5 — Test D: raster re-encoded by our writer, square moved up 0.5 in

- Build: `uv run tools/make_replays.py D` → `replays/D_writer_canonN_up0.5in.prn`,
  830739 bytes, sha256 `28e593f0b08f0990…`.
- R1's planes with the top 608 rows dropped, encoded by `pro10re.writer` (our PackBits,
  Canon `ESC (N` framing, XML kept). Parses back pixel-identical; 3% larger than Canon's
  encoding (PackBits run/literal choices differ, see docs/protocol/README.md).
- Expect: square 2.00–3.00 in from the leading edge.
- Sent 2026-12-20 16:05 to ipp://10.0.0.83:631/ipp/printer (by IP: mDNS unreliable on this
  network). IPP job 28: `completed`, `job-completed-successfully`.
- Result: ✅ square printed 2.0–3.0 in from the leading edge, centred, deep even black
  (photo `replays/photos/2026-12-20_D.jpg`). **A raster encoded by our own writer prints.**

## R6 — Test E: ink map (M3), Pro Platinum mode

- Build: `uv run tools/make_replays.py E` → `replays/E_inkmap_proplat.prn`, 290544 bytes,
  sha256 `3a63d3678d66055f…`. Template R1 (4x6 bordered, Pro Platinum, Standard).
- One row per `ESC (L` channel, top to bottom: 1 C, 2 M, 3 Y, 4 K, 5 c, 6 m, 7 R, 8 k, 9 H,
  10 P, 11 Q. Columns: level 1, 2, 3 at 50% (1-pixel checkerboard), level 1 and 2 solid.
  P and Q have 3 levels, so no level-3 patch. Labels and title in k, level 2.
- Canon's driver never sends level 3 on any channel in any capture; level 2 only on k, m
  and (rarely) M/Y/R. The level-3 column is a probe.
- Row 4 (K, matte black) is pigment that Canon never lays on glossy media: expect it to
  dry slowly and rub off.
- Expect: each row shows one ink; the columns show what levels 1/2/3 mean (drop size or count).
- Sent 16:06, right after job 28 reported `completed` but while that sheet was still printing.
  The printer's spool filled (`spool-area-full-report`), and ipptool gave up waiting for the
  Print-Job reply (`RECEIVED: 0 bytes`). The printer still created IPP job 29, which went
  `processing` then `completed` at 16:08:51. The upload may have been cut short: check the
  photo for missing bottom rows. Fixed in the tools since: `send_job.sh` passes `-T 900`,
  and `send_series.sh` waits for printer-state idle before the next job.
- Result: ✅ complete sheet, all labels down to row 11, so the whole upload arrived
  (photo `replays/photos/2026-12-20_E.jpg`). Rows 1–9: cyan, magenta, yellow, black,
  light cyan, pink, red-orange, black, gray. Rows 10–11 (P, Q) invisible: clear CO.
  Density rises L1 < L2 < L3 in every visible row, so level 3 prints. Row 1 (C)
  shows horizontal banding in all five patches, and the cyan cartridge reads 10%:
  low ink or clogged nozzles, check before judging cyan. **Channel table confirmed (M3).**

# Series 3: first prints through the Linux chain (2026-12-20)

Chain: `cupsfilter -e` with the PPD from our local Gutenprint patch (branch `pro10` in
`third_party/gutenprint`, model "PIXMA Pro10", 1200x1200 Photo, Pro Platinum, 4x6):
pdftopdf → gstoraster → rastertogutenprint.5.3. Input `testimages/out/primaries.pdf`.
Sent by `tools/send_series.sh` to ipp://10.0.0.83:631/ipp/printer.
A dropped job reads `completed` about 10 s after upload; a printed one takes about 50 s.

## R7 — F: Gutenprint as built (6 channels, no BJL)

- `replays/F_gutenprint_primaries.prn`, 2616832 bytes, sha256 `d211807dac66aa76…`. Job 33.
- `ESC (P`, `ESC (m` already patched to Canon's bytes (size code 0x34, last byte 0xff, `(m 00`).
- `ESC (t` declares C M Y c m k only (slots K R H P Q = `00 00 00`), `ESC (L "CcMmYk"`.
- Result: ❌ no sheet.

## R8 — G: F plus Canon's BJL block

- `uv run tools/make_replays.py G` → `replays/G_gutenprint_plus_bjl.prn`, sha256 `51cb3072bc75703a…`. Job 34.
- Result: ❌ no sheet. BJL alone does not fix it.

## R9 — H: Canon's primaries header, F's raster, 1 k bar

- `make_replays.py H` → `replays/H_canonhdr_gpraster_kbar.prn`, sha256 `df1e7af3c9ec4071…`. Job 35.
- Result: ✅ printed (photo `2026-12-20_H.jpg`). Gutenprint's raster is accepted.
  An out-of-ink error during this job; the user swapped a cartridge (Photo Cyan went 10 → 100).

## R10 — I: Gutenprint's header with Canon's 11-channel `ESC (t` and `ESC (L`, 2 bars

- `make_replays.py I` → `replays/I_gphdr_canon_t_L_2bars.prn`, sha256 `e88786fbef479948…`. Job 36.
- Result: ✅ printed (photo `2026-12-20_I.jpg`). **The printer drops jobs that do not
  declare all 11 channels.** Gutenprint's command order and BJL position are fine.

## R11 — J: H with Gutenprint's `ESC (p`, 3 bars

- `make_replays.py J` → `replays/J_canonhdr_gp_p_3bars.prn`, sha256 `d35a47e556cf1073…`. Job 37.
- Result: ✅ printed (photo `2026-12-20_J.jpg`). Gutenprint's printable-area values are fine.

## R12 — K: Gutenprint patched to declare all 11 channels, no BJL

- Patch: inkset lists K R H P Q at density 0.0 (so `ESC (t` matches Canon's byte for byte),
  new caps field `full_raster_order = "CMYKcmRkHPQ"` for `ESC (L`, blank `ESC (F` blocks
  for channels Gutenprint does not drive. Planes C M Y c m k identical to F's.
- `replays/K_gutenprint11_noBJL.prn`, 2661462 bytes, sha256 `79fad45d38480af5…`. Job 38.
- Result: ✅ printed (photo `2026-12-20_K.jpg`). **First print entirely through the Linux
  chain.** BJL is not needed.
- On H–K the cyan square is blank (faint edge only), green prints yellow, blue prints magenta:
  the C channel lays almost no ink. The job data has C on 100% of the cyan square's pixels
  (level 1, like test E's "L1 full" patch, which printed strong but banded cyan this morning).
  The printer reports Cyan at 10% (`marker-supply-low-warning`). Suspect cyan supply or
  nozzles; check with a reprint of E (R13).

## R13 — E reprinted unchanged (cyan check)

- `replays/E_inkmap_proplat.prn`, sha256 `3a63d3678d66055f…` (same file as R6). Job 39.
- Result: not photographed. The user then replaced the Cyan cartridge (IPP Cyan 10 → 100).

## R14 — E again after the new Cyan cartridge

- Same file. Job 40.
- Result: ✅ row 1 (C) solid cyan in all five patches, **no banding** (photo
  `2026-12-20_E2.jpg`). The banding in R6 and the missing cyan in R9–R12 were the old
  cartridge running dry, not the driver.

## R15 — K again after the new Cyan cartridge

- `replays/K_gutenprint11_noBJL.prn` unchanged. Job 41.
- Result: ✅ all twelve patches carry their inks (photo `2026-12-20_K2.jpg`): green is green,
  cyan and blue print. Color is untuned: the cyan patch is a dark mid-blue (100% C at level 1,
  no photo cyan), blue is near-black (100% C + 100% M, no ink limit), the dark gray is
  purple-tinted. Next: ink amounts, Gray, Red and Chroma Optimizer (Phase 6).

# Series 4: Gray ink and the shade-order fix (2026-12-20)

Gutenprint now drives H as a light shade of k (value 0.4), and `canon_setup_channel`
passes shades dark first (see docs/gutenprint-notes.md, bug 1). Rendered with
`tools/gp_job.sh` (default Shrink placement).

## R16 — L: gray ramp through the Linux chain

- `replays/L_gp_grayramp_gray_ink.prn`, 2681652 bytes, sha256 `c3e0b5187153482d…`. Job 42.
- Expected from the job data: highlights c/m/Y, H rising to 76% at step 13, k taking
  over from step 14, pure black k 100%. Monotonic.
- Result: **printed** (photo `photos/2026-12-20_L.jpg`). Smooth, monotonic and
  neutral-looking, but too dark through the midtones, with a visible jump between
  178 and 166 (where H starts). Gutenprint's tone curve is not Canon's.

## R17 — M: primaries through the Linux chain, shade fix

- `replays/M_gp_primaries_shadefix.prn`, 3069783 bytes, sha256 `f375880321a239b5…`. Job 43.
- Green now gets C 100% (was 56%, wrapped). Saturated patches still use 100% dark ink.
- Result: **printed** (photo `photos/2026-12-20_M.jpg`). Every ink prints, but the page is
  dark and oversaturated: blue is near black, cyan a medium blue, grays too dark.
  Saturated colours carry about 200% ink where Canon uses 100–160%.

# Series 5: Canon's colour table (2026-12-20)

Canon's own RGB -> ink table, measured from the 729-patch cube capture
(`tools/canon_lut.py` -> `data/canon_proplat_std_4x6.npz`), applied by
`tools/pro10re/color.py`: tetrahedral interpolation, then an ordered blue-noise
dither (level 1 first, level 2 only above 100%). Against Canon's own 4x6 gray
ramp and colour ramps the interpolated ink amounts are within 0.7% on average.
Chroma Optimizer (P, Q) is fitted, about 3% rms. Built with
`uv run tools/make_replays.py N O P`; Q with `tools/gp_job.sh`.

## R18 — N: seam test, gray ramp

- `replays/N_seam_gray_ramp.prn`, 7218105 bytes, sha256 `c3c371de74fd3ef1…`.
- Canon's capture, the right half of every patch re-rendered by us. Any step at the
  seam is a difference from Canon (ink amount or dither).
- Result: **printed, no visible seam** (photo `photos/2026-12-20_N.jpg`): our
  rendering matches Canon's. But the whole ramp is far too dark: gray 76 and below
  look black, and the light grays have a pinkish cast.

## R19 — O: seam test, colour ramps

- `replays/O_seam_color_ramps.prn`, 8302091 bytes, sha256 `acb28263356ffedc…`.
- Result: **printed, no visible seam** (photo `photos/2026-12-20_O.jpg`).

## R20 — P: ColorChecker, Canon's table

- `replays/P_colorchecker_canon_table.prn`, 26511690 bytes, sha256 `566020b13adfbcd6…`.
- testimages `colorchecker` (the card's 24 sRGB values), turned a quarter turn on the page.
  To be photographed next to the real card and measured with `tools/photo_check.py`.
- Result: **printed, far too dark** (photo `photos/2026-12-20_P.jpg`, patch points in
  `photos/points/2026-12-20_P.json`). Lighting-corrected against the paper:
  mean dE00 16.2 against the card, mean dL* -17.7; neutral 5 at L* 27 instead of 47.
  As N shows this is Canon's own ink recipe, the suspect is the paper.

## R21 — Q: ColorChecker, current Gutenprint

- `replays/Q_gp_colorchecker.prn`, 11100279 bytes, sha256 `063d0dfb7400d8f2…`.
- The same chart through `tools/gp_job.sh` (Gutenprint's own colour, Shrink placement), for comparison.
- Result: **printed** (photo `photos/2026-12-20_Q.jpg`, points `photos/points/2026-12-20_Q.json`).
  Lighting-corrected: mean dE00 9.7, mean dL* +0.6. Grays are close (dE00 1.4-4),
  colours undersaturated (chroma 15-28 low on blues, greens, magenta, reds), cyan
  far too dark (L* 27 instead of 54).

Photo method: the sheet's paper brightness varied 0.6x top to bottom in these
photos (uneven light, phone tone mapping), so `photo_check.py` now divides each
patch by the fitted paper brightness at its position (`<chart>_paper` points).

## R22, R23 — Canon's primaries job, Pro Platinum vs Glossy II settings

- Canon's own captures, unmodified: `captures/2026-12-20/primaries__proplat__std__a.prn`
  (sha256 `e793bbd1802a0e2b…`, job 48) and `primaries__glossy2__std__a.prn`
  (sha256 `ad6b0f353d4ae54a…`, job 49: 600 dpi, 4-bit, 10 channels), both on the same 4x6 paper.
- Question: does the paper behave like Pro Platinum? If the Glossy II job matches the
  card and the Pro Platinum one is dark, the paper takes ink like Glossy II.
- Paper (user, 2026-12-20): Canon's own budget 4x6 glossy, not Pro Platinum.
- Result: **both printed** (photo `photos/2026-12-20_R22-R23.jpg`; the sheet with the
  more orange red is taken to be Glossy II, which uses more R ink). Lighting-corrected
  against the card: gray 191/128/64 at dL* -5/-6/+2 (Glossy II?) and -9/-10/-2
  (Pro Platinum?). The Glossy II setting is only about 4 L* lighter. Decoded, Canon's
  Glossy II grays use about as much ink as Pro Platinum, if a 4-bit level counts drops.

**Measured from the N photo (same method):** Canon's half and ours agree within about
1 L* at every step of the gray ramp. But the same Canon gray-128 recipe reads L* 37 in
the N photo and L* 44-48 in this one, so phone photos carry roughly ±5-10 L* of
absolute error between shots (local tone mapping). Comparisons inside one photo
hold; absolute comparisons with the card are approximate, and patches on white paper
read darker than patches on the card's black frame (for the eye as well:
simultaneous contrast).

## R24 — Canon's own ColorChecker, Glossy II settings

- Canon's capture, unmodified: `captures/2026-12-20/colorchecker__glossy2__std__a.prn`
  (sha256 `95e5f2c38287a7d8…`, job 50). The user printed the chart from the VM with
  "Photo Paper Plus Glossy II", the closest entry to their paper; this is Canon's
  intended rendering of the card's values on that setting.
- Decoded first: per patch Canon's Glossy II ink (4-bit level per 600-dpi pixel, read
  as drops) is within 0.89-1.16x of its Pro Platinum ink (our P), 0.99x overall.
  The Glossy II setting does not lighten the chart.
- Result: **printed, dark like P** (photo `photos/2026-12-20_R24.jpg`, points
  `photos/points/2026-12-20_R24.json`). Lighting-corrected: mean dE00 11.7 against the
  card, mean dL* -10.9; every colour patch 6-19 L* darker and less chromatic,
  neutral 5 at L* 35 against the card's 47 in the same photo. So the darkness of P is
  Canon's colour science (or the surround, see R25), not our copy of it.

## R25 — S: ColorChecker on a black surround

- `replays/S_colorchecker_black_surround.prn`, 31562202 bytes, sha256 `c0b5f2ba3a42f3b2…`.
- P's chart and renderer, but black gaps and a 0.25 in black border like the card's
  frame, label at the top. Question: is the print darker than the card, or does it only
  look darker on white paper (simultaneous contrast, for the eye and the phone's local
  tone mapping)? Photograph S, R24 and P together next to the card.
- Result: **printed (job 51), still dark** (photo `photos/2026-12-20_S.jpg`, points
  `photos/points/2026-12-20_S.json`): mean dE00 16.6, mean dL* -17.5 against the card
  in the same photo, every patch darker. The surround is not the cause: Canon's
  recipe really prints this paper dark. (The print sat in 29% dimmer light than the
  card here, so the magnitude is less certain than R24's.)
- The user, by eye: our print and Canon's (R24) can't be told apart. The user has
  always raised exposure about 3/4 stop before printing, with any driver (Canon,
  TurboPrint, driverless IPP) and on all their papers (this 4x6 glossy, 8x10 matte,
  11x14 semi-gloss), and asked for a profile for these papers that uses less ink.

## R26 — T: ColorChecker, "budget" profile (+3/4 stop)

- `replays/T_colorchecker_budget.prn`, 23292590 bytes, sha256 `4b34d03240db5ac2…`.
- P's chart, but the image lifted 3/4 stop by `color.exposure` before Canon's table
  (linear-light gain up to linear 0.5 = sRGB 188, then a Reinhard shoulder to white:
  ColorChecker grays n8/n6.5/n5/n3.5 lifted 0.48/0.73/0.75/0.75 stop, against
  R24's measured shortfall of 0.43/0.86/0.91/0.76). 12% less colour ink on the chart.
- Result: **printed (job 52), much closer** (photo `photos/2026-12-20_T.jpg`, points
  `photos/points/2026-12-20_T.json`): mean dE00 5.9 against the card (P 16.2, R24 11.7),
  mean dL* -3.0, near the method's floor (camera fit on the card itself: 4.7). The user:
  "nearly identical", colours a tiny bit off, orange first (measured 5 L* dark, 4 deg too
  red, a little dull). Light grays slightly too light (+2.5), dark gray too dark (-5.7).

## R27 — U: exposure ladder

- `replays/U_exposure_ladder.prn`, 28650036 bytes, sha256 `ce27623891dca3f1…`.
- 13 patches (7 grays, skin, sky, foliage, orange, red) in four columns lifted
  0, 1/2, 3/4, 1 stop; on-screen reference `testimages/out/exposure_ladder.png`.
- Result: **printed (job 53)** (photo `photos/2026-12-20_U.jpg`, points
  `photos/points/2026-12-20_U.json`). The user: +3/4 looks best for the grays. Against
  the card in the same photo, grays mean |dL*| 6.7 / 2.5 / 2.6 / 4.5 and all patches mean
  dE00 10.0 / 5.9 / 4.9 / 4.5 (Canon / +1/2 / +3/4 / +1). At +3/4 the light grays are
  too light (+5 to +7) and the dark too dark, as in T: the lift should fall off with
  lightness rather than be one exposure. Below L* about 22 this photo reads flat
  (the card's own black reads 22: flare), so its deep shadows carry no weight.

## Hawk's Tune: the fitted curve

The user named the profile **Hawk's Tune** (to ship under that name). `tools/tone_fit.py`
turns every gray in T and U into the lift its input needs (via the pooled printer
response), and fits lift(L*) = a (100 - max(L*, 36)) stops per channel in linear
light (`color.lift`): a = 0.0160. Needs 0.32 / 0.58 / 0.78 / 1.00 stop at n8 / n6.5 /
n5 / n3.5, fit 0.31 / 0.55 / 0.78 / 1.02. Against T's +3/4: the same at mid gray,
about 1/4 stop more in the shadows, 1/6 stop less in the light grays, more highlight
separation (243 -> 248 instead of 251).

## R28 — T2: ColorChecker, Hawk's Tune

- `replays/T2_colorchecker_hawks_tune.prn`, 24049216 bytes, sha256 `88713d62f87b3c1c…`.
- P's chart with the fitted curve. Compare with T and the card.
- Printed as job 54 (IPP, 2026-12-20), with V. Photos: `photos/2026-12-20_T2.jpg` (T2 + card),
  `photos/2026-12-20_V.jpg` (V + card), `photos/2026-12-20_V-T2.jpg` (both sheets + card,
  portrait). Points in `photos/points/`.
- The two single-sheet photos cannot be measured: the camera fit misses the card's own
  black by 23-25 dE00 (mean 6.4-6.7; 3.6 in the combined photo). The phone's tone mapping
  was not uniform across those frames. Numbers below are from `2026-12-20_V-T2.jpg`.
- T2 against the card: mean dE00 5.4 (T: 5.9), mean dL* -0.2 (T: -3.0). Grays n8 / n6.5 /
  n5 / n3.5 / black dL* -1.8 / -2.2 / +2.4 / +3.3 / +3.9: still a little dark in the light
  grays and light in the shadows. Grays read a* +2 to +4 (slightly pink). What is left
  is chroma: yellow green -32, orange yellow -18, purplish blue -17, moderate red -16,
  bluish green -15, green -13, red -12, cyan -10. The lift accounts for only a little
  of that: per channel it lowers the input's chroma by 1.3 on average, and +3/4 exposure
  raises it by 5. Orange: L* 60.9 vs 62.6, dC -8.2, hue 2 degrees redder (61 vs 63).

## R29 — V: tone ladder around the fit

- `replays/V_tone_ladder_fit.prn`, 28338795 bytes, sha256 `5e862ce5ba71d788…`.
- The ladder's 13 patches in four columns: T's +3/4 exposure, then the fitted curve at
  80%, 100% and 120% strength. Shows by eye which strength matches the card; its photo
  adds near-target points to `tone_fit.py`.
- Printed as job 55, with T2; measured from `photos/2026-12-20_V-T2.jpg` (see R28).
- dL* against the card, per column (+3/4, fit -20%, fit, fit +20%):

  | patch | +3/4 | fit -20% | fit | fit +20% |
  |---|---|---|---|---|
  | neutral 8 | +1.7 | -3.8 | -1.5 | +0.2 |
  | neutral 6.5 | +3.2 | -5.2 | -1.4 | +1.6 |
  | neutral 5 | +0.6 | -1.9 | +1.3 | +5.2 |
  | neutral 3.5 | -2.5 | -1.9 | +1.0 | +5.1 |
  | dark skin | -5.5 | -5.8 | -2.5 | +1.8 |
  | light skin | -1.4 | -7.5 | -4.7 | -1.7 |
  | blue sky | -3.9 | -7.0 | -3.3 | +0.3 |
  | foliage | -4.9 | -6.0 | -2.2 | +2.2 |
  | orange | -3.3 | -5.5 | -4.4 | -1.5 |
  | moderate red | -2.2 | -5.8 | -3.4 | -0.8 |
  | grays mean abs dL* | 1.6 | 2.7 | **1.4** | 2.6 |
  | all mean dE00 | 4.4 | 6.1 | 4.8 | 4.5 |

- The fit column is the best on the grays. Both charts in the photo agree on the
  pattern: the light grays need a little more lift and the deep shadows a little less.
  The colour patches print 2-5 L* darker than the grays at the same lift.

## Hawk's Tune refit (T, U, V-T2)

`tone_fit.py` with V-T2 added (its four ladder columns and T2's chart). Mean needs, in
stops at n8 / n6.5 / n5 / n3.5:

| photo | n8 | n6.5 | n5 | n3.5 |
|---|---|---|---|---|
| U | 0.25 | 0.54 | 0.74 | 1.00 |
| T | 0.40 | 0.65 | 0.83 | 1.21 |
| V-T2 | 0.38 | 0.61 | 0.71 | 0.91 |
| pooled | 0.36 | 0.60 | 0.73 | 0.95 |
| line, a = 0.01548 | 0.30 | 0.53 | 0.76 | 0.99 |
| curve a d - b d^2 | 0.35 | 0.58 | 0.77 | 0.93 |

The straight line refits to a = 0.0155 (printed: 0.0160), well inside V's +-20%.
Its shape is a little straight: weighted rms 0.092 stop, against 0.081 for
a d - b d^2 (d = 100 - max(L*, 36)), a = 0.01945, b = 0.0000756. That curve is now
Hawk's Tune (`color.HAWKS_TUNE`). It is monotone, with slope 0.48 at white and 1.91
at most. It differs from the printed line by at most 3 levels: 52 -> 72.5 (74.7),
85 -> 115 (118), 160 -> 191.5 (189.7), 200 -> 222.7 (220.1). That is about +1 L* in
the light grays and -0.5 L* in the deep shadows, smaller than the photo-to-photo spread
(+-0.1 stop, about 2 L*). `make_replays.py` pins T2 and V at the printed a = 0.0160;
both regenerate byte-identical.

## Hawk's Tune colour correction (`tools/colour_fit.py`)

The user approved a colour correction for Hawk's Tune (orange, greens, cyan, blues, pink
grays). Across all chart photos (P, R24, S, T, T2) the errors repeat: grays read a* +1 to
+5 (Canon's own R24 too); orange, orange yellow and yellow print redder; greens, cyan,
purplish blue and yellow green lose the most chroma. `colour_fit.py` takes the two lifted
charts (T, T2), estimates per patch the printer's chroma ratio and hue shift from what it
was sent, and works out what Hawk's Tune must send instead: a chroma gain k and a hue turn
dh per patch. These are smoothed over hue (Gaussian, 25 degrees, weighted by chroma) and
written to `data/hawks_tune_colour.json` with the grays' a*/b* offset by L*.

At full strength: orange x1.22 and +4.8 degrees (toward yellow), red/moderate red x1.3,
blues x1.5 and -5 degrees, greens x1.5-1.6, bluish green x1.9, cyan x1.7. Grays a*
-1.3 (L* 49) to -4.0 (L* 89). `color.colour_correct` applies it in CIELab of the input
after the tone curve, keeps L*, and rolls chroma off toward the sRGB cube's surface (the
hue turn and gray offset fade out there), so pure primaries and secondaries are unchanged
and ramps stay smooth. Photos likely overstate the chroma loss (glossy reflections, a
camera fitted on card pigments). By eye, T looked "nearly identical", so the strength is
chosen by eye.

## R30 — W: ColorChecker, colour correction at half and full strength

- `replays/W_colorchecker_colour.prn`, 22880093 bytes, sha256 `1529eb42e568b94a…`.
- Two ColorCheckers (0.45 in patches) on one portrait sheet, both through the refit
  Hawk's Tune curve. Top: colour correction at half strength; bottom: full.
- Printed as job 56 (IPP, 2026-12-20).
- Photo `photos/2026-12-20_W.jpg` (sheet beside the card; camera fit mean 4.2 dE00). The
  user: "I can barely tell them apart. I think the full color correction is better,
  especially for the teal ... The blues could maybe be a tad more saturated?"
- Against the card: half mean dE00 3.75, **full 3.47** (T2 5.4, T 5.9: the best chart
  yet). Grays at full: a* 0.0 / +1.3 / +1.2 / +1.2 at n8..n3.5 against the card's -1.7 / -0.5 /
  +0.7 / +1.8 (the pink is gone; T2 read +3.6 to +4.0). Orange dE00 2.3. Left: blue dC
  -8.2 and purplish blue -5.8, both 6-8 degrees short of purple (the hue-only table had
  turned them away, pooled with blue flower and blue sky, which need the opposite);
  yellow green dC -17.6 (near the cube's surface); cyan L* -10.9 (the camera misses the
  card's own cyan by 9.8 dE00, so cyan is not trusted); bluish green L* -7.5.
- W's chroma matched what T2's transfer predicted (purplish blue 0.86, yellow green
  0.76 of the card), so the model holds across photos.

## Refit with W (R31 inputs)

- Tone: `tone_fit.py` with W's grays: needs 0.37 / 0.60 / 0.72 / 0.91 stop at n8..n3.5,
  curve a = 0.02051, b = 0.0001031 (0.36 / 0.58 / 0.76 / 0.89, rms 0.084).
  `color.HAWKS_TUNE` now carries that and the colour table at full strength.
- Colour: `colour_fit.py` pools T, T2, W half and W full, works from what each was sent
  (so W's applied correction is accounted for), and tabulates k and dh over hue x rel
  (rel = chroma / the largest at that L* and hue; 11 steps) so deep and pale blues
  separate. Smoothing is 20 degrees and 0.12 rel, and the knee is 0.85 (stored in the table).
  W and its tables stay pinned (`hawks_tune_colour_r30.json`) and W regenerates
  byte-identical.

## R31 — W2: Hawk's Tune vs deeper blues

- `replays/W2_colorchecker_blues.prn`, 22716267 bytes, sha256 `d4d8838818a4f2ce…`.
- Top: Hawk's Tune as it would ship (curve above + `hawks_tune_colour_r31.json`, full).
  Bottom: the same with `blue_boost` (now `color.blue_boost`), which gives deep blues (Lab hue near
  290, rel above 0.45-0.6) x1.15 chroma and turns them 5 degrees toward purple; blue sky
  and blue flower are untouched. Chroma sent for blue: W 73, top 83, bottom 98 (hue -67,
  -64, -60); purplish blue: 62, 66, 71 (hue -75, -73, -70).
- Printed as job 57 (IPP, 2026-12-20).
- Result (photo `photos/2026-12-20_W2.jpg`, not measured): by eye the deeper blues are
  "pretty much perfect". **Hawk's Tune ships with them**: `colour_fit.py` now applies
  `color.blue_boost` after the fit, so `data/hawks_tune_colour.json` equals the bottom
  chart's table.

## Seam fix: smoothed gamut surface

Baking Hawk's Tune into a grid for the C filter showed seams: a 1-unit input step moved
the output by more than 10 units on 0.6% of the RGB cube (up to 52), in saturated
yellows, yellow-greens and cyans close to the cube's surface, and some dark blues. The
cause is `max_chroma`: at L* 93 the cube's surface runs along the hue line near yellow,
so the largest chroma jumps from 66 to 93 within 0.14 degrees of hue, and `rel`, the
fade and the roll-off jump with it. No ColorChecker patch sits there, so W and W2 never
showed it.

`colour_correct` now measures the surface with `gamut_chroma`: `max_chroma` tabulated
(`data/srgb_gamut_chroma.npz`, L* step 0.5, hue 0.25 degrees) and smoothed by a Gaussian
of 1 L* and 2 degrees hue. `gamut="exact"` keeps the old behaviour, so W and W2
regenerate byte-identical. Refit with it (the patches' rel barely move):

| | steps > 6 | steps > 10 | worst step |
|---|---|---|---|
| exact (as W2) | 1.61% | 0.58% | 52 |
| smoothed 1 L*, 2 deg | 0.22% | 0.01% | 12 |
| smoothed 2 L*, 4 deg | 0.05% | 0 | 7.5 |

Patches sent against W2's bottom chart: mean 0.07 dE76, blue 1.1 (chroma 98.1 -> 97.1,
same hue), all others under 0.2. The wider smoothing costs blue and yellow 2.5 chroma
each, so the narrower one ships. Pure primaries, white and black still map to themselves.

## R32 — X: the whole CUPS chain, two pages (C filter)

- `replays/X_cups_chain_2pages.prn`, 26691305 bytes, sha256 `c4d4313708471342…`.
- `testimages/out/color_ramps.pdf` + `colorchecker_pair.pdf` (pdfunite) -> `cupsfilter`
  with `driver/ppd/canon-pro10.ppd` (Ghostscript, printable-area raster) ->
  `driver/rastertopro10`, Profile=HawksTune. First job from the C filter, and the first
  multi-page job: page 2 repeats the page setup without a second reset (Gutenprint's
  layout; no capture of Canon's has two pages).
- Printed as job 58 (IPP, 2026-12-20): completed successfully.
- Both sheets came out (photos `2026-12-20_X_p1.jpg` ramps, `2026-12-20_X_p2.jpg`
  ColorChecker pair): page 2 prints after page 1 with no reset between them.

## R33 — borderless 4x6 (C filter)

- `replays/R33_borderless_4x6.prn`, 47170442 bytes, sha256 `72e5f21d75222d09…`.
- Edge test sheet (1200 x 1800 px, 300 dpi): an 8 mm coloured band on each edge (top
  red, bottom blue, left green, right magenta) and 0.3 mm black lines 2 mm and 5 mm
  in from every edge. PDF -> `cupsfilter -o PageSize=4x6.Fullbleed` (Ghostscript gives a
  full-page raster named `4x6.Borderless`, placed 1:1) -> `driver/rastertopro10`,
  Profile=HawksTune.
- Page setup from Canon's borderless capture (`primaries__proplat__std__bl`): ESC (p
  with the length/width fields zeroed, left -66 and top -47 (1/600 in), printed area
  2533 x 3766 on the 2400 x 3600 paper, so 66 / 67 / 47 / 119 past the left / right /
  top / bottom edges. ESC (P unchanged. Our header is byte-identical to Canon's up to
  the raster, except the top-blank count, which depends on the picture.
- Canon enlarges the picture to cover the overspill; ours repeats the edge pixels.
- Printed as job 59 (IPP, 2026-12-20), photo `2026-12-20_R33.jpg`.
- **Result: no white at any edge.** Black lines measured in the photo (about 7 px/mm,
  so +-0.3 mm), distance of the 2 mm / 5 mm lines from the paper edge, three scan
  lines per edge; comparing opposite edges cancels the edge-finding bias:

  | edge | 2 mm line | 5 mm line |
  |---|---|---|
  | top | 2.4 mm | 5.4 mm |
  | bottom | 1.4 mm | 4.3 mm |
  | left / right | the left lines sit 0.35 mm nearer the edge than the right | |

  The picture sits about 0.7 mm towards the bottom and 0.35 mm towards the left, with a
  small skew (about 0.3 deg), well inside the overspill (2 mm top, 5 mm bottom, 2.8 mm
  sides). The page setup is Canon's byte for byte, so this is the paper feed, not the
  driver.

## Note — darktable borderless print, white on two sides (2026-12-20)

- The user printed a borderless 4x6 from darktable 5.6.2 through the installed queue
  (CUPS job 31, `media=4x6.Fullbleed`). It came out borderless on two sides and white
  on the other two.
- A darktable-like full-bleed PDF through `cupsfilter` and our PPD gives a full
  1200 x 1800 raster, and the filter inks to the last line and column, so the chain
  itself fills the page.
- Likely cause: the program leaves a hairline of white at some page edges (rounding),
  the R33-era filter repeated that white into the overspill, and the feed offset seen in
  R33 (0.7 mm down, 0.35 mm left) showed it on two sides. Not confirmed: the job's PDF
  is in the root-only CUPS spool.
- Fix: enlarge the page 3.5% about the paper centre, as Canon's driver does (measured
  1.0350 x 1.0351 from `primaries__proplat__std__bl` against the bordered capture), and
  repeat edge pixels only beyond that. The page edges, and any white hairline there,
  now land outside the paper. Test `test_borderless_crops_white_hairlines`: a page
  with 2 px white lines on every edge prints the same dots within 1.5 mm of the paper
  edge as one without.
- To check on paper (R34, once the printer is running): the R33 sheet with white
  hairlines added at its edges.

## R34 — borderless with white hairlines (prepared, not yet printed)

- `replays/R34_borderless_hairlines.prn`, 15906743 bytes, sha256 `bdedf41760fd3360…`.
- Chart `edges` from `tools/make_testimages.py`: 8 mm colour bands on every edge (top
  red, bottom blue, left green, right magenta), the page's outermost 2 px white, black
  lines 5 mm and 10 mm in from every edge, a centre cross. PDF -> `cupsfilter -o
  PageSize=4x6.Fullbleed -o MediaType=HawksTune` (Ghostscript keeps the hairline: row 0
  white, row 1 near-white) -> `driver/rastertopro10` (3.5% enlargement, b1539b9).
- In the job: no row or column of the ink area is blank; 90-96% of the dots in the
  outer 0.5 mm of each paper edge are inked (the bands are not solid ink).
- Expect on paper: no white at any edge. The lines should land about 3.4 / 8.6 mm from
  the side edges and 2.5 / 7.7 mm from the top and bottom, plus the feed offset from R33
  (picture about 0.7 mm down, 0.35 mm left).
- Better still, print it through the installed queue to test the whole chain:
  `lp -d PRO-10 -o PageSize=4x6.Fullbleed -o MediaType=HawksTune testimages/out/edges.pdf`.
