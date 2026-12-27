#!/bin/sh
# ویدیوی خام دمو را با HEVC/H.265 کم‌حجم می‌کند (کیفیت بالا، حجم کم).
# استفاده: sh scripts/compress_demo.sh <input.mp4> docs/demo.mp4
set -e
ffmpeg -y -i "$1" -vf "fps=30" -c:v libx265 -crf 28 -preset slow -tag:v hvc1 \
  -c:a aac -b:a 96k -movflags +faststart "$2"
