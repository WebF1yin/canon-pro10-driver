# Developing the PRO-10 driver

The driver (`driver/`) is the end product. The rest of this repository is the
research behind it: protocol notes, captures of Canon's Windows driver, the Python
reference pipeline (`tools/pro10re`) and the colour work (`replays/LOG.md`). The
plan and decisions are in [PLAN.md](PLAN.md); where each piece of knowledge may come
from, and what may be published, in [PROVENANCE.md](PROVENANCE.md) (read it before
contributing). What the printer can do and what the driver covers:
[pro10-capabilities.md](pro10-capabilities.md).

The driver is written from scratch from what Canon's driver sends to the printer;
it contains no Canon code or data blocks. GPL-2.0-or-later.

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
| `docs/captures/` | how Canon's jobs were recorded; the jobs (`captures/`) stay local, not published |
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

## Making a release

1. Set the version in `driver/ppd/canon-pro10.ppd` (`*FileVersion`, and the number at
   the end of `*NickName`) and in the main README; commit.
2. `tools/make_release.sh 0.6` builds, from the committed files (the install
   scripts, the PPD, the filters' C source, README and LICENSE):
   `dist/canon-pro10-driver-0.6.zip`, the same as `dist/canon-pro10-driver.tar.gz`
   (fixed name, for the README's one-line install), `dist/uninstall.sh` (for the
   one-line uninstall) and `dist/SHA256SUMS` (of those three). It stops if the PPD's
   version doesn't match. The release's `install.sh` gets the SHA-256 of every file
   it installs (its `checksums=''` line) and checks them, on copies in a folder only
   it can write, before it builds or installs anything (`./install.sh --check` only
   checks). A file in `driver/src/` that isn't in `install.sh`'s `files=` stops the
   build of the release.
3. Tag the commit (`v0.6`) and attach all four to a GitHub release, marked latest:
   the one-liners download `releases/latest/download/<file>`.
