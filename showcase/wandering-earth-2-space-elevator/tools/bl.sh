#!/usr/bin/env bash
# Run a Blender Python script headless. At most 2 Blender processes run at once (machine-wide queue).
# usage: bash tools/bl.sh <script.py> [-- args...]
#        bash tools/bl.sh --blend <file.blend> <script.py> [-- args...]
# Exit code is non-zero if the script raises (blender --python-exit-code 1).
# env: BL_RENDER_LOCK=1 additionally takes the global render lock first (used by render tools).
set -uo pipefail
source /d/Craft/projects/shot-replica/tools/_lock.sh
export PYTHONIOENCODING=utf-8
BL="/c/Program Files/Blender Foundation/Blender 4.5/blender.exe"
blend=""
if [ "${1:-}" = "--blend" ]; then blend="${2:-}"; shift 2 || true; fi
script="${1:-}"; shift || true
if [ -z "$script" ]; then echo "usage: bash tools/bl.sh [--blend file.blend] script.py [-- args]" >&2; exit 2; fi
if [ ! -f "$script" ]; then echo "[bl] ERROR: script not found: $script" >&2; exit 2; fi
if [ -n "$blend" ] && [ ! -f "$blend" ]; then echo "[bl] ERROR: blend file not found: $blend" >&2; exit 2; fi
extra=()
if [ "${1:-}" = "--" ]; then shift; extra=("--" "$@"); elif [ $# -gt 0 ]; then echo "[bl] ERROR: script args must follow '--' (got: $*)" >&2; exit 2; fi
desc="bl.sh $(basename "$script") ${blend:+$(basename "$blend")} (cwd $(pwd))"
if [ "${BL_RENDER_LOCK:-0}" = 1 ]; then sr_acquire render render2 -- "$desc"; fi
sr_acquire blender_slot0 blender_slot1 blender_slot2 blender_slot3 -- "$desc"
# convert to Windows paths (retry: fork can fail transiently when memory is tight)
_winpath() { local r="" i; for i in 1 2 3 4 5; do r=$(cygpath -w "$(realpath "$1")" 2>/dev/null) && [ -n "$r" ] && { echo "$r"; return 0; }; sleep 2; done; return 1; }
args=(-b)
if [ -n "$blend" ]; then wb=$(_winpath "$blend") || { echo "[bl] ERROR: could not resolve path $blend" >&2; exit 3; }; args+=("$wb"); fi
ws=$(_winpath "$script") || { echo "[bl] ERROR: could not resolve path $script" >&2; exit 3; }
args+=(-y --factory-startup --python-exit-code 1 --python "$ws")
"$BL" "${args[@]}" "${extra[@]}"
rc=$?
[ $rc -ne 0 ] && echo "[bl] Blender exited with code $rc ($(basename "$script"))" >&2
exit $rc
