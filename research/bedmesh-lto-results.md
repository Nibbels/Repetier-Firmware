# Recovery layout experiment — current integrated BedMesh source

Research checkout [7e052c9](https://github.com/Nibbels/Repetier-Firmware/commit/7e052c90550e1b1101ce987ca58d0485aee39560), production inputs exactly [a3d97e92](https://github.com/Nibbels/Repetier-Firmware/commit/a3d97e9288bb135379e21138494a646b9f0ca816); Git diff of Repetier, tools, tests and canonical/native workflows checked by research script. Standard actual push CI [#1706](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46773842034), [#142](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46773842039), [#662](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46773842020) all successful. Research [run 46775658434](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46775658434) four matrix jobs successful, pinned Arduino CLI 1.2.2/core 1.8.6. Standard archive SHA256 checked inside each research job against GitHub's exact named artifact; standard summary source and empty failures checked. Results below parsed from job logs; archive digests are GitHub-reported, not independently downloaded/rehashed here.

| Board | Standard total / code / pad / boot margin | Default optimized total / code / pad / boot margin | 8 partitions total / code / pad / boot margin | 16 partitions total / code / pad / boot margin | SRAM |
|---|---|---|---|---|---:|
| RF1000 | 244474 / 243778 / 696 / 9478 | 244474 / 243778 / 696 / 9478 | 244110 / 243762 / 348 / 9842 | 244008 / 243752 / 256 / 9944 | 5776 |
| RF2000 | 252606 / 250156 / 2450 / 1346 | 252606 / 250156 / 2450 / 1346 | 251198 / 250140 / 1058 / 2754 | 250386 / 250130 / 256 / 3566 | 5740 |
| RF2000v2 | 252606 / 250160 / 2446 / 1346 | 252606 / 250160 / 2446 / 1346 | 251198 / 250144 / 1054 / 2754 | 250390 / 250134 / 256 / 3562 | 5858 |
| RF2000-X44 | 250322 / 246098 / 4224 / 3630 | 250322 / 246098 / 4224 / 3630 | 246798 / 246082 / 716 / 7154 | 246326 / 246070 / 256 / 7626 | 5755 |

All units bytes; code = total minus padding, includes ordinary linked data image. Default optimized emitted 5 partitions and reproduced standard resource totals. Requested 8 and 16 yielded exactly 8 and 16 in each probe. All twelve final exact-layout links passed the existing recovery verifier, vector/boot replay, watchdog instruction checks and linked renewal audit; final program bytes equal probe program bytes, both margins >=256. SRAM unchanged for every layout. Renewal audit unchanged within each board: Timer3/Timer5/lease leaf 230/80/135 clocks RF1000/X44, 245/80/150 clocks RF2000/v2; guard 1024. This is not a full-image timing or stack proof.

16 relative to standard: total -466/-2220/-2216/-3996 B; raw program -26/-26/-26/-28 B; padding -440/-2194/-2190/-3968 B. This is mainly recovered layout space, not removal of code. All four 16-layout images leave exactly 256 B recovery padding. Do not equate 256 B with a desirable forever-fixed margin; each future source change must reselect and verify.

| Board | 16-layout selected partitions; named text fill | 16-layout ELF SHA256 | Artifact ID and GitHub-reported SHA256 |
|---|---|---|---|
| RF1000 | 5,6,11,12,13,14,15; yes | 626d716085e3951cc70d98860a81a85c0d155a629eea3b1bc1fef1850ca5572c | 15554817567 / f6018686be4db415683446663ddb981edcfe9f0e5cb96e0f35f75403626dd5bd |
| RF2000 | 0,1,2,9,12; no | 3c5e8066b441d4f0dc18fa421817fc1832e0a58f0830f0f19826520d5a524d7e | 15554406562 / 06e6a1bebee9511b4c2b5e95eb9116ad5dda4ce7809ece25c2238e8f3eb2a38e |
| RF2000v2 | 1,2,4,6,7,8,12,15; no | 276d033e31abe4d6320e48ed150d8b8065902d86ca561c4f9c494f55b1ea6128 | 15555261081 / 6406c32624976073c222e8de1bc19a5547e95c762abcd19daa8d8da514848bf7 |
| RF2000-X44 | 0,1,2,5,8,12,14; no | 55ddf83a81a1c7b116cffe38cdbf027f1ca1e52b16e94a8b970594ecc334c238 | 15555350751 / 755f57e7358512b57083b833c5bde69ae14ba15602da22018b8a4e5096a33a69 |

Job logs: [RF1000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46775658434/job/143100325565), [RF2000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46775658434/job/143100325954), [RF2000v2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46775658434/job/143100325725), [X44](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46775658434/job/143100325099). Rebuild using the pinned research script and original source; no fixed board-specific partition lists should ship.

Disposition: 16 is preferred candidate, not qualified production policy. Compare full canonical/native/CMake/paired, A73/IRQ/foreground/stack and linked motion on exact candidate source and then current Task0032 integration SHA. Do not combine with CMP owner change while measuring. No compiler upgrade, no hardware experiment, no flash. Task0032/0039 owns any integration; [coordination comment](https://github.com/Nibbels/Repetier-Firmware/pull/117#issuecomment-7330079742).
