# Single heat-bed scan using existing heater setpoints

[Worker source](https://github.com/Nibbels/Repetier-Firmware/commit/aa261f66cd13233bc37249af48647aa81acd9003) aa261f66cd13233bc37249af48647aa81acd9003 was tested as [PR merge](https://github.com/Nibbels/Repetier-Firmware/commit/5431955f3333b01983a3e103dd26bc8aeb3ec02c) 5431955f3333b01983a3e103dd26bc8aeb3ec02c. The actual first parent was 765e372b7e4d699956ec37718c4291a026a23518. The tested Repetier tree was 2cd7b26987ba3bcde242e7e947453da976c6be26.

| Hosted workflow | Attempt | Result | Executed jobs | Skipped jobs |
|---|---:|---|---:|---:|
| [RFx000 firmware #1864](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47315360093) | 1 | failure | 1 | 0 |
| [RFx000 native AVR candidate #300](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47315360177) | 1 | failure | 1 | 0 |
| [Task0032 simulation checks #820](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47315360108) | 1 | success | 2 | 46 |

| Board | Raw Flash B | Delta from hosted #1861 B | Static SRAM B | Recovery geometry |
|---|---:|---:|---:|---|
| RF1000 | 247246 | -2910 | 6054 | 247506 B padded, internal 260 B, boot margin 6446 B |
| RF2000 | 253708 | -2876 | 6022 | 268 B minimum additional raw saving |
| RF2000v2 | 253710 | -2876 | 6140 | 270 B minimum additional raw saving |
| RF2000-X44 | 249470 | -2908 | 6037 | 249726 B padded, internal 256 B, boot margin 4226 B |

The canonical and native raw maps and linked verification summaries agree on all board sizes and margins. No host replay failure was reported across 116 host reports. The retained host records cover start/cancel, cold and distinct heated targets, a changed target during the grid, measured and persisted mesh heights, saved-slot recovery, dual-tool admission and mid-scan tool controls, DMS faults, UI and thermal emergency paths. The shared scan dynamics replay emitted 46 rows, SHA256 ade5e74558b45a2b0c7e5b4b85ffbded527f778789d63586eaff24e625072e4e. Source tests are bound to the merge above. The workflow job steps and exact aggregate build failures appear in ci-record.json. No hardware was run.

The compact ZIP includes all original host reports, both workflow summaries, four raw AVR maps per builder, fitting-board final ELFs and maps, recovery verifier records and both supplemental artifacts as original ZIP bytes. original-members.json covers all original member bytes by SHA256, and retained-member-paths.json identifies selected original files deduplicated by content. Exact GitHub run IDs, attempts, artifact IDs, bytes and SHA256s appear in ci-record.json. The compact ZIP contains 164 entries and is 4059553 bytes, SHA256 88df3a26bb84471675c54d7fe5ac508cbfd57ee3661843f0d3865b6ded90bb08.
