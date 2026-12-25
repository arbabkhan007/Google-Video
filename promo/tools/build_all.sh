#!/usr/bin/env bash
# Rebuild the 60 s promo end to end.
#   promo/tools/build_all.sh            full rebuild (render + mix + mux)
#   FAST=1 promo/tools/build_all.sh     reuse existing parts, only re-mux
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PY="${PY:-/tmp/venv/bin/python}"
BUILD="$ROOT/promo/build"
OUT="$ROOT/promo/The_Educators_Abdali_Campus_Cricket_2026_Promo.mp4"

FFMPEG="$("$PY" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')"
mkdir -p "$BUILD/parts"

if [[ "${FAST:-0}" != "1" ]]; then
  echo "== cleaning + levelling voice-over"
  "$PY" "$ROOT/promo/tools/prep_vo.py"

  echo "== rendering picture (two halves in parallel)"
  "$PY" "$ROOT/promo/tools/render_video.py" --full --start 0  --end 30 --video "$BUILD/parts/part_a.mp4" &
  PID_A=$!
  "$PY" "$ROOT/promo/tools/render_video.py" --full --start 30 --end 60 --video "$BUILD/parts/part_b.mp4" &
  PID_B=$!
  wait "$PID_A" "$PID_B"

  printf "file '%s'\nfile '%s'\n" "$BUILD/parts/part_a.mp4" "$BUILD/parts/part_b.mp4" > "$BUILD/parts/concat.txt"
  "$FFMPEG" -y -v error -f concat -safe 0 -i "$BUILD/parts/concat.txt" -c copy "$BUILD/video_silent.mp4"

  echo "== synthesising score, foley, crowd and the voice-over mix"
  "$PY" "$ROOT/promo/tools/make_audio.py" > "$BUILD/audio_report.json"
fi

echo "== muxing"
"$FFMPEG" -y -v error -i "$BUILD/video_silent.mp4" -i "$BUILD/mix.wav" \
  -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 320k -ar 48000 \
  -shortest -movflags +faststart "$OUT"
echo "done -> $OUT"
