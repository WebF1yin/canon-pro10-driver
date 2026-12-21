# Plan: open-source Linux support for the Canon PIXMA PRO-10

**Goal:** photo-quality printing on the PRO-10 from any Linux distribution, using
all ten inks, Canon's media types, borderless printing, the manual feed and paper
up to 13×19″, with no proprietary software. The driver is a standalone CUPS
driver in C (`driver/`), released on GitHub as source with `install.sh`, under
GPL-2.0-or-later. No packages. Gutenprint is not the destination for now: the
code is written so that its maintainers could take it later with little work.

**Method**, in two stages:

1. **Observe (Phases 1–6):** record what Canon's official Windows driver sends to
   the printer for known test images, decode it, and reproduce it. This gets a
   working driver.
2. **Look inside (Phase 7 on):** once the base driver works, reverse engineer
   Canon's driver itself, including AI-assisted decompilation, for what output
   alone can't show well: per-media tables, separation and halftone data,
   Chroma Optimizer rules and color profiles.

See [PROVENANCE.md](PROVENANCE.md) for how each source may flow into published code.

---

## Starting point (2026-12-20)

**The printer** (firmware 1.110, on the local network):

- Open ports: 80 (web UI), 515 (LPD), 631 (IPP).
- Device ID languages: `BJL, BJRaster3, BSCCe, NCCe, IVEC, IVECPLI, URF`.
- IPP accepts `application/octet-stream`, so **we can send native jobs over the
  network** with `ipptool` (see `tools/send_job.sh`). No USB or special backend needed.
- Driverless (AirPrint/URF) printing works, but it's limited to 600 dpi sRGB,
  six media types and no ICC control. That's the quality bar we're beating.
- Inks: Photo Black, Matte Black, Gray, Cyan, Photo Cyan, Magenta, Photo Magenta,
  Yellow, Red, Chroma Optimizer.
- **Ink levels (2026-12-20, after replacing Yellow):** Photo Magenta, Photo Cyan,
  Cyan and Matte Black 10 % (spares on hand); the rest 70–100 %.

**Gutenprint** (master `723d083`, built locally in `third_party/`):

- Has no PRO-10 entry. Its Canon driver already speaks the BJRaster command
  family, and the nearest model is the Pro9500 Mk II, also 10 pigment inks.
- The real gap is in the source comment: "most modes use RGH inks as well as
  CMYKcmyk, and so cannot be currently supported". The Canon driver can't drive
  **Red, Gray (H) or Chroma Optimizer** channels. That's why the Pro9500, PRO-1
  and PRO-100 photo modes are missing too. Fixing this is the heart of the project.
- Gutenprint's Epson driver already drives extra hue inks (red, blue, orange:
  `src/xml/escp2/inks/cmykrb.xml`, `RedHueCurve`/`OrangeHueCurve` in
  `print-escp2.c`), and the core has a gloss channel
  (`stp_channel_set_gloss_channel` in `src/main/channel.c`). That machinery is
  the first place to look before designing our own.

## How the work flows

```
Windows VM (Canon driver) --RAW :9100--> tools/capture_sink.py --> captures/*.prn
        ^ test images from tools/make_testimages.py                   |
                                                                     v
                                tools/bjparse.py  dump | stats | diff | render
                                                                     |
        docs/protocol/ (facts, each one citing captures)  <----------+
                                                                     |
third_party/gutenprint (branch pro10) --testpattern--> our .prn --tools/send_job.sh--> PRO-10
```

Most of Phases 1–3 needs **no printing**: captures are just files. Real prints
start at M1, and later only for milestones.

---

## Phases

Legend: **[you]** needs hands on the printer or Windows. Everything else is
desk work we do here.

### Phase 0: Environment ✅ (today)

- [x] Project repo, Python tools (`uv`), tests.
- [x] Gutenprint master cloned and built into `third_party/gp-install`
      (`tools/build-gutenprint.sh`; autotools needs the space-free symlink it creates).
- [x] `bjparse` parses and renders real Gutenprint Canon jobs (checked on Pro9500 Mk II output).
- [x] Capture sink, job sender, test images, VM scripts.
- [x] **[you]** `sudo pacman -S --needed qemu-desktop edk2-ovmf swtpm wireshark-qt`
- [x] VM disk created and boot-tested (KVM, Secure Boot firmware, TPM, network recording).
- [x] Private GitHub repo.
- [ ] **[you]** Windows 11 ISO (downloading to `~/Downloads`).

### Phase 1: Capture rig → **M1: replay works**

**Done 2026-12-20.** Driver 1.06 captured, batch 01 filed, M1 printed (`replays/LOG.md`).

1. **[you]** Install Windows in the VM ([vm/README.md](../vm/README.md)).
2. Install Canon's current PRO-10 Windows driver. Add it on a *Standard TCP/IP*
   RAW port to `10.0.2.2:9100` (the capture sink). Record the driver version.
3. Print `blank`, `primaries` and `single_black` through the driver and confirm
   `bjparse dump` reads each capture cleanly. That tells us whether the PRO-10
   uses plain BJRaster, multi-line raster, IVEC XML wrapping, or something new.
4. **[you] M1:** send one unmodified capture (`single_black`, 4×6 plain paper) to
   the printer with `tools/send_job.sh`. If it prints correctly, the transport is
   solved and every later failure is about content, not delivery.

*Exit:* clean parses, a successful replay print, and driver version + capture
method written in `docs/protocol/README.md`.

### Phase 2: Settings map (no printing)

Capture the same test image while changing **one setting at a time**, then
`bjparse diff` each against a baseline. Each difference ties a setting to bytes.

| Setting | Values to capture |
|---|---|
| Media type | every type the driver lists (plain, Pro Platinum, Luster, Semi-gloss, Glossy II, Matte, Fine Art …) |
| Print quality | every level each media type allows (incl. *Custom* slider positions) |
| Paper size | 4×6, 5×7, Letter, A4, 8×10, A3, 13×19 (A3+) |
| Paper source | rear tray, manual feed |
| Borderless | off, on (and each *amount of extension* setting) |
| Grayscale | *Black and White Photo Print* off/on (and its tone settings) |
| Color matching | Driver matching, ICM, None |
| Chroma Optimizer | every value, if the driver exposes it |

*Output:* `docs/protocol/commands.md`: every non-raster command with its
meaning, the captures behind it, and any unknown bytes. **Contact Gutenprint's
Canon maintainer on the `gimp-print-devel` list now** with these findings, to
agree a design for extra channels before writing C.

### Phase 3: Raster decode → **M2: byte-exact round trip**

- Map raster channel letters to physical inks (use `single_*` and `primaries`).
- Bits and levels per channel per mode (`ESC (t`), dot-size meaning of each level.
- Resolution(s), lines per block, channel order, margins and offsets (`geometry`).
- What Chroma Optimizer data looks like: coverage pattern, media dependence.
- Extend `bjparse` to re-encode a parsed job. **M2:** parse → re-encode
  reproduces every capture **byte for byte** (proves the format is fully understood).

*Exit:* `docs/protocol/raster.md` and passing round-trip tests on all captures.

### Phase 4: Our own jobs → **M3: ink-map print**

- `tools/` job writer: header from a captured template, raster from our own planes.
- **[you] M3:** one page with a small patch of **each ink at each level**, made
  entirely by our code. Proves we control every channel. Plain paper first, then photo paper.
- Geometry check with `geometry`-equivalent planes: margins and registration match Canon's.

### Phase 5: Gutenprint basics → **M4: plain paper through Gutenprint**

- Work on branch `pro10` in `third_party/gutenprint`. Unshallow the clone before
  making upstream patches.
- Add the PRO-10 to `canon-printers.h`, `canon-modes.h`, `canon-inks.h`,
  `canon-media.h` and `canon-media-mode.h`, starting with the modes Gutenprint can
  already drive (CMYK plain paper, mono).
- Test with `testpattern` → `.prn` → `bjparse diff` against Canon captures → `send_job.sh`.
- **[you] M4:** plain-paper color + mono pages printed by Gutenprint, then through
  a CUPS queue using a PPD from our `cups-genppd`.

### Phase 6: Extra channels → **M5: full photo modes**

The main engineering work, and the most valuable part for upstream:

- Teach Gutenprint's Canon driver to drive **Red** (an extra hue channel, like
  Epson's), **Gray** (a light-black sub-channel of K), **Photo vs Matte Black**
  chosen by media, and **Chroma Optimizer** (a gloss channel generated from coverage).
- Reuse Gutenprint's channel/gloss machinery from the Epson driver where possible.
- Add photo modes for each media type, quality level, borderless and manual feed.
- **[you] M5:** photo pages on glossy/luster and matte media with all ten inks.
- Then try the same channel work on the Pro9500 Mk II / PRO-100 / PRO-1 modes:
  owners of those printers can test.

### Phase 7: Canon driver internals (static analysis)

Starts once M4 works, so findings can be tested in a working driver right away.

- Unpack the driver package. Inventory its DLLs, data files and ICC profiles.
- Ghidra (`sudo pacman -S ghidra`) plus AI-assisted decompilation of the
  rendering DLLs. Targets: media and quality tables, ink separation and
  linearization tables, halftone/dither data, Chroma Optimizer coverage rules,
  borderless expansion, anything that explains captured bytes we couldn't decode.
- Work happens in `re/` (git-ignored: it holds Canon's binaries and decompiled code).
  Findings go into `docs/protocol/` as **descriptions**, marked **[D]**.
- Check each finding against captures and prints before relying on it.

### Phase 8: Color quality without an instrument → **M6: close to Canon's driver**

- **Learn Canon's ink amounts from its own output:** `rgb_cube9` and ramp captures
  tell us how much of each ink Canon puts down for each RGB value, per media.
  Use them to set ink limits, light/dark transitions and separation curves.
- **[you] M6:** side-by-side prints, Canon (replayed capture) vs ours, on the same paper.
- Feed in Phase 7 findings: Canon's per-media separation and limits, and its
  ICC profiles to compare against and to use locally.
- Later, if you buy a spectrophotometer (a used i1Studio or ColorMunki is the
  budget option): ArgyllCMS profiles per paper, shipped as generic ICC profiles.

### Phase 9: Publish → **M7: public GitHub release**

- Driver 0.5 (2026-12-21): all of Canon's papers but discs, Fast, Grayscale,
  custom sizes, nozzle check and cleaning. The parts not captured from Canon's
  driver are extrapolated, flagged in `driver/README.md` ("Extrapolated") and
  `docs/pro10-capabilities.md`.
- Driver 0.6 (2026-12-21): Resolution 300 / 600 / 1200 dpi, KDE and GNOME recommend
  the driver for a network PRO-10, a README for printer owners. First release: a zip
  of the install files (`tools/make_release.sh`), on the private repo.
- Driver 0.6.1 (2026-12-21): security fixes from an audit of everything that ships.
  The print filter checks the raster header's sizes itself (libcups before 2.4.17
  lets through a line length that doesn't match the width: a heap overflow), reads the
  page size name only within its 64 bytes, and takes an imaging box that is no number
  as 0. Neither filter writes text from the job to stderr as is (a newline in an
  option could start a PPD: line, which cupsd writes into the queue's PPD file).
  PRO10_SETTIME only as 14 digits; each maintenance command once a job. uninstall.sh
  runs nothing if its download is cut short; the README's install line unpacks in a
  new temporary folder. `tests/test_security.py`.
- Driver 0.6.2 (2026-12-21): install.sh checks the SHA-256 of every file it installs
  (written into the release's install.sh by `tools/make_release.sh`) on private
  copies, and builds and installs those copies; `--check` only checks. The release
  also carries `SHA256SUMS` for its downloads.
- **[you]** Day-to-day use of 0.6; fix what turns up, fill the gaps that matter.
- Repo public (2026-12-21), after the security audit. Canon's raw captures were
  taken out of the history first and stay local (`captures/`, git-ignored); their
  notes moved to `docs/captures/`. The full history with the captures is kept in a
  private archive repo.
- **Nothing goes to Gutenprint without your explicit go-ahead.**
- Later, maybe: offer the driver to Gutenprint, with an honest note on which facts
  came from decompilation ([D] markers). Ask PRO-10S / PRO-100 / PRO-1 owners to
  contribute captures with our tools.

---

## Risks

| Risk | Mitigation |
|---|---|
| Canon driver refuses a non-Canon port or wants two-way status | Turn off bidirectional support. Fall back to *Print to file*, or to recording network traffic to the real printer (`vm/vm.sh run --pcap`). |
| Jobs need an IVEC handshake or status exchange | M1 replay tells us early. `--pcap` shows the full conversation. |
| Packed pixel formats or dot-size meanings are unclear | Single-ink, single-level test pages (M3) settle it on paper. |
| Chroma Optimizer logic is proprietary | Start with simple, measurable rules (full coverage, or coverage-based) and compare gloss visually against Canon prints. |
| Ink cost | Most phases need no printing. Use small patches and plain paper for geometry. Expect roughly 40–80 sheets, mostly 4×6. |
| Slow upstream review | Keep the patch series rebased here and ship the AUR package meanwhile. |
| Malformed jobs | Only send commands seen in Canon captures. No fuzzing. Maintenance sends only Canon's own documented BJL commands (cleaning, deep cleaning, nozzle check: Canon's GPL Linux driver, Gutenprint). |
| Decompiled code or Canon data ends up in published code | Rules in PROVENANCE: describe, then reimplement; never paste decompiled code; don't redistribute Canon's profiles or tables verbatim; `re/` stays local. |

## Decisions

| Date | Decision |
|---|---|
| 2026-12-20 | Reference driver: Canon's Windows driver in a QEMU/KVM VM on this PC. |
| 2026-12-20 | Destination: Gutenprint upstream. |
| 2026-12-20 | TurboPrint is not used in any way: not run, captured, inspected or benchmarked. |
| 2026-12-20 | No measurement hardware for now. Color work starts from Canon's own output. |
| 2026-12-20 | Reverse engineering Canon's driver is allowed, including AI-assisted decompilation, preferably after a base driver works (Phase 7). TurboPrint stays excluded. |
| 2026-12-20 | Code lives in a private GitHub repo. Never push to a public repo or to Gutenprint without explicit permission. |
| 2026-12-20 | Release: a standalone C CUPS filter + PPD + `install.sh` on GitHub, no packages. |
| 2026-12-21 | No Gutenprint submission for now. The GitHub repo may go public once the gaps are filled further, with explicit permission at that time. |
| 2026-12-21 | Licence: GPL-2.0-or-later (`LICENSE`). |
| 2026-12-21 | Canon's ESC (U data blocks are not copied. Papers that need them print in the setup of the paper Canon gives the same raster. |
| 2026-12-21 | No VM captures for a while: fill gaps by extrapolating from the captures, flagged as such in the docs. |
| 2026-12-21 | Repo public. Raw captures are not published (Canon's output, and about 600 MB): only the notes and what we derived from them. Tests that need a capture skip without it. |

## Open questions

- Which Canon driver version to treat as the reference (latest, recorded in every capture).
- How Gutenprint's maintainers view facts learned from decompilation: ask before submitting.
