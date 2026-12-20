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
