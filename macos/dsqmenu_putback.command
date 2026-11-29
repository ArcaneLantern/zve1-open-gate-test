#!/bin/bash
# ZV-E1 (firmware 2.02): put the De-Squeeze Display menu item (dsqmenu_apply) back to stock. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply dsqmenu-putback "$@"
