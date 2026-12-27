#!/bin/sh
# ویدیوی خام دمو را کم‌حجم می‌کند: 720p، 12 فریم، بدون صدا.
# استفاده: sh scripts/compress_demo.sh <input.mp4> docs/demo.mp4
set -e
ffmpeg -y -i "$1" -vf "scale=-2:720,fps=12" -an -c:v libx264 -preset slow -crf 31 -movflags +faststart "$2"
