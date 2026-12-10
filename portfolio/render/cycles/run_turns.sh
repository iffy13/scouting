#!/bin/bash
# Blender turntables for the character models: 48 frames, a full turn, then encoded to mp4
cd "$(dirname "$0")"
M=/home/user/iffy13/iffy-portfolio/site/assets/models
for spec in anime:violet harpy:violet knight:ember runner:slate dress:rose; do
  IFS=: read n t <<< "$spec"
  MODEL=$M/$n.glb NAME=$n THEME=$t SHOT=hero ANIM=48 W=480 H=600 SAMPLES=20 /tmp/bpyenv/bin/python char_hero.py draft 2>&1 | grep -E "Traceback|rror:"
  ffmpeg -v error -y -framerate 16 -i ../out_cycles/turn_$n/f_%04d.png -c:v libx264 -crf 24 -pix_fmt yuv420p -movflags +faststart ../out_cycles/turn_$n.mp4 && echo "mp4 $n"
done
echo TURNS-DONE
