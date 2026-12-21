#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Install the open Canon PIXMA PRO-10 driver for CUPS: builds the filters
# (rastertopro10 for printing, commandtopro10 for maintenance) and installs them
# with the PPD and the pro10-maintenance command. Printers already set up with
# this driver get this version (keeping their settings). Optionally adds a
# print queue.
#
#   sudo ./install.sh                       install (or update) the driver; then add
#                                           the printer in the system's printer settings
#   sudo ./install.sh --queue PRO-10 [--uri URI] [--media HawksTune]
#                                           ... and add a queue (URI found if left out);
#                                           --media: its default paper, a Media Type
#                                           keyword (PhotoProPlat if left out)
#   ./install.sh --find                     list PRO-10 printers CUPS can see
#   ./install.sh --check                    only check the files (see below)
#
# Before anything else, the files are checked against the SHA-256 checksums that
# tools/make_release.sh writes into a release's install.sh: a damaged or changed
# download installs nothing. Needs a C compiler and the CUPS development headers.
set -euf   # -f: no globbing (CUPS allows * and ? in printer names)

here=$(cd "$(dirname "$0")" && pwd)
queue= uri= media=PhotoProPlat find= check=

usage() { sed -n '3,20p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
while [ $# -gt 0 ]; do
  case $1 in
    --queue) queue=${2:?--queue needs a name}; shift 2 ;;
    --uri) uri=${2:?--uri needs a device URI}; shift 2 ;;
    --media) media=${2:?--media needs a Media Type keyword, such as PhotoProPlat}; shift 2 ;;
    --profile) case ${2:?--profile needs Canon or HawksTune} in        # older name
                 Canon) media=PhotoProPlat ;; *) media=$2 ;; esac; shift 2 ;;
    --find) find=1; shift ;;
    --check) check=1; shift ;;
    -h|--help) usage ;;
    *) echo "unknown option: $1" >&2; usage 1 ;;
  esac
done
medias="Plain PhotoPlusGloss2 PhotoProPlatN PhotoProPlat PhotoProCrystalGrade PhotoProLuster
  PhotoProSemiGloss PhotopaperMatte OtherGlossyWide OtherGlossy FineArtMuseumEtching PhotoProPremiumMatte
  FineArtPremiumSmooth FineArtPremiumRough FineArtOther1 FineArtOther2 Canvas HagakiA InkJetHagaki Hagaki
  HawksTune"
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

# --- check the files ---------------------------------------------------------
# What the install uses, and (in a release) each file's SHA-256, as
# tools/make_release.sh writes them in (empty in a git checkout). The files are
# copied to a new folder only this user can write and checked there, and the
# install builds and installs those copies: what is checked is what is installed.
files="src/rastertopro10.c src/commandtopro10.c src/pro10-tables.h src/pro10-sizes.h ppd/canon-pro10.ppd pro10-maintenance"
checksums=''
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/src" "$tmp/ppd"
for f in $files; do
  cat "$here/$f" > "$tmp/$f" 2>/dev/null || { echo "Missing $here/$f: download the driver again." >&2; exit 1; }
done
if [ -n "$checksums" ]; then
  command -v sha256sum >/dev/null || { echo "sha256sum not found (part of coreutils): can't check the files" >&2; exit 1; }
  if ! bad=$(cd "$tmp" && printf '%s\n' "$checksums" | sha256sum -c --quiet --strict - 2>&1); then
    echo "These files are not the ones released with this install.sh (a damaged or changed download):" >&2
    printf '%s\n' "$bad" | sed 's/^/  /' >&2
    echo "Nothing was installed. Download the driver again." >&2
    exit 1
  fi
  echo "Checked $(printf '%s\n' "$checksums" | wc -l | tr -d ' ') files against this release's SHA-256 checksums: all match."
else
  echo "Not a release download (this install.sh has no checksums): files not checked."
fi
[ -z "$check" ] || exit 0

[ "$(id -u)" -eq 0 ] || { echo "Run as root: sudo $0 $*" >&2; exit 1; }

# --- build -----------------------------------------------------------------
can_build() {
  cc=${CC:-$(command -v cc || command -v gcc || command -v clang || true)}
  [ -n "$cc" ] && printf '#include <cups/raster.h>\nint main(void){return 0;}\n' |
    "$cc" -x c - -o /dev/null $(cups-config --cflags 2>/dev/null) -lcups 2>/dev/null
}
if ! can_build; then
  # Offer to install the compiler and CUPS headers with the system's package manager.
  if command -v apt-get >/dev/null; then tools="apt-get update && apt-get install -y build-essential libcups2-dev"
  elif command -v dnf >/dev/null; then tools="dnf install -y gcc make cups-devel"
  elif command -v pacman >/dev/null; then tools="pacman -S --needed --noconfirm base-devel cups"
  elif command -v zypper >/dev/null; then tools="zypper install -y gcc make cups-devel"
  else tools=; fi
  if [ -n "$tools" ] && [ -t 0 ]; then
    echo "The driver is built on this computer: it needs a C compiler and the CUPS headers."
    printf 'Install them now (%s)? [Y/n] ' "$tools"
    read -r answer || answer=n
    case $answer in [nN]*) ;; *) sh -c "$tools" || true ;; esac
  fi
  if ! can_build; then
    cat >&2 <<'EOF'
Need a C compiler and the CUPS headers. Install them, then run this again:
  Debian, Ubuntu, Mint:  sudo apt install build-essential libcups2-dev
  Fedora:                sudo dnf install gcc make cups-devel
  Arch, EndeavourOS:     sudo pacman -S --needed base-devel cups
  openSUSE:              sudo zypper install gcc make cups-devel
EOF
    exit 1
  fi
fi
echo "Building rastertopro10 and commandtopro10 ..."
"$cc" -O2 -std=gnu99 -ffp-contract=off $(cups-config --cflags 2>/dev/null) \
  -o "$tmp/rastertopro10" "$tmp/src/rastertopro10.c" $(cups-config --libs 2>/dev/null || echo -lcups)
"$cc" -O2 -std=gnu99 -o "$tmp/commandtopro10" "$tmp/src/commandtopro10.c"

# --- install ---------------------------------------------------------------
serverbin=$(cups-config --serverbin 2>/dev/null || true)
if [ -z "$serverbin" ]; then
  for d in /usr/lib/cups /usr/libexec/cups; do [ -d "$d/filter" ] && serverbin=$d && break; done
fi
[ -n "$serverbin" ] && [ -d "$serverbin/filter" ] || { echo "CUPS filter directory not found" >&2; exit 1; }
ppddir=/usr/share/ppd/canon-pro10
install -d -m 0755 "$ppddir"
install -m 0755 "$tmp/rastertopro10" "$serverbin/filter/rastertopro10"
install -m 0755 "$tmp/commandtopro10" "$serverbin/filter/commandtopro10"
install -m 0644 "$tmp/ppd/canon-pro10.ppd" "$ppddir/canon-pro10.ppd"
install -D -m 0755 "$tmp/pro10-maintenance" /usr/local/bin/pro10-maintenance
echo "Installed $serverbin/filter/rastertopro10, $serverbin/filter/commandtopro10"
echo "Installed $ppddir/canon-pro10.ppd"
echo "Installed /usr/local/bin/pro10-maintenance (print head cleaning, nozzle check)"

# --- printers already set up with this driver --------------------------------
# Each printer has its own copy of the PPD. Replace it by the driver's model name,
# so CUPS keeps the printer's defaults (paper, size, quality).
model=$(lpinfo -m 2>/dev/null | awk '/ Canon PIXMA PRO-10, open driver/ {print $1; exit}')
for q in $(LC_ALL=C lpstat -v 2>/dev/null | awk '{print $3}' | tr -d ':'); do
  [ "$q" = "$queue" ] && continue                          # set up below
  lpoptions -p "$q" 2>/dev/null | grep -q "printer-make-and-model='Canon PIXMA PRO-10, open driver" || continue
  if [ -n "$model" ]; then
    lpadmin -p "$q" -m "$model" && echo "Updated printer $q to this version (its settings kept)"
  else
    lpadmin -p "$q" -P "$ppddir/canon-pro10.ppd" && echo "Updated printer $q to this version"
  fi
done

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

Done. To add the printer: open your system's printer settings (or the CUPS page,
http://localhost:631), add the PRO-10, and choose the driver
"Canon PIXMA PRO-10, open driver". (KDE lists it as "PPD File", after
"IPP Everywhere" and "Driverless".)
EOF
fi
