#!/bin/bash
# final hero + portrait renders for the character models. Usage: ./run_chars.sh
cd "$(dirname "$0")"
M=/home/user/iffy13/iffy-portfolio/site/assets/models
for spec in anime:violet:4.3 harpy:violet:4.35 knight:ember:4.5 runner:slate:4.0 dress:rose:4.3; do
  IFS=: read n t z <<< "$spec"
  for shot in hero portrait; do
    MODEL=$M/$n.glb NAME=$n THEME=$t SHOT=$shot HEADZ=$z W=1200 H=1500 SAMPLES=96 /tmp/bpyenv/bin/python char_hero.py final 2>&1 | grep -E "Traceback|rror:|wrote"
  done
done
echo CHARS-DONE
