#!/usr/bin/env bash
# Send a raw Canon job file to the PRO-10 over IPP as application/octet-stream
# (the printer's native-language format). THIS PRINTS: it uses ink and paper.
#
# Usage: tools/send_job.sh JOB.prn [--yes]
# Printer URI: $PRO10_URI, default ipp://37A942000000.local:631/ipp/printer
set -euo pipefail

job="${1:?usage: send_job.sh JOB.prn [--yes]}"
uri="${PRO10_URI:-ipp://37A942000000.local:631/ipp/printer}"

[[ -f "$job" ]] || { echo "no such file: $job" >&2; exit 1; }

# Refuse anything that does not look like a Canon BJ job: ESC [ / ESC ( at the start,
# or the IVEC XML wrapper Canon's own driver puts first.
if ! head -c 2 "$job" | od -An -tx1 | grep -q -E "1b (5b|28)"; then
  head -c 512 "$job" | grep -aq '^<?xml.*canon.com/ns/cmd' || {
    echo "refusing: $job does not start with a Canon ESC [ / ESC ( command or IVEC XML" >&2; exit 1; }
fi

echo "Printer: $uri"
echo "Job:     $job ($(stat -c %s "$job") bytes)"
if [[ "${2:-}" != "--yes" ]]; then
  read -r -p "Send to the printer (uses ink and paper)? [y/N] " ans
  [[ "$ans" == [yY] ]] || { echo "cancelled"; exit 1; }
fi

# -T: while the printer is still printing the previous sheet its spool fills
# (printer-state-reasons spool-area-full-report) and it reads the upload only as
# fast as it prints, so the reply can take minutes.
ipptool -T 900 -tv -f "$job" -d filetype=application/octet-stream "$uri" print-job.test
