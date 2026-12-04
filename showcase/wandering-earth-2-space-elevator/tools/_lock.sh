# Shared lock helpers for tools/bl.sh and tools/render.sh (source this file, do not run it).
# Locks are directories under .agents/locks (mkdir is atomic). Each lock dir holds an "owner" file:
#   <windows pid> <bash pid> <start epoch> <description>
# A background heartbeat touches the owner file every 60 s while the holder lives.
# A lock is stale (and is broken) when its owner process is dead or its heartbeat is older than
# SR_LOCK_STALE_S (default 1800 s = 30 min).
SR_ROOT=/d/Craft/projects/shot-replica
SR_LOCKS="$SR_ROOT/.agents/locks"
SR_LOCK_STALE_S="${SR_LOCK_STALE_S:-1800}"
mkdir -p "$SR_LOCKS" "$SR_ROOT/.agents/tmp" "$SR_ROOT/.agents/logs"
export TMP="$(cygpath -w "$SR_ROOT/.agents/tmp")"; export TEMP="$TMP"; export TMPDIR="$SR_ROOT/.agents/tmp"

_sr_winpid() { cat /proc/$$/winpid 2>/dev/null || echo 0; }

# _sr_pid_alive <winpid> : 0 if alive OR if liveness cannot be determined (fork/tasklist failure
# under memory pressure must never make a live lock look dead)
_sr_pid_alive() {
  local wp="$1" out
  [ -z "$wp" ] || [ "$wp" = 0 ] && return 1
  out=$(tasklist //FO CSV //NH //FI "PID eq $wp" 2>/dev/null) || return 0   # cannot tell -> alive
  case "$out" in *"\"$wp\""*) return 0 ;; esac
  [ -n "$out" ] && return 1      # tasklist ran fine (localized "no tasks" message) and pid absent
  return 0
}

# _sr_lock_stale <lockdir> : 0 if stale
_sr_lock_stale() {
  local d="$1" f="$1/owner" now age wp
  now=$(date +%s)
  if [ ! -f "$f" ]; then
    # owner file not written yet (or lost): stale only if the dir itself is older than 60 s
    [ -d "$d" ] || return 1
    age=$(( now - $(stat -c %Y "$d" 2>/dev/null || echo "$now") ))
    [ "$age" -gt 60 ] && return 0 || return 1
  fi
  age=$(( now - $(stat -c %Y "$f" 2>/dev/null || echo "$now") ))
  [ "$age" -gt "$SR_LOCK_STALE_S" ] && return 0
  wp=$(cut -d' ' -f1 "$f" 2>/dev/null)
  _sr_pid_alive "$wp" && return 1
  return 0
}

# _sr_break_if_stale <lockdir> : remove the lock if (still) stale, under a short-lived breaker lock
_sr_break_if_stale() {
  local d="$1" b="$1.break"
  if [ -d "$b" ]; then
    local bage=$(( $(date +%s) - $(stat -c %Y "$b" 2>/dev/null || date +%s) ))
    [ "$bage" -gt 60 ] && rm -rf "$b"
  fi
  mkdir "$b" 2>/dev/null || return 1
  if [ -d "$d" ] && _sr_lock_stale "$d"; then
    echo "[lock] breaking stale lock $(basename "$d") (owner: $(cat "$d/owner" 2>/dev/null || echo unknown))" >&2
    rm -rf "$d"
  fi
  rmdir "$b" 2>/dev/null
  return 0
}

# _sr_try_take <lockdir> <desc> : 0 on success
_sr_try_take() {
  local d="$1"
  if mkdir "$d" 2>/dev/null; then
    echo "$(_sr_winpid) $$ $(date +%s) $2" > "$d/owner"
    return 0
  fi
  return 1
}

SR_HELD_LOCKS=()
SR_HB_PID=""
_sr_release_all() {
  [ -n "$SR_HB_PID" ] && kill "$SR_HB_PID" 2>/dev/null
  local d
  for d in "${SR_HELD_LOCKS[@]}"; do
    # only remove the lock if we still own it
    if [ -f "$d/owner" ] && [ "$(cut -d' ' -f2 "$d/owner")" = "$$" ]; then rm -rf "$d"; fi
  done
  SR_HELD_LOCKS=()
}
_sr_start_heartbeat() {
  [ -n "$SR_HB_PID" ] && kill "$SR_HB_PID" 2>/dev/null
  local list=("${SR_HELD_LOCKS[@]}")
  ( while sleep 60; do for d in "${list[@]}"; do [ -f "$d/owner" ] && touch "$d/owner"; done; done ) >/dev/null 2>&1 &
  SR_HB_PID=$!
}
trap '_sr_release_all' EXIT
trap '_sr_release_all; exit 130' INT TERM

# sr_acquire <name1> [<name2> ...] -- <desc>
# Waits until ANY one of the named lock slots is free and takes it. Prints the taken name in SR_TAKEN.
sr_acquire() {
  local names=() desc="" waited=0 t0
  while [ $# -gt 0 ]; do
    if [ "$1" = "--" ]; then shift; desc="$*"; break; fi
    names+=("$1"); shift
  done
  t0=$(date +%s)
  while :; do
    local n
    for n in "${names[@]}"; do
      if _sr_try_take "$SR_LOCKS/$n" "$desc"; then
        SR_HELD_LOCKS+=("$SR_LOCKS/$n"); SR_TAKEN="$n"; _sr_start_heartbeat
        [ "$waited" = 1 ] && echo "[lock] got $n after $(( $(date +%s) - t0 )) s" >&2
        return 0
      fi
    done
    for n in "${names[@]}"; do _sr_break_if_stale "$SR_LOCKS/$n"; done
    if [ "$waited" = 0 ]; then
      local who=""; for n in "${names[@]}"; do who="$who [$n: $(cut -d' ' -f4- "$SR_LOCKS/$n/owner" 2>/dev/null)]"; done
      echo "[lock] waiting for ${names[*]} (held by:$who)" >&2
      waited=1
    fi
    sleep $(( 2 + RANDOM % 3 ))
  done
}
