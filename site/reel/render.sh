#!/usr/bin/env bash
# Render the hub reel with HyperFrames (Apache-2.0, free, runs locally: Node 22+, FFmpeg, Chrome).
# Writes site/public/media/hub-reel.mp4 and hub-reel.jpg (poster). No account, no paid service.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p assets
rm -f assets/*.png
for f in humanoids quadrupeds arms sim nvidia cad; do cp ../public/media/cat-$f-a.jpg assets/; done
cp ../node_modules/gsap/dist/gsap.min.js assets/
npx -y hyperframes@0.9.104 render . -o ../public/media/hub-reel.raw.mp4 --fps 30 --quality looks
# web-size encode: 1280x720 H.264, faststart so it streams
ffmpeg -y -loglevel error -i ../public/media/hub-reel.raw.mp4 -vf scale=1280:-2 -c:v libx264 -preset slow -crf 26 -pix_fmt yuv420p -movflags +faststart -an ../public/media/hub-reel.mp4
ffmpeg -y -loglevel error -ss 13.9 -i ../public/media/hub-reel.mp4 -frames:v 1 -q:v 4 ../public/media/hub-reel.jpg
rm ../public/media/hub-reel.raw.mp4
ls -lh ../public/media/hub-reel.*
