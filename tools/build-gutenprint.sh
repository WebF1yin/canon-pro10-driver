#!/usr/bin/env bash
# Build the development Gutenprint tree (third_party/gutenprint) into
# third_party/gp-install. Nothing is installed system-wide.
#
# Autotools breaks on paths containing spaces ("Canon Pro-10 Driver"), so the
# build runs through a space-free symlink to the project root.
#
# Usage: tools/build-gutenprint.sh [--reconfigure]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LINK="${XDG_CACHE_HOME:-$HOME/.cache}/pro10-driver-root"
mkdir -p "$(dirname "$LINK")"
ln -sfn "$ROOT" "$LINK"

SRC="$LINK/third_party/gutenprint"
PREFIX="$LINK/third_party/gp-install"
mkdir -p "$PREFIX"
cd "$SRC"

if [[ ! -f Makefile || "${1:-}" == "--reconfigure" ]]; then
  ./autogen.sh \
    --prefix="$PREFIX" \
    --with-cups="$PREFIX" \
    --without-gimp2 \
    --disable-libgutenprintui2 \
    --without-doc \
    --disable-nls \
    --disable-static
fi

make -j"$(nproc)"
# CUPS server dirs come from cups-config (/usr/lib/cups etc.), not --prefix:
# redirect them into the local prefix so nothing touches the system.
make install \
  cups_conf_serverbin="$PREFIX/lib/cups" \
  cups_conf_datadir="$PREFIX/share/cups" \
  cups_conf_serverroot="$PREFIX/etc/cups"
echo
echo "Gutenprint installed to: $ROOT/third_party/gp-install"
echo "Try: LD_LIBRARY_PATH=$PREFIX/lib $PREFIX/bin/testpattern --help"
