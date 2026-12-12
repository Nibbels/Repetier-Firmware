# Task0043 — Standard runtime integration and exact Main acceptance

## Current disposition — 2026-12-12

**INTEGRATED, exact Main qualification pending.** PR [#259](https://github.com/Nibbels/Repetier-Firmware/pull/259) merged normally as [4f169e38b874e2671b24fb00a4cdcd653f1f928f](https://github.com/Nibbels/Repetier-Firmware/commit/4f169e38b874e2671b24fb00a4cdcd653f1f928f), parents `e278cc2c97b6897506b26699759d9203199a61b2` and `b4437c31ebc37355e4111cd8f09b1ca9408c1753`, full tree `77e941877fc6091d108b922bd3f4da698f6aa051`. Main preserves the approved parallel work order and prior 0032/CU070 acceptance documents. Its `Repetier`, `tests`, `tools`, `research` and `.github` inputs are byte-identical to the accepted candidate. The eleven differences from the candidate are excluded Markdown paths. The current Main push has 222 changed paths; actual admission of all three full workflows was verified rather than relying on an absent path-filter result.

Exact push runs: [Canonical #2825](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48977617597), [Native #1261](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48977617607), [Supplemental #1781](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48977617598). Canonical and Native are pending; Supplemental is SUCCESS. Last completely accepted Main remains `7b7110fd` until actual final-archive acceptance below is completed. Candidate acceptance below does not substitute for the pending exact Main result.

## Accepted candidate input

Source `b4437c31ebc37355e4111cd8f09b1ca9408c1753`; actual tested PR merge `0b9b059bde35792d0198f3906653bff3f7978a0c`, parents 7b + b443. Both have full tree `1c6c1d3e7758ed798196c068b6edd2ae81526302`, production subtree `0549b1c86f4f5e9f4e7e6904ac92ed8b60e06894`. Canonical [#2824](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48970399064), Native [#1260](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48970399041), Supplemental [#1780](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48970399042) SUCCESS/Attempt1. The owner completed its acceptance and handed the non-draft PR to 0032; 0032 independently repeated final-archive review before merging.

| Original final archive | Artifact | Bytes | SHA256 |
|---|---:|---:|---|
| Canonical #2824 | 16616893548 | 84118486 | `c13d1de1d9a35c48386789f02eaa10607906a20e197e02bd011f727b38192b47` |
| Native #1260 | 16617286325 | 30668196 | `15ea103dfaba7fbed9caab46d9a480d260d8d1662f3353857996dde01a7fb909` |

Both original ZIP sizes, hashes, CRCs and unique member names match. Actual staged production `.cpp`/`.h` files were derived from Git: 199 per board, all 796 byte comparisons PASS after removing only the documented Arduino line prefix. Twenty-four Canonical image/map hashes, sixteen Native image/map hashes, 204 actual Native object hashes, four CMake reports and all candidate/A73/IRQ pins were verified. CMake ELF/HEX/EEP images match Native on all four boards; maps are separately verified, not falsely called identical.

The unchanged maintained pair tool (`2ced7896daac337e1e7c48954be2092968daf8e05bea0e9f39e1c8ac5ad3d664`) was rerun on both final uploaded ZIPs. All four boards resolve every legitimate build difference and all six negative controls reject. Final report SHA256 `3f42674ae6d0bbbb701cc4b2c08fb088bb6fd6cbd456302b00285bb73310d05c`; only `nativeSha256` differs from the internal CI report because the final uploaded Native ZIP is now used. Byte identity between Canonical and Native is not claimed.

The earlier Canonical #2822 failure remains a failed historical run: its obsolete factory-On Active-CMP assertion was repaired without dropping pulse/continuous-CMP oracles, and the repaired fixture passed in #2824. Its image measurements alone were never substituted for complete acceptance.

## Source and behavior disposition

The installed standard controller owns positive P500..11000 with factory 7500, persistent P/S plus volatile selection, fresh identified DMS conversions and protected Z publication. The 180-micrometer factory cap limits future increments. Only eligible movement actually activated by the executor changes minimum-height membership: higher deposition preserves S without learning, and a later lower activation clears transient S and stale observation authority. Planner read-ahead cannot perform that reset.

The old periodic regulator, M3909 handler/dispatch/queued activation, AutoStart authority and duplicate pause sample authority are removed. Digit CMP remains fully installed with factory-Off; valid saved 1/2 load unchanged without writes, while existing invalid-block recovery and explicit factory reset remain distinct. The manual 5-micrometer transfer and independent thermal/motion/pressure protections remain. Optional automatic M3912 force-reference selection is later work.

Both MotionPlanner files, MoveQueue.h, HAL.cpp, PressureProtection.h, BedCompensation.h and UiMenu.h are unchanged from qualified Main 7b. This merge does not install Task0044's full planner or change physical queue capacity. Executor, settings, pause and terminal hooks add actual observation invalidation/activation at their real owners; shared tests now exercise installed sources instead of generated preparation overlays.

## Candidate resource and conditional timing changes against Main 7b

Board order below is RF1000 / RF2000 / RF2000v2 / RF2000-X44. Values are from the actual accepted candidate images, not estimates from source.

| Board | Flash / delta | Static SRAM / delta | Conditional FG stack / delta | IRQ stack | Conditional free / delta | Flash growth after both margins |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 244688 / +3776 | 4410 / +30 | 1704 / +34 | 136 | 1942 / -64 | 9008 |
| RF2000 | 251918 / +3442 | 4551 / +28 | 1679 / -1 | 137 | 1825 / -27 | 1778 |
| RF2000v2 | 251878 / +3442 | 4571 / +28 | 1679 / -1 | 137 | 1805 / -27 | 1818 |
| RF2000-X44 | 246970 / +3426 | 4419 / +30 | 1678 / -1 | 137 | 1958 / -29 | 6726 |

Recovery padding remains 256 B; recovery entry 0x20000 and all 36 boot replay cases pass on every board. Upper image gaps are 9264/2034/2074/6982 B, with the additional required 256 B upper margin accounted for in the growth column. Static SRAM and conditional stack/free diagnostics do not establish an unconditional queue-growth budget.

Largest closed foreground masks remain 919/1192/1192/993 cycles. The separate conditional single-Timer1 blackout increases by 64 cycles to 2169/2175/2175/2150; its composed conditional lease response increases by the same 64 to 22932/23789/23789/23176. At 16 MHz the delta is 4 microseconds. Do not describe the whole timing report as unchanged merely because its largest foreground mask is unchanged. Global P0 status remains open, `releaseProof=false`, `physicalAcceptance=false`, `timer1FullInvocationWcet=null`; RF1000 progress-grant diagnosis remains unverified. Joint E, arrival/service, workload, numerical-domain and global stack/final-image obligations remain with 0032/0036.

## Retained candidate references

0043 already retained both required original ZIPs; 0032 independently downloaded and checked the two transfer receipts, including their ZIP CRC/SHA and PUT 201/readback equality. No duplicate candidate transfer was made.

| Reference | External path | Transfer / request commit |
|---|---|---|
| Canonical | `Repetier-Firmware-Archive/new-evidence/Task0043/runtime-2824-b4437c31-artifact-16616893548.zip` | [48975970878](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48975970878), `f637caaafa5263400d073885d23aeb75ec2f01bc` |
| Native | `Repetier-Firmware-Archive/new-evidence/Task0043/native-1260-b4437c31-artifact-16617286325.zip` | [48976059924](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48976059924), `dcc4c19d871b210b2054d172ed9f08a432fe166a` |

Receipts 16617123631/16617177313, SHA256 `9f220ce4ca874e3eb5a5853e7435f0eb3baa7706e5305400418f3fd82b751b91` / `88573b4301ab1209cb6053633854430b270fd1594fb176e24948f2b56b4fbde9`, respectively. Uploaded/readback bytes and hashes equal the candidate archive table above.

## Shared next composition

Follow the [owner-approved work order](../TASKS.md#owner-approved-work-order--2026-12-12). 0032 continues peripheral transport/LCD and CU057/CU062 work while 0044 selects the planner and fixed queue allocation. The actual 0043 runtime is now the integration input for its E/DMS/executed-activation, Flash/SRAM and service contracts.

At inspected 0044 head `7c7ab370`, the documented production candidate `4786d1f3` combined with 0043 b443 has a local Flash deficit of at least 1880/1840 B on RF2000/v2 against the defined both-margin budget. See its [pinned composition evidence](https://github.com/Nibbels/Repetier-Firmware/blob/7c7ab370098a3837e1a38e88aeb5722f34cde5a4/docs/task0044-advance.md). These are isolated candidate measurements, not merged Main results. The later [0043 owner scope](Task0043.md) separately authorizes atomic Digit-CMP retirement plus immediately following restoration documentation. That future candidate is not part of this acceptance, and no new saving is accepted from that instruction alone. Finish common budget/planning selection before joint final 0032 qualification, compiler comparison, mandatory 0036 and independent audit.
