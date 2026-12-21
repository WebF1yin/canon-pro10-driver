#!/usr/bin/env bash
# Render a PDF (or image) into a PRO-10 job with our development Gutenprint,
# through the same CUPS filter chain a print queue uses
# (pdftopdf -> gstoraster -> rastertogutenprint), without installing anything.
#
# Usage: tools/gp_job.sh INPUT OUTPUT.prn [-o name=value ...]
#   Defaults: 4x6, Photo Paper Pro Platinum, 1200x1200 photo mode, rear tray.
#   Later -o options override the defaults.
#   Placement: Gutenprint's default StpiShrinkOutput=Shrink squeezes the page into
#   the printable area, unevenly (4x6: x 268/288 = 0.931, y 408/432 = 0.944), so
#   patches land smaller and offset compared with Canon's driver, which prints 1:1.
#   StpiShrinkOutput=Crop/Expand currently give an all-black page (Gutenprint
#   filter bug, not investigated yet; see docs/protocol/README.md open questions).
#   PRO10_PPD_REFRESH=1 regenerates the PPD (needed after changing options in
#   the Gutenprint sources; a plain rebuild of the library does not need it).
#
# Needs tools/build-gutenprint.sh to have been run. Work files live in
# third_party/gp-cups (git-ignored).
set -euo pipefail

[[ $# -ge 2 ]] || { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
in=$1 out=$2; shift 2

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Autotools-built paths go through the space-free link made by build-gutenprint.sh.
LINK="${XDG_CACHE_HOME:-$HOME/.cache}/pro10-driver-root"
G="$LINK/third_party/gp-install"
W="$LINK/third_party/gp-cups"
[[ -x "$G/lib/cups/filter/rastertogutenprint.5.3" ]] || { echo "build Gutenprint first: tools/build-gutenprint.sh" >&2; exit 1; }

mkdir -p "$W/serverbin/filter" "$W/ppd"
# CUPS's own filters, plus our rastertogutenprint in place of any system one.
for f in /usr/lib/cups/filter/*; do ln -sfn "$f" "$W/serverbin/filter/$(basename "$f")"; done
ln -sfn "$G/lib/cups/filter/rastertogutenprint.5.3" "$W/serverbin/filter/rastertogutenprint.5.3"
printf 'ServerBin %s\nDataDir /usr/share/cups\n' "$W/serverbin" > "$W/cups-files.conf"

PPD="$W/ppd/stp-bjc-PIXMA-PRO-10.5.3.ppd"
if [[ ! -f "$PPD" || "${PRO10_PPD_REFRESH:-0}" == 1 ]]; then
  rm -f "$PPD"
  LD_LIBRARY_PATH="$G/lib" "$G/sbin/cups-genppd.5.3" -p "$W/ppd" -Z bjc-PIXMA-PRO-10 >/dev/null
fi

LD_LIBRARY_PATH="$G/lib" cupsfilter -c "$W/cups-files.conf" -p "$PPD" -e -m printer/pro10 \
  -o PageSize=w288h432 -o MediaType=PhotoProPlat -o Resolution=1200x600dpi -o InputSlot=Rear \
  -o print-scaling=none "$@" "$in" > "$out" 2> "$W/cupsfilter.log" \
  || { echo "cupsfilter failed; log: $W/cupsfilter.log" >&2; tail -5 "$W/cupsfilter.log" >&2; exit 1; }
echo "$out  $(stat -c %s "$out") bytes"
