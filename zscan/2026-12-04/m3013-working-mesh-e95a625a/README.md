# M3013 mesh reporting and an active bed scan

This local host replay exercises the unchanged production M3013 reporting handler from e95a625a31f877a4cfff42867124443b9fb42235. The fixture uses the repository's bed-mesh and external EEPROM model. It checks current-slot reporting with a dirty mesh and compensation enabled, selection/reporting of a different slot, and reporting the current slot while a partial scan grid is present. The assertions demonstrate loss of the in-progress marker on the last path. The script amends the test extraction and instrumentation in a temporary directory and uses the source tree's firmware directly.

Run report-replay.py with a checkout of that commit as its sole argument in a host environment with the existing bed-mesh test prerequisites. results.txt is stdout from this exact-source replay. This directory is independent of the fixed-Z16 CI archives and contains no candidate fix or hardware test.
