#!/bin/sh
# Renders the three Cycles samples at full size, one after another (about 6 minutes each on 4 CPU cores).
cd "$(dirname "$0")"
PY=${PY:-python3}
for s in ${SCENES:-serum jar knight}; do $PY $s.py final; done
