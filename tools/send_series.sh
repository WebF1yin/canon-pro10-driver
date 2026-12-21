#!/usr/bin/env bash
# Send several raw Canon jobs to the PRO-10, one at a time: wait for the printer
# to be reachable, send a job with send_job.sh, wait until the job is completed
# and the printer is idle again (sheet out), then send the next. Stops at the
# first job that does not complete or when the printer reports an *-error
# state reason.
# THIS PRINTS: every job uses ink and a sheet of paper.
#
# Usage: tools/send_series.sh [--wait-up MINUTES] JOB.prn...
# Printer URI: $PRO10_URI, default ipp://37A942000000.local:631/ipp/printer
set -euo pipefail

uri="${PRO10_URI:-ipp://37A942000000.local:631/ipp/printer}"
here="$(cd "$(dirname "$0")" && pwd)"
wait_up=0
if [[ "${1:-}" == "--wait-up" ]]; then wait_up="$2"; shift 2; fi
(( $# )) || { echo "usage: send_series.sh [--wait-up MINUTES] JOB.prn..." >&2; exit 2; }

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/printer.test" <<'EOF'
{
OPERATION Get-Printer-Attributes
GROUP operation-attributes-tag
ATTR charset attributes-charset utf-8
ATTR naturalLanguage attributes-natural-language en
ATTR uri printer-uri $uri
ATTR keyword requested-attributes printer-state,printer-state-reasons,marker-names,marker-levels
}
EOF

printer_attrs() { timeout 40 ipptool -T 30 -tv "$uri" "$tmp/printer.test" 2>&1; }

job_attrs() {
  sed "s/@ID@/$1/" > "$tmp/job.test" <<'EOF'
{
OPERATION Get-Job-Attributes
GROUP operation-attributes-tag
ATTR charset attributes-charset utf-8
ATTR naturalLanguage attributes-natural-language en
ATTR uri printer-uri $uri
ATTR integer job-id @ID@
ATTR keyword requested-attributes job-state,job-state-reasons
}
EOF
  timeout 40 ipptool -T 30 -tv "$uri" "$tmp/job.test" 2>&1
}

attr() { sed -n "s/^ *$1 ([^)]*) = //p" | head -1; }

ts() { date +%H:%M:%S; }

deadline=$(( $(date +%s) + wait_up * 60 ))
until printer_attrs | grep -q "printer-state ("; do
  if (( $(date +%s) >= deadline )); then echo "$(ts) printer not reachable at $uri" >&2; exit 3; fi
  sleep 20
done

for job in "$@"; do
  state="$(printer_attrs)"
  reasons="$(attr printer-state-reasons <<<"$state")"
  echo "$(ts) printer: $(attr printer-state <<<"$state"), reasons: $reasons"
  if grep -q -- "-error" <<<"$reasons"; then echo "$(ts) printer reports an error, stopping before $job" >&2; exit 4; fi

  out="$("$here/send_job.sh" "$job" --yes 2>&1)" || { echo "$out" >&2; echo "$(ts) sending $job failed" >&2; exit 5; }
  id="$(attr job-id <<<"$out")"
  [[ -n "$id" ]] || { echo "$out" >&2; echo "$(ts) no job-id for $job" >&2; exit 5; }
  echo "$(ts) sent $job as job $id"

  end=$(( $(date +%s) + 900 ))
  while :; do
    ja="$(job_attrs "$id")"
    js="$(attr job-state <<<"$ja")"; jr="$(attr job-state-reasons <<<"$ja")"
    case "$js" in
      completed|9)
        # "completed" means all data received; the sheet may still be printing.
        ps="$(printer_attrs | attr printer-state)"
        if [[ "$ps" == idle || "$ps" == 3 ]]; then echo "$(ts) job $id completed ($jr), printer idle"; break; fi ;;
      canceled|aborted|7|8) echo "$(ts) job $id $js ($jr), stopping" >&2; exit 6 ;;
    esac
    if (( $(date +%s) >= end )); then echo "$(ts) job $id still '$js' ($jr) after 15 min, stopping" >&2; exit 7; fi
    sleep 10
  done
done

state="$(printer_attrs)"
echo "$(ts) done. printer: $(attr printer-state <<<"$state"), reasons: $(attr printer-state-reasons <<<"$state")"
echo "$(ts) marker-names: $(attr marker-names <<<"$state")"
echo "$(ts) marker-levels: $(attr marker-levels <<<"$state")"
