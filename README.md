# Canon PIXMA PRO-10 on Linux

An open-source effort to support the Canon PIXMA PRO-10 photo printer on Linux
at full quality: all ten inks, Canon media, borderless, up to 13×19″.

**To print, see [driver/](driver/README.md)**: a CUPS driver (filter + PPD +
`install.sh`) that prints every paper size Canon's driver offers, custom sizes
and borderless where Canon allows it. It does all of Canon's papers except
printable discs, each with Canon's ink separation: photo, matte, fine art,
canvas, plain and Hagaki. It has Fast (plain paper), Standard and High quality,
Grayscale, nozzle check and head cleaning, and "Hawk's Tune" (lighter, less ink).

The rest of this repository is the research behind it: protocol notes, captures
of Canon's Windows driver, the Python reference pipeline (`tools/pro10re`) and
the colour work (`replays/LOG.md`).

**Status:** driver 0.5 prints from any program through CUPS. Some of it is
extrapolated from the captures rather than captured itself; the driver README's
"Extrapolated" section lists what. Not yet: printable discs, Black and White Photo
Print. See [docs/PLAN.md](docs/PLAN.md).

**Licence:** GPL-2.0-or-later ([LICENSE](LICENSE)). The driver is written from
scratch from what Canon's driver sends; it contains no Canon code or data blocks.
See [docs/PROVENANCE.md](docs/PROVENANCE.md).

The PRO-10 already prints from Linux via driverless IPP (AirPrint), but only at
600 dpi sRGB with a few media types. This project aims at the quality of
Canon's own driver.

## Layout

| Path | What |
|---|---|
| `driver/` | the CUPS driver: `src/rastertopro10.c`, `ppd/`, `install.sh` |
| `docs/PLAN.md` | phases, milestones, risks, decisions |
| `docs/PROVENANCE.md` | where knowledge may come from (read before contributing) |
| `docs/protocol/` | what we know about the PRO-10's print language |
| `tools/bjparse.py` | dump / stats / diff / render Canon BJ raster jobs |
| `tools/capture_sink.py` | fake RAW printer on :9100 that saves every job |
| `tools/send_job.sh` | send a raw job to the PRO-10 over IPP (prints!) |
| `tools/pro10re/` | reference pipeline: parse, colour (`color.py`), job writer |
| `tools/bake_driver_tables.py` | colour tables for the C filter (`driver/src/pro10-tables.h`) |
| `tools/tone_fit.py`, `tools/colour_fit.py` | fit Hawk's Tune to ColorChecker photos |
| `replays/` | test jobs we generated and printed, with `LOG.md` of results |
| `tools/make_testimages.py` | test charts (4×6 in, 300 ppi, PNG + PDF) |
| `tools/build-gutenprint.sh` | build `third_party/gutenprint` into `third_party/gp-install` |
| `vm/` | Windows VM for Canon's official driver |
| `captures/` | recorded jobs (`.prn` via git LFS) with settings sidecars |
| `third_party/` | Gutenprint clone and local build (not part of this repo) |

## Quick start

```bash
uv sync                                   # Python tools
uv run --group dev pytest                 # tests
uv run tools/make_testimages.py           # test charts into testimages/out/
uv run tools/bjparse.py dump  JOB.prn     # command listing
uv run tools/bjparse.py stats JOB.prn     # inks, levels, coverage per channel
uv run tools/bjparse.py diff  A.prn B.prn # what changed between two settings
uv run tools/bjparse.py render JOB.prn out/   # one PNG per ink channel
make -C driver                            # build the CUPS filter in place
PRO10_SLOW=1 uv run --group dev pytest tests/test_driver.py   # filter vs reference, Letter too
tools/build-gutenprint.sh                 # (re)build Gutenprint locally
```

Gutenprint clone (not tracked here):
`git clone https://git.code.sf.net/p/gimp-print/source third_party/gutenprint`

Running the locally built Gutenprint (the paths must be space-free, so use the
symlink the build script creates):

```bash
GP=~/.cache/pro10-driver-root/third_party/gp-install
LD_LIBRARY_PATH=$GP/lib STP_MODULE_PATH=$GP/lib/gutenprint/5.3/modules \
STP_DATA_PATH=$GP/share/gutenprint/5.3/xml $GP/bin/testpattern < spec.txt > out.prn
```
