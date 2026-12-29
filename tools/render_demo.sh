#!/usr/bin/env bash
# Apple tarzı 62 sn demo videosunu yeniden üretir (1920x1080, 30 fps).
# Gereksinim: python3 -m playwright install chromium  ·  pip install imageio-ffmpeg
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/render_frames.py /tmp/adversary_frames
FF=$(python3 -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())")
"$FF" -y -loglevel error -framerate 30 -i /tmp/adversary_frames/f%05d.jpg \
  -vf "scale=in_range=full:out_range=tv:out_color_matrix=bt709" \
  -c:v libx264 -preset slow -crf 19 -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -movflags +faststart docs/demo.mp4
echo "hazır → docs/demo.mp4"
