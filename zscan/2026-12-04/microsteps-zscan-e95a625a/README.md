# Combined zScan and fixed-Z16 microstep qualification

[PR #128 worker](https://github.com/Nibbels/Repetier-Firmware/commit/e95a625a31f877a4cfff42867124443b9fb42235) consumed the resolved handoff from [PR #132](https://github.com/Nibbels/Repetier-Firmware/pull/132). Actual tested merge [d90ee8651b5a](https://github.com/Nibbels/Repetier-Firmware/commit/d90ee8651b5a21505a8f53591a468297864da09c) has first parent 765e372b7e4d699956ec37718c4291a026a23518 and second parent e95a625a31f877a4cfff42867124443b9fb42235. Production tree b71bed756cb0719077e5cc27f5e15a0a2ffde56d.

| Workflow | Attempt | Outcome | Executed jobs | Skipped jobs |
|---|---:|---|---:|---:|
| [RFx000 firmware #1865](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47317083427) | 1 | failure | 1 | 0 |
| [RFx000 native AVR candidate #301](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47317083403) | 1 | success | 1 | 0 |
| [Task0032 simulation checks #821](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47317083389) | 1 | success | 2 | 46 |

| Board | Raw Flash B | Delta from #1864 B | Static SRAM B | Internal recovery padding B | Boot margin B |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246310 | -936 | 6053 | 256 | 7386 |
| RF2000 | 252756 | -952 | 6021 | 256 | 940 |
| RF2000v2 | 252760 | -950 | 6139 | 256 | 936 |
| RF2000-X44 | 248532 | -938 | 6036 | 256 | 5164 |

The canonical and native raw maps agree on every board. 116 canonical host report files; host failures reported: False. All four layouts meet both 256-byte reserves: True. Native CMake reproducibility and exact canonical/native pair record present: True. Both aggregate summaries and workflow step outcomes are retained, including conditional stages. No hardware execution.

Canonical scan dynamics: 46 source-bound observation rows, SHA256 ade5e74558b45a2b0c7e5b4b85ffbded527f778789d63586eaff24e625072e4e. Retained replays include DRV8711 register traffic, the XY/E menu limits, typed EEPROM, mesh loading, calibration, scan targets and operator workflows. The ZIP retains all canonical host output, all four raw maps from both builders, fitting ELF/HEX/maps, final recovery verifiers, relevant linked motion and Z reports, CMake and pair outputs where produced, and every original supplemental archive. Full original member sizes and hashes cover every source artifact; selected identical members are included once.

The compact ZIP contains 203 members, 10904321 bytes, SHA256 1e6205e1dbca641c72170fc663c8c41c628f09888b684fce90663535319e1b9c. The original archive IDs, SHA256 digests and workflow links are in ci-record.json. The temperature-neutral predecessor is [hosted #1864/#300](https://github.com/Nibbels/Repetier-Firmware/tree/e18c69db17d55a4db06534fbb0eacca30b4c2ad9/zscan/2026-12-04/neutral-hbs-aa261f66).

The canonical host and AVR build reported zero failures and all four recovery layouts passed, but the linked IRQ proof step exited 1. Vector 17 on RF2000-X44 reported closedConditionalGraph=false and AssertionError(set()); the other three vector-17 records carry their ELF SHA256. The later linked advance-debt replay consumed the incomplete budget and raised KeyError for elfSha256. The original IRQ record and failing step log excerpts are inside the ZIP. Native #301 passed including CMake/pair; supplemental #821 passed.
