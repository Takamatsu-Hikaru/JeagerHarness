#!/usr/bin/env bash
# Batch final render of whole shots (mechanical; nobody inspects frames one by one — DESIGN §15).
# usage: bash tools/batch_final.sh <shot> [<shot> ...]        (default: every shot in shots.json, timeline order)
# Per shot: (1) rebuild scene.blend from build.py (so it picks up the latest shared assets/fx);
#           if the rebuild fails, keep the existing scene.blend and say so;
#           (2) move any old out/final to out/final_old_<stamp>;
#           (3) render f0..f1 at final quality in chunks of 24 frames via tools/render.sh;
#           (4) verify every frame exists and is not black; re-render missing/black frames once;
# Writes a one-line status per shot to build/final/batch_status.txt.
set -uo pipefail
P=/d/Craft/projects/shot-replica; cd "$P"
PY="$P/.venv/Scripts/python"
CR=$(printf '\r')
mkdir -p build/final
mapfile -t ALL < <("$PY" -c "import json;[print(k) for k in json.load(open('shots.json'))['shots']]" | tr -d "$CR")
SHOTS=("$@"); [ ${#SHOTS[@]} -eq 0 ] && SHOTS=("${ALL[@]}")
stamp=$(date +%Y%m%d_%H%M)
for s in "${SHOTS[@]}"; do
  rng=$("$PY" -c "import json;d=json.load(open('shots.json'))['shots']['$s'];print(d['f0'],d['f1'])" | tr -d "$CR")
  f0=${rng% *}; f1=${rng#* }
  echo "=== $s $f0..$f1  $(date +%H:%M)"
  rebuild="ok"
  if ! bash tools/bl.sh "shots/$s/build.py" > ".agents/logs/rebuild_$s.log" 2>&1; then
    rebuild="FAILED (rendered the existing scene.blend; see .agents/logs/rebuild_$s.log)"
  fi
  [ -d "shots/$s/out/final" ] && mv "shots/$s/out/final" "shots/$s/out/final_old_$stamp"
  t0=$(date +%s)
  for ((a=f0; a<=f1; a+=24)); do
    b=$((a+23)); [ $b -gt $f1 ] && b=$f1
    bash tools/render.sh "$s" --range $a $b --quality final > ".agents/logs/render_final_${s}_$a.log" 2>&1 \
      || echo "   chunk $a-$b returned an error (see .agents/logs/render_final_${s}_$a.log)"
  done
  bad=$("$PY" - "$s" "$f0" "$f1" <<'PY' | tr -d "$CR"
import sys, os, cv2
s, f0, f1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
bad = []
for f in range(f0, f1 + 1):
    p = f"shots/{s}/out/final/{f:04d}.png"
    im = cv2.imread(p) if os.path.exists(p) else None
    if im is None or im.max() < 3:
        bad.append(str(f))
print(",".join(bad))
PY
)
  if [ -n "$bad" ]; then
    echo "   retrying ${bad//,/ }"
    bash tools/render.sh "$s" --frames "$bad" --quality final > ".agents/logs/render_final_${s}_retry.log" 2>&1
  fi
  n=$(ls "shots/$s/out/final" 2>/dev/null | grep -c '\.png$')
  line="$s frames=$n/$((f1-f0+1)) rebuild=$rebuild minutes=$(( ($(date +%s)-t0)/60 ))"
  echo "   $line"; echo "$line" >> build/final/batch_status.txt
done
