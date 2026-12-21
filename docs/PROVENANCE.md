# Provenance rules

This project will be published (GPL-2.0-or-later), and may one day be offered to
Gutenprint. Every piece of knowledge in it needs a recorded origin, so reviewers
can see where it came from and decide what they accept.

## Sources

| Marker | Source | Use in published code |
|---|---|---|
| **[P]** | **Captures of Canon's driver output** for our own test images on our own printer, plus the printer's own answers (IPP, device ID, status) and our own prints | free to use |
| **[G]** | **Gutenprint source** (GPL-2.0-or-later), and Canon's own GPL Linux driver source (cnijfilter) | free to use (same licence) |
| **[D]** | **Reverse engineering of Canon's driver**: unpacking the package, static analysis, AI-assisted decompilation | as *facts and descriptions* only, see below |
| — | Public documents: Canon manuals and spec sheets, IPP/PWG standards, public forum posts | free to use |
| **[X]** | **Extrapolation**: a setting not captured, built from the captured ones (for example Canon's High quality code on a paper captured only at Standard) | allowed, flagged in `driver/README.md` and `docs/pro10-capabilities.md` and marked "X" in the code, until a capture or a print confirms it |

Reverse engineering Canon's driver is allowed (decision of 2026-12-20).
Preferably it starts once a base driver works (PLAN Phase 7), so every finding
can be tested right away.

## Rules for [D] material

1. **Describe, then reimplement.** Findings go into `docs/protocol/` as
   descriptions: what a table means, which values it holds, how a rule
   behaves. Code is written from those descriptions. **Never paste decompiled
   code** into this repo or into Gutenprint.
2. **Canon's files stay local.** Driver binaries, Ghidra projects, decompiled
   output and extracted files live in `re/`, which is git-ignored and never pushed.
   Canon's raw captured jobs live in `captures/`, also git-ignored: we publish what
   we learned from them, not the jobs.
3. **Don't redistribute Canon's data verbatim.** Canon's ICC profiles and tables
   may be used locally for comparison and personal printing. Published code
   uses our own values, derived and checked against captures and prints, unless
   we decide otherwise for a specific case and record why in PLAN.md.
4. **Mark it.** Every fact from decompilation carries **[D]** and names the file
   or function it came from, so the upstream submission can state openly what
   came from where.

## Where the driver's non-captured parts come from

- **Maintenance** (`driver/src/commandtopro10.c`): the BJL commands
  `@Cleaning=1ALL`, `@Cleaning=2ALL` and `@TestPrint=NozzleCheck` are in Canon's
  GPL cnijfilter source (`util_cmd.h`) and Gutenprint's `commandtocanon` [G]. The
  framing (IVEC job wrapper, a `ControlMode=Driver` / `$JobType=Mnt` BJL block,
  then `ControlMode=Common` / `SetTime`) follows a public Canon Community forum post
  of a PRO-1 nozzle check sent from Canon's Windows driver, plus our own print-job
  wrapper [P]. Nozzle check and cleaning confirmed on the PRO-10 (2026-12-21) [P];
  deep cleaning [X] until it's run.
- **Custom page sizes**: ESC (P size code 0x00, as Gutenprint's Canon driver sends
  for custom sizes [G]; the custom range is Canon's spec.
- **Fast quality on plain paper**: the setup is captured [P]; the ink amounts are
  fitted from Canon's Fast and Standard ramp captures (`tools/plain_modes.py`) [P, X].
- **Grayscale**: the conversion (BT.601 luma) and plain paper's gray ink mix are
  measured from Canon's grayscale captures [P]; grayscale on the other papers is [X].
- **ESC (U blocks** (Crystal Grade, Premium Matte, Premium Fine Art): not copied
  (decision of 2026-12-21). Those papers print in another paper's captured setup [X].

## Not used

- **TurboPrint, in any form.** We don't run it, capture its output, inspect its
  files, or use it as a quality benchmark. (Decision of 2026-12-20.)
- Any proprietary SDK, header or document under NDA.

## Record keeping

- Every capture has a `.json` sidecar: driver version, OS, test image, every
  driver setting (see [captures/README.md](captures/README.md)). Captures and
  sidecars stay local.
- Every fact in `docs/protocol/` carries a marker ([P], [G], [D]) and names its
  capture(s), file or function.

*This is a working policy, not legal advice. Canon's driver license may itself
restrict reverse engineering. Reverse engineering for interoperability is
treated differently from country to country.*
