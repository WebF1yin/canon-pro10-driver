# Provenance rules

This project will be published and, we hope, merged into Gutenprint. Every piece
of knowledge in it needs a recorded origin, so reviewers can see where it came
from and decide what they accept.

## Sources

| Marker | Source | Use in published code |
|---|---|---|
| **[P]** | **Captures of Canon's driver output** for our own test images on our own printer, plus the printer's own answers (IPP, device ID, status) and our own prints | free to use |
| **[G]** | **Gutenprint source** (GPL-2.0-or-later) | free to use (same license) |
| **[D]** | **Reverse engineering of Canon's driver**: unpacking the package, static analysis, AI-assisted decompilation | as *facts and descriptions* only, see below |
| — | Public documents: Canon manuals and spec sheets, IPP/PWG standards | free to use |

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
3. **Don't redistribute Canon's data verbatim.** Canon's ICC profiles and tables
   may be used locally for comparison and personal printing. Published code
   uses our own values, derived and checked against captures and prints, unless
   we decide otherwise for a specific case and record why in PLAN.md.
4. **Mark it.** Every fact from decompilation carries **[D]** and names the file
   or function it came from, so the upstream submission can state openly what
   came from where.

## Not used

- **TurboPrint, in any form.** We don't run it, capture its output, inspect its
  files, or use it as a quality benchmark. (Decision of 2026-12-20.)
- Any proprietary SDK, header or document under NDA.

## Record keeping

- Every capture has a `.json` sidecar: driver version, OS, test image, every
  driver setting (see [captures/README.md](../captures/README.md)).
- Every fact in `docs/protocol/` carries a marker ([P], [G], [D]) and names its
  capture(s), file or function.

*This is a working policy, not legal advice. Canon's driver license may itself
restrict reverse engineering. Reverse engineering for interoperability is
treated differently from country to country.*
