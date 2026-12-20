# Canon PIXMA PRO-10 on Linux

An open-source effort to support the Canon PIXMA PRO-10 photo printer on Linux
at full quality: all ten inks, Canon media, borderless, up to 13×19″. The
driver work goes into [Gutenprint](https://gimp-print.sourceforge.io/); this
repository holds the research tools, protocol notes and captures behind it.

**Status:** environment ready, protocol capture not started. See [docs/PLAN.md](docs/PLAN.md).

The PRO-10 already prints from Linux via driverless IPP (AirPrint), but only at
600 dpi sRGB with a few media types. This project aims at the quality of
Canon's own driver.

## Layout

| Path | What |
|---|---|
| `docs/PLAN.md` | phases, milestones, risks, decisions |
| `docs/PROVENANCE.md` | where knowledge may come from (read before contributing) |
| `docs/protocol/` | what we know about the PRO-10's print language |
| `tools/bjparse.py` | dump / stats / diff / render Canon BJ raster jobs |
| `tools/capture_sink.py` | fake RAW printer on :9100 that saves every job |
| `tools/send_job.sh` | send a raw job to the PRO-10 over IPP (prints!) |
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
