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
- Result: _pending_

## R3 — Test B: XML kept, `ESC (F` blocks only, square moved up 1.5 in

- Build: `uv run tools/bjparse.py rewrite captures/2026-12-20/single_black__proplat__std__a.prn
  replays/B_xml_escF_up1.5in.prn --esc-f --top-shift -113`
  → 805943 bytes, sha256 `d5c18f939d5b99be…`.
- Isolates Gutenprint's block framing (`ESC (F` 16-bit length, blank blocks as 0x80 per line).
- Expect: square 1.00–2.00 in from the leading edge.
- Result: _pending_

## R4 — Test C: no XML wrapper only (Canon `ESC (N` blocks), square moved up 1 in

- Build: `uv run tools/bjparse.py rewrite captures/2026-12-20/single_black__proplat__std__a.prn
  replays/C_noxml_escN_up1in.prn --strip-xml --top-shift -75`
  → 802471 bytes, sha256 `6659a8848c15334b…`.
- Isolates the IVEC XML StartJob/ModeShift/EndJob wrapper (Gutenprint sends none).
- Expect: square 1.50–2.50 in from the leading edge.
- Result: _pending_

## R5 — Test D: raster re-encoded by our writer, square moved up 0.5 in

- Build: `uv run tools/make_replays.py D` → `replays/D_writer_canonN_up0.5in.prn`,
  830739 bytes, sha256 `28e593f0b08f0990…`.
- R1's planes with the top 608 rows dropped, encoded by `pro10re.writer` (our PackBits,
  Canon `ESC (N` framing, XML kept). Parses back pixel-identical; 3% larger than Canon's
  encoding (PackBits run/literal choices differ, see docs/protocol/README.md).
- Expect: square 2.00–3.00 in from the leading edge.
- Result: _pending_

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
- Result: _pending_
