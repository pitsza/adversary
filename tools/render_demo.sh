#!/usr/bin/env bash
# Build assets/demo.mp4 from scratch: deterministic frames (and optional music).
#
#   bash tools/render_demo.sh              # silent cut (what the README ships)
#   MUSIC=1 bash tools/render_demo.sh      # same cut with the generated music bed
#
# Requires: pip install playwright imageio-ffmpeg && python3 -m playwright install chromium
set -euo pipefail
cd "$(dirname "$0")/.."

OUT=${1:-assets/demo.mp4}
FRAMES=${FRAMES_DIR:-/tmp/adversary_frames}
MUSIC=${MUSIC:-0}
mkdir -p build

echo "1/3  capturing frames (1920x1080, 30 fps)…"
rm -rf "$FRAMES"
python3 tools/demo_video/render_frames.py "$FRAMES"

echo "2/3  encoding video…"
FF=$(python3 -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())")
"$FF" -y -loglevel error -framerate 30 -i "$FRAMES/f%05d.jpg" \
  -vf "scale=in_range=full:out_range=tv:out_color_matrix=bt709" \
  -c:v libx264 -preset slow -crf 21 -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  build/video_silent.mp4

if [ "$MUSIC" = "1" ]; then
  echo "3/3  synthesising the music bed and muxing audio…"
  python3 tools/demo_video/make_music.py
  "$FF" -y -loglevel error -i build/video_silent.mp4 -i build/music.wav \
    -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 160k -shortest \
    -movflags +faststart "$OUT"
else
  echo "3/3  no music (set MUSIC=1 for the scored version)…"
  "$FF" -y -loglevel error -i build/video_silent.mp4 -c copy \
    -movflags +faststart "$OUT"
fi

echo "done -> $OUT"
