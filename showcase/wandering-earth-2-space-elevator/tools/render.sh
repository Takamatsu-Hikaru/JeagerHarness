#!/usr/bin/env bash
# Render frames of a shot: shots/<shot>/scene.blend -> shots/<shot>/out/<quality>/NNNN.png
# usage: bash tools/render.sh <shot> --frames 660,700,740 [--quality preview|final]
#        bash tools/render.sh <shot> --range 660 747 [--step 3] [--quality preview|final]
# One render at a time machine-wide (global render lock); Blender itself also takes a bl.sh slot.
set -uo pipefail
P=/d/Craft/projects/shot-replica
cd "$P" || exit 1
usage() { echo "usage: bash tools/render.sh <shot> (--frames a,b,c | --range a b [--step n]) [--quality preview|final]" >&2; exit 2; }
shot="${1:-}"; [ -z "$shot" ] && usage; shift
frames=""; quality=preview; r0=""; r1=""; step=1
while [ $# -gt 0 ]; do
  case "$1" in
    --frames) frames="${2:-}"; shift 2 ;;
    --range) r0="${2:-}"; r1="${3:-}"; shift 3 ;;
    --step) step="${2:-}"; shift 2 ;;
    --quality) quality="${2:-}"; shift 2 ;;
    *) echo "[render] unknown argument: $1" >&2; usage ;;
  esac
done
case "$quality" in preview|final) ;; *) echo "[render] --quality must be preview or final" >&2; exit 2 ;; esac
if [ -n "$r0" ]; then
  [[ "$r0" =~ ^[0-9]+$ && "$r1" =~ ^[0-9]+$ && "$step" =~ ^[0-9]+$ && "$step" -ge 1 ]] || { echo "[render] --range needs two frame numbers, --step a positive integer" >&2; exit 2; }
  [ "$r1" -lt "$r0" ] && { echo "[render] --range end < start" >&2; exit 2; }
  frames=$(seq -s, "$r0" "$step" "$r1")
fi
[ -z "$frames" ] && usage
[[ "$frames" =~ ^[0-9]+(,[0-9]+)*$ ]] || { echo "[render] --frames must look like 660,700,740 (got '$frames')" >&2; exit 2; }
blend="shots/$shot/scene.blend"
if [ ! -f "$blend" ]; then
  echo "[render] ERROR: $P/$blend does not exist - run: bash tools/bl.sh shots/$shot/build.py" >&2; exit 1
fi
out="shots/$shot/out/$quality"
mkdir -p "$out" "$P/.agents/logs"
n=$(echo "$frames" | tr ',' '\n' | wc -l)
log="$P/.agents/logs/render_${shot}_$(date +%Y%m%d_%H%M%S)_$$.log"
echo "[render] $shot: $n frame(s) at $quality -> $out  (log: $log)"
export BL_RENDER_LOCK=1 PYTHONIOENCODING=utf-8
t_start=$(date +%s)
todo="$frames"; rc=1
for attempt in 1 2 3; do
  bash "$P/tools/bl.sh" --blend "$blend" "$P/tools/_bl_render.py" -- --frames "$todo" --quality "$quality" --out "$(cygpath -w "$P/$out")" >> "$log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && break
  # Blender sometimes crashes (EXCEPTION_ACCESS_VIOLATION) under GPU/memory pressure: retry the frames not yet written
  grep -q "EXCEPTION_ACCESS_VIOLATION" "$log" || break
  todo=""
  for f in $(echo "$frames" | tr ',' ' '); do
    pf="$out/$(printf %04d "$f").png"
    if [ ! -f "$pf" ] || [ "$(stat -c %Y "$pf")" -lt "$t_start" ]; then todo="${todo:+$todo,}$f"; fi
  done
  [ -z "$todo" ] && { rc=0; break; }
  echo "[render] Blender crashed (attempt $attempt), retrying frames $todo" | tee -a "$log"
  sleep 5
done
grep -E "^\[(sr|lock|bl)\]" "$log"
if [ $rc -ne 0 ]; then
  echo "[render] FAILED (exit $rc). Last lines of the log:" >&2
  grep -vE "^\s*$" "$log" | tail -25 >&2
  exit $rc
fi
missing=0
for f in $(echo "$frames" | tr ',' ' '); do
  [ -f "$out/$(printf %04d "$f").png" ] || { echo "[render] MISSING output $out/$(printf %04d "$f").png" >&2; missing=1; }
done
exit $missing
