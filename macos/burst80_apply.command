#!/bin/bash
# ZV-E1 (firmware 2.02), stills: RAW continuous shooting at 80 ms instead of 100 ms for the Hi+ speed (the contributed design in contrib/zv-e1/burst). One PAL ZV-E1 measured 12.49 fps over 42 RAW shots.
# WRITES into the camera's memory (a 3-word table in the coprocessor RAM; not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock. Put back with burst80_putback.
# Independent of the open-gate states. Long bursts, heat, AF and image quality were not tested. Cold boot with the battery out before running, stills mode.
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply burst80 "$@"
