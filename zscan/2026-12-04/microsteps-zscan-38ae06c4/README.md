# Combined zScan and fixed-Z16 microstep qualification

[PR #128 worker](https://github.com/Nibbels/Repetier-Firmware/commit/38ae06c42c3ce38c836c72f95ceeae8005607651) consumed the resolved handoff from [PR #132](https://github.com/Nibbels/Repetier-Firmware/pull/132). Actual tested merge [bfde4412bb89](https://github.com/Nibbels/Repetier-Firmware/commit/bfde4412bb892c420d785769e1c38e0b42ae451f) has first parent 765e372b7e4d699956ec37718c4291a026a23518 and second parent 38ae06c42c3ce38c836c72f95ceeae8005607651. Production tree b71bed756cb0719077e5cc27f5e15a0a2ffde56d.

| Workflow | Attempt | Outcome | Executed jobs | Skipped jobs |
|---|---:|---|---:|---:|
| [RFx000 native AVR candidate #302](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47320370857) | 1 | success | 1 | 0 |
| [RFx000 firmware #1866](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47320370896) | 1 | success | 1 | 0 |
| [Task0032 simulation checks #822](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47320370901) | 1 | success | 2 | 46 |

| Board | Raw Flash B | Delta from #1864 B | Static SRAM B | Internal recovery padding B | Boot margin B |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246310 | -936 | 6053 | 256 | 7386 |
| RF2000 | 252756 | -952 | 6021 | 256 | 940 |
| RF2000v2 | 252760 | -950 | 6139 | 256 | 936 |
| RF2000-X44 | 248532 | -938 | 6036 | 256 | 5164 |

The canonical and native raw maps agree on every board. 116 canonical host report files; host failures reported: False. All four layouts meet both 256-byte reserves: True. Native CMake reproducibility and exact canonical/native pair record present: True. Both aggregate summaries and workflow step outcomes are retained, including conditional stages. No hardware execution.

Canonical scan dynamics: 46 source-bound observation rows, SHA256 ade5e74558b45a2b0c7e5b4b85ffbded527f778789d63586eaff24e625072e4e. Retained replays include DRV8711 register traffic, the XY/E menu limits, typed EEPROM, mesh loading, calibration, scan targets and operator workflows. The ZIP retains all canonical host output, all four raw maps from both builders, fitting ELF/HEX/maps, final recovery verifiers, relevant linked motion and Z reports, CMake and pair outputs where produced, and every original supplemental archive. Full original member sizes and hashes cover every source artifact; selected identical members are included once.

The compact ZIP contains 213 members, 12366137 bytes, SHA256 9c93a99a64ae759d684c3f9d475127295b2cc7424dc9245ba4eef3f3eee4c914. The original archive IDs, SHA256 digests and workflow links are in ci-record.json. The temperature-neutral predecessor is [hosted #1864/#300](https://github.com/Nibbels/Repetier-Firmware/tree/e18c69db17d55a4db06534fbb0eacca30b4c2ad9/zscan/2026-12-04/neutral-hbs-aa261f66).

The preceding hosted attempt at identical production subtree is [#1865/#301](https://github.com/Nibbels/Repetier-Firmware/tree/361c6b91f85a3372f3467f1134f6f9621cbc6add/zscan/2026-12-04/microsteps-zscan-e95a625a). This attempt changes the Timer1 evidence recognition. The test merge and exact board ELFs for each run are bound independently. Two local fit-and-frame reproductions are stored under derived/fit: 73 simulated cases per board on each attempt, 292 matching reference status/result pairs for each set of four. These are derived local results on hosted ELFs. All GitHub artifact bytes and hashes are identified separately.

The original 304833562-byte linked-advance-debt.json is stored alongside the ZIP as linked-advance-debt.json.xz. XZ decompression reconstructs the original canonical JSON byte-for-byte; compressed and original SHA256s are recorded in package.json, ci-record.json and the ZIP. The joint-chain-window and IRQ audit originals are inside the compact ZIP.
