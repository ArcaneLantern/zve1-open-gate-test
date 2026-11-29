#!/bin/bash
# ZV-E1 (firmware 2.02): the menu item "De-Squeeze Display" in Display Option (stills and movie) with nine ratio choices, usable on a custom key. WRITES into the camera's memory (not firmware, not settings).
# A cold boot (battery out for 10 seconds) returns it to stock (a custom key then stays assigned but does nothing until you apply again). Put back with dsqmenu_putback.
# Apply an open-gate state first (its screen step S16 is what the movie lines need; without it only the stills lines work). Sony's own De-Squeeze setting is never touched.
# The step has its own read-only check (d36) and writes nothing unless every guard and site is as in the file.
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply dsqmenu "$@"
