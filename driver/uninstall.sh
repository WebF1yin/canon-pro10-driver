#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Remove the open Canon PIXMA PRO-10 driver.
#   sudo ./uninstall.sh [--queue NAME]    also delete that print queue
#
# The README pipes this file into "sudo sh": everything is in main(), which runs
# only from the last line, so a download cut short runs nothing (rather than,
# say, half an rm command).
set -euf

main() {
  queue=
  [ "${1:-}" = --queue ] && queue=${2:?--queue needs a name}
  [ "$(id -u)" -eq 0 ] || { echo "Run as root: sudo $0 $*" >&2; exit 1; }
  [ -n "$queue" ] && lpadmin -x "$queue" && echo "Deleted queue $queue"
  serverbin=$(cups-config --serverbin 2>/dev/null || true)
  for d in "$serverbin" /usr/lib/cups /usr/libexec/cups; do
    for f in rastertopro10 commandtopro10; do
      [ -n "$d" ] && [ -f "$d/filter/$f" ] && rm -f "$d/filter/$f" && echo "Removed $d/filter/$f"
    done
  done
  [ -f /usr/local/bin/pro10-maintenance ] && rm -f /usr/local/bin/pro10-maintenance &&
    echo "Removed /usr/local/bin/pro10-maintenance"
  rm -rf /usr/share/ppd/canon-pro10 && echo "Removed /usr/share/ppd/canon-pro10"
  for q in $(LC_ALL=C lpstat -v 2>/dev/null | awk '{print $3}' | tr -d ':'); do
    if lpoptions -p "$q" 2>/dev/null | grep -q "printer-make-and-model='Canon PIXMA PRO-10, open driver"; then
      echo "Note: queue $q still uses this driver; remove it with: sudo lpadmin -x $q"
    fi
  done
}

main "$@"
