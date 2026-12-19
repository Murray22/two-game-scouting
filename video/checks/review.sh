#!/bin/bash
# Review images for a rendered cut: contact sheets (1 fps, 30 s each) and a phone test (360 px wide, one frame every 3 s).
# Usage: checks/review.sh <video.mp4> <out_dir>. Adapted from the football entry's checks/review.sh (the author's own code, MIT).
set -euo pipefail
V=$1
OUT=$2
mkdir -p "$OUT"
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V")
N=$(awk -v d="$DUR" 'BEGIN{printf "%d", (d + 29.999) / 30}')
for ((i = 0; i < N; i++)); do
  ffmpeg -loglevel error -y -ss $((i * 30)) -t 30 -i "$V" -vf "fps=1,scale=320:-1,tile=6x5" -frames:v 1 "$OUT/contact_$((i + 1)).png"
done
ffmpeg -loglevel error -y -i "$V" -vf "fps=1/3,scale=360:-1,tile=6x10" -frames:v 1 "$OUT/phone.png"
echo "review images in $OUT (video ${DUR}s)"
