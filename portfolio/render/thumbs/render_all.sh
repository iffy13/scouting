#!/bin/bash
# renders the final subject layers (full quality) and composes every thumbnail
cd "$(dirname "$0")"
for sc in ${SCENES:-vs loot escape hacker mc_hearts}; do /tmp/bpyenv/bin/python subjects.py draft $sc 2>&1 | grep -E "Traceback|Error:|wrote /" ; done
python3 build_specs.py >/dev/null
for n in ${SCENES:-vs loot escape hacker mc_hearts}; do node compose.js out/$n.json out/${n}_thumb.jpg; done
echo ALL-DONE
