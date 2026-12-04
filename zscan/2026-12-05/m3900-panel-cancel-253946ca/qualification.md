# Z-offset scan cancellation qualification

The normal cancellation action runs at the printer panel. M3900 requests a start. The serial replay checks both two adjacent M3900 commands and a G1 between two M3900 commands. The scan replay checks cancellation from the panel for both scan origins and verifies that a dispatched M3900 during an active scan leaves its settings intact.

| Revision | SHA |
| --- | --- |
| PR head | `253946cad3ac1bcfe1149e3fa0440342307dfd32` |
| Integration base | `3ad81bd882bd82740c5161e6fe2ee7cb18bc4041` |
| Tested PR merge | `80214f2f0665a8201df8efc1320a133d67ac25a4` |

All three pull-request checks passed for [PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133).

- [Canonical #1912](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47447241607) passed the host replays, four AVR builds and linked diagnostics. [Firmware evidence](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47447241607/artifacts/15901312786)
- [Native #348](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47447241598) passed the native and actual CMake recovery builds and matched the canonical linked images. [Native evidence](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47447241598/artifacts/15902660523)
- [Supplemental #868](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47447241602) passed.
