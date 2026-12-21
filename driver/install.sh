#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Install the open Canon PIXMA PRO-10 driver for CUPS: builds the filter
# (rastertopro10) and installs it with its PPD. Optionally adds a print queue.
#
#   sudo ./install.sh                       install the driver only
#   sudo ./install.sh --queue PRO-10 [--uri URI] [--media HawksTune]
#                                           ... and add a queue (URI found if left out);
#                                           --media: its default paper, a Media Type
#                                           keyword (PhotoProPlat if left out)
#   ./install.sh --find                     list PRO-10 printers CUPS can see
#
# Needs a C compiler and the CUPS development headers.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
queue= uri= media=PhotoProPlat find=

usage() { sed -n '3,12p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
while [ $# -gt 0 ]; do
  case $1 in
    --queue) queue=${2:?--queue needs a name}; shift 2 ;;
    --uri) uri=${2:?--uri needs a device URI}; shift 2 ;;
    --media) media=${2:?--media needs a Media Type keyword, such as PhotoProPlat}; shift 2 ;;
    --profile) case ${2:?--profile needs Canon or HawksTune} in        # older name
                 Canon) media=PhotoProPlat ;; *) media=$2 ;; esac; shift 2 ;;
    --find) find=1; shift ;;
    -h|--help) usage ;;
    *) echo "unknown option: $1" >&2; usage 1 ;;
  esac
done
medias="Plain PhotoPlusGloss2 PhotoProPlatN PhotoProPlat PhotoProLuster PhotoProSemiGloss PhotopaperMatte
  OtherGlossyWide OtherGlossy FineArtMuseumEtching FineArtOther1 FineArtOther2 Canvas HawksTune"
case " $(echo $medias) " in *" $media "*) ;;
  *) echo "--media must be one of: $medias" >&2; exit 1 ;; esac

find_printers() {
  # Network (dnssd, ipp) and USB devices whose name says PRO-10.
  lpinfo --include-schemes dnssd,ipp,ipps,usb -v 2>/dev/null | awk '{print $2}' | grep -i 'pro-10\|pro10' || true
}

if [ -n "$find" ]; then
  echo "PRO-10 printers CUPS can see (use one with --uri):"
  find_printers | sed 's/^/  /'
  echo "Or by address: ipp://PRINTER-IP:631/ipp/printer"
  exit 0
fi

[ "$(id -u)" -eq 0 ] || { echo "Run as root: sudo $0 $*" >&2; exit 1; }

# --- build -----------------------------------------------------------------
cc=${CC:-$(command -v cc || command -v gcc || command -v clang || true)}
if [ -z "$cc" ] || ! printf '#include <cups/raster.h>\nint main(void){return 0;}\n' |
     "$cc" -x c - -o /dev/null $(cups-config --cflags 2>/dev/null) -lcups 2>/dev/null; then
  cat >&2 <<'EOF'
Need a C compiler and the CUPS headers. Install them, then run this again:
  Debian, Ubuntu, Mint:  sudo apt install build-essential libcups2-dev
  Fedora:                sudo dnf install gcc make cups-devel
  Arch, EndeavourOS:     sudo pacman -S --needed base-devel cups
  openSUSE:              sudo zypper install gcc make cups-devel
EOF
  exit 1
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
echo "Building rastertopro10 ..."
"$cc" -O2 -std=gnu99 -ffp-contract=off $(cups-config --cflags 2>/dev/null) \
  -o "$tmp/rastertopro10" "$here/src/rastertopro10.c" $(cups-config --libs 2>/dev/null || echo -lcups)

# --- install ---------------------------------------------------------------
serverbin=$(cups-config --serverbin 2>/dev/null || true)
if [ -z "$serverbin" ]; then
  for d in /usr/lib/cups /usr/libexec/cups; do [ -d "$d/filter" ] && serverbin=$d && break; done
fi
[ -n "$serverbin" ] && [ -d "$serverbin/filter" ] || { echo "CUPS filter directory not found" >&2; exit 1; }
ppddir=/usr/share/ppd/canon-pro10
install -d -m 0755 "$ppddir"
install -m 0755 "$tmp/rastertopro10" "$serverbin/filter/rastertopro10"
install -m 0644 "$here/ppd/canon-pro10.ppd" "$ppddir/canon-pro10.ppd"
echo "Installed $serverbin/filter/rastertopro10"
echo "Installed $ppddir/canon-pro10.ppd"

# --- queue -----------------------------------------------------------------
if [ -n "$queue" ]; then
  if [ -z "$uri" ]; then
    echo "Looking for the printer ..."
    uri=$(find_printers | grep -m1 '^dnssd' || find_printers | head -n1)
    [ -n "$uri" ] || { echo "No PRO-10 found: give --uri ipp://PRINTER-IP:631/ipp/printer" >&2; exit 1; }
  fi
  lpadmin -p "$queue" -E -v "$uri" -P "$ppddir/canon-pro10.ppd" -o "MediaType=$media" \
    -D "Canon PIXMA PRO-10 (open driver)"
  echo "Added queue $queue -> $uri (default paper $media)"
  cat <<EOF

Done. Print to "$queue" from any program, or: lp -d $queue photo.jpg
EOF
else
  cat <<EOF

Done. To add the printer, choose "Canon PIXMA PRO-10, open driver" in your system's
printer settings (or the CUPS web page, http://localhost:631), or run:
  sudo lpadmin -p PRO-10 -E -v ipp://PRINTER-IP:631/ipp/printer -P $ppddir/canon-pro10.ppd
EOF
fi
