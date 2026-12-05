# ZScan current #137 integration rebind

Owner requested refresh from Task0032/main. Actual integration 081c0422d16bba5119c3ca2b09a934d7e8b7cd8a, whole tree b8581a0043d519085222e4a20aab85071284cc57, production 10aeb310bf944fa61bea745984499ef5890b650a. Sole production owner remains Task0032. The archive branch deliberately does not merge production sources; current CI checks out exactly that integration revision. No firmware or hardware change.

Previous [#1939 checkpoint](../thermal-host-1939/README.md) contains 41 connected replays and prior numerical/ADC contracts. PR #137 changes fan PWM body, healthy thermal function code, LCD row invalidation and homing/queue modes, including scan XY admission. The interpreter now passes PC to peripheral read/write; the replay adapter was updated accordingly.

## Canonical and push equivalence

Push [Canonical #1949](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47541635240), [Native #385](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47541635181), [Supplemental #905](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47541635164) all green for exact 081c0422. [PR canonical #1948](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47539884929) (native #384 and supplemental #904 passed) tested 52a754978b347dd8d23abe1dd39bce51f685e37a, whose entire Git tree equals the integration tree above. Artifact 15941467245 downloaded and verified SHA256 1e303d945a27f127f1dfb940ce4c9bb70fd25f9a2d53379509368bbea98f2bbe. Exact #1949 artifact 15942567905 downloaded and verified SHA256 c09b8622088f30f593cb9e12136af735e3797262a965d3018c2ce8dbcc847dd0.

Direct archive comparison in local container: four each byte-identical ELF, application HEX, recovery HEX, EEPROM, symbols. All 174 prepared source files per board byte-identical. 77 compiler invocations per board agree after removing only unique temporary build roots and sorting by file; build options and both properties listings agree after normalizing those roots and the two extra.time fields. Compiler version outputs equal. IRQ CPU and UART wire bound board records identical. Linked transport board records differ only in disassembly_sha256; A73 board records differ only in hashes/disassembly.txt and hashes/build/firmware.map. Exact executable bytes and all compared numerical timing records agree. Thus #1948 replays are applicable to the exact #1949 push images. No assumption of identity with #1939.

## Numerical fit and 20 connected replays

Exact archive push [08ef1416](https://github.com/Nibbels/Repetier-Firmware/commit/08ef1416a311b7fe528521b9d866aa3ed5c61979), [CI 47543582558](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47543582558), all four jobs green. verify-rebind.py checks all 696 prepared source instances against integration Git blobs and full 2290 reachable fit/trace instruction relocation-equivalence per board with #1939. Raw rebind.json SHA256 e375dc13fca85c78609477789b1ac42a5bdab3b786738c6cf2cdaa5cb3321a51. Prior specialized 282624 own-cycle fit bound remains valid under the same numerical capture-domain premises, not an outer-service proof. All 20 nonempty heater subsets pass actual 24-point warm sealed trace, full 127-byte diagnostic burst, M360, actual temperature tick inside first fit, one LCD row. Every selected heater at requested PWM 255 receives two actual distinct ticket reservations/retirements and positive Timer3 grants before each actual Timer5 progress/WDR. All 127 bytes received, 5 consumed, exact 122 retained; no RX loss, timer expiry, compare or overflow coalescence. The old #1939 stationary reserve limit is a regression reference only, not a proved current budget.

| Board | Masks | Max second tick to reserve (clocks) | Max reserved age (Timer3 ticks) | Max individual grant interval (clocks) |
|---|---:|---:|---:|---:|
| RF1000 | 3 | 760326 | 1155 | 2349169 |
| RF2000 | 7 | 854168 | 2602 | 2422523 |
| RF2000v2 | 7 | 851024 | 2591 | 2428001 |
| RF2000-X44 | 3 | 761071 | 1733 | 2349232 |

Worst measured reserve 53.3855ms (RF2000 all three active), max age 41.632ms, longest individual grant interval 151.7500625ms. Finite observations, not worst-case certificate. Reports include actual measured endpoint ages. Source and report archive [manifest](reports/manifest.json) includes raw byte counts and SHA256 in per-board JSON bundles, gzip/base64 reconstructed from contiguous original CI log chunks.

## Changed timing inputs

Compared #1939 with #1948 (same images as #1949): PWM vector phase-restricted peak body clocks 1341/1592/1592/1441 -> 1344/1595/1595/1444. Base cost +3, event surcharges unchanged; Timer3/5 local renewal bounds and progress-check-to-grant/last-high guard diagnostic values unchanged. Global SRAM +4B per board; raw Flash +230/+290/+288/+218B; A73 conditional free SRAM 1163/1122/1004/1117B. Do not copy previous stationary ADC 11-clock minimum margin on RF2000 family without full new proof.

## Resume

Use exact #1949 artifact for new analyses. Rebind prior stationary T1/COMPB/OVF/ADC prefix and sparse-skip bounds, including updated foreground open-credit graph, then the joint finite-window fit/host/thermal path. Prior 41 historical tests preserved, 20 new connected tests valid on latest matched production; additional host owner, partial PWM, wrap and motion-to-idle cases still require qualification. No production modification; releaseProof=false.

## Active stationary script recovery

Prior archive bundles contain the actual earlier stationary/ADC/transition scripts, with complete package SHA256 pins. Recover only .py source, check archive hashes and compile syntax; do not execute or silently change old image pins. Review and rebind against #1949 after recovery. Reuse the task-private workflow file (prior 20-case execution remains pinned to 08ef1416). No production change.
