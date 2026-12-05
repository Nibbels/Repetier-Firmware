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

## Stationary rebind on exact #1949

Recovered nine Python sources from the three pinned old proof bundles in [CI 47544416017](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47544416017), artifact 15942333460, SHA256 d4266ffc6d5c40badb62f1c4e5544636d4bd13628388a3447ffba64ec2c7355c. `recover-stationary.py` reproduces this from archive sources. New wrapper `stationary_rebind.py.xz` (compressed SHA256 cc3d3a8e486c077f988aa094c8a1b7048704bb32df45e6e8724eb81e9eec1a42; decompressed SHA256 6d945583aa68e5b14004bf9b6d43bafa0a7021636ea40c0bbdad04111a0ce99d) uses original pinned proof code plus independent exact-byte instruction reader, rechecks paths, ADC prefixes and recurrence. Old #1939 six checkpoint numbers per board reproduced exactly before accepting #1949. First local wrapper attempt failed on an unowned instruction address (PC zero); corrected reader to explicitly allow no owner, reran all checks. No production change.

Local execution and independent [hosted reproduction 47545510731](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47545510731) both passed for exact #1939 and #1949, at archive commit 30494c225b2c8865d66b23a60fd934c12c799640. Hosted raw report SHA256 exactly matches local output. Complete [compressed report](stationary-rebind.json.xz), 37968 bytes SHA256 db1e1b715b2bb08f9e0969cac8985056c066589a6fe03aaa1cfc23c585e620f0, reconstructed from all 25 contiguous CI log chunks. Raw JSON 1827560 bytes SHA256 71cb0a52214b959e133001b411081eadfaa40ee15b2dbd219a3b49a86a9bfa16.

| Board | PWM rearm slack clocks | Timer0 OVF to ACK upper | ADC ordinary ready slack | Reserve budget | Consume budget | Transition normalization upper |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 1397 | 12043 | 293 | 1306773 | 1165718 | 8334 |
| RF2000 | 863 | 12667 | 9 | 1019525 | 878470 | 9633 |
| RF2000v2 | 863 | 12667 | 9 | 1019525 | 878470 | 9633 |
| RF2000-X44 | 1333 | 12320 | 223 | 1167340 | 1018093 | 8782 |

Timer1 idle/validation/carry own path bounds 721/762/655 on all four. Healthy clean validation/idle-entry premises unchanged; temporary TOP strict steady-idle slack 547/23/23/373, validation slack 747/223/223/573. Sparse rotations 71/141/141/105; publication gaps 294762/582010/582010/434195; batch ages 434026/721274/721274/581651. No new unconditional entry proof. HAL production diff is fan owner/PWM; ADC code/event spacing unchanged. Typed motion admission and tool homing requirement do not change the checked stationary paths. All updated exact-image branch cuts/landmarks and inequalities checked.

20 finite linked replays above remain green. Worst observed reserve gap 854168 versus current conditional sufficient limit 1019525, difference 165357 cycles (10.3348125ms); this is measured separation, not a general foreground WCET margin.

## Resume

Last checked main 69cfd0908e7cef870f4c5d36960b38db72ad66d6 changes Task0032 test and task note only; production tree remains 10aeb310bf944fa61bea745984499ef5890b650a. Task0032 owns its new UART/ADC/Timer3 wrap experiment; do not duplicate it. Work on latest production images only after checking integration HEAD. Joint finite-window fit/host/thermal foreground proof remains open, as do general moving-entry chronology, partial PWM, wrap/fault cases, hardware acceptance and release. No firmware modifications. releaseProof=false.

## #1950 main synchronization and next connected cases

Owner requested refresh. Current integration 69cfd0908e7cef870f4c5d36960b38db72ad66d6, tree 6a218cb8b158663dff7f87f40cd88b7f32ca3a64, Repetier subtree unchanged 10aeb310bf944fa61bea745984499ef5890b650a. [Canonical #1950](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47544232380), [Native #386](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47544232425), [Supplemental #906](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47544232476) all green. Exact artifact 15943199526 SHA256 1b447b93efad6029e09b0517d035f4f35c9a5c0718259d2463be66d26d644e6c. Direct local comparison #1949 vs #1950: all four ELF/app HEX/recovery HEX/EEPROM/symbol members identical, all 696 prepared source instances identical, IRQ CPU and UART wire bound board records identical, A73 only map and disassembly hashes differ, transport only disassembly hash differs. Changes are Task0032 note and additional UART replay only. Carry #1949 stationary and connected results on exact byte identity. No duplicate investigation of Task0032 heater-off UART/ADC wrap experiment.

Extend current connected actual-main fixture with partial heater PWM (conditional admitted tune at cap 64/128/192, real controller and GPIO edges), simultaneous powered T3/T5 modulo wrap in fit or M360 and single-heater continuity. Five cases per board, actual full-ring ASCII diagnostic stress, not physical tuning or general arbitrary phase proof. Use source #1950 directly and verify actual wrap and W1C chronology, actual switched output edges, two positive grants per selected channel and two progress renewals. Distinguish ADC publication state transition from wrap-only flag update. Initial CI results below. No production modification; releaseProof=false.

## Partial PWM / powered wrap first series

[CI 47547029700](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47547029700), exact archive push 50d28aa5cea8a259864b1640bcfdbf08488c8900: 19/20 successful. All successful cases on exact #1950, real partial duty 64/128/192 by channel, actual rising/falling heater GPIO edges (generally six each), real temperature tick during first fit and full 127-byte ring, synchronous M360. Two actual distinct positive grants per selected heater and two actual progress renewals. All 15 successful wrap fixtures have actual T3/T5 wrap during first fit or M360 and precisely one actual T3 overflow W1C before next progress renewal. No enabled compare expiry, no UART RX loss, exact residual ring. Worst observed reserve 854757 clocks, reserved age 2606 ticks, both RF2000 all three selected with wrap during fit. The 19 complete raw reports are retained as gzip/base64 in [partial-wrap-reports](partial-wrap-reports/), with original raw sizes and hashes.

RF1000 hotend-only case stopped at the strict USART model's EmptyCompletionStore, UDR write at cycle 2294720, byte 10; this is a model ambiguity at empty TX frame completion, not a demonstrated production failure. Preserve failed job 145757846932. Use the existing Task0032 UsartTx.tied_store adapter for both exact outcomes, keeping all other ties rejected, no modification to the shared model or production code.

## Targeted reservation wrap completed

Use actual no-wrap per-channel reserve/retire midpoint of prior partial PWM trace, rounded to the closest timer quantum. Across every fitted channel (2/3/3/2), require wrap strictly between that channel's second actual reserve and retire, actual ReservationPrevious bit before consume and cleared after, actual distinct grants and all prior health assertions. This is a new connected handshake witness, not a claim about all relative timer phases. Also resolve both original RF1000 TX tie outcomes. All 12 follow-up replays passed; details below.

### Follow-up exact-image results

[CI 47547505446](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47547505446), archive commit f492a278e88f86a169925f35de92f86c35d1df12. All four jobs green, ten per-channel wrap witnesses and both modeled RF1000 TX tie outcomes. Actual linked execution on #1950 / 69cfd090, conditional healthy warm dense panel ZOS, all heaters partial except single-hotend TX tie case, full RX ring. In each targeted wrap witness actual T3 wrap occurs strictly between second reserve and retire, actual TOV3 cleared before consume, ReservationPrevious bit 64 set before retirement and cleared on consume, two distinct positive grants per selected channel and two progress renewals. RF2000 channel 2 also preserves the newly published sample's fresh bit (111 -> 39), other targeted cases retire the reserved previous-epoch sample (125 -> 37). Actual age uses the reserved stamp modulo 65536, not a newer global sample. No enabled T3/T5 compare expiry, no TX blocking failure or RX loss; exact residual FIFO. Both RF1000 TX orders use the exact observed cycle/value, retain strict rejection of all other MMIO ties and match thermal endpoint timings. This closes the original finite 20-case partial-power matrix and adds ten targeted channel cases; 31 successful raw reports including both tie-order traces. These are finite modeled witnesses, not a universal proof of timer phase, thermal tuning or hardware behavior.

| Board | Partial PWM first-series max reserve clocks | Max age (Timer3 ticks) including follow-up | Targeted channels |
|---|---:|---:|---:|
| RF1000 | 760336 | 1155 | 0,1 |
| RF2000 | 854757 | 2606 | 0,1,2 |
| RF2000v2 | 851032 | 2591 | 0,1,2 |
| RF2000-X44 | 761071 | 1733 | 0,1 |

Global largest reserve endpoint remains 854757 cycles (53.4223125ms), conditional #1949/#1950 budget 1019525, observed difference 164768 cycles (10.298ms). Maximum observed reserved age 2606 ticks, 41.696ms. Full raw reports preserved in [reservation-wrap-reports](reservation-wrap-reports/) with gzip/base64, original byte counts and hashes; manifest links exact executed commit and jobs.

## Resume

Latest observed main 52a7fe0366c1f42452274caff6aae19ecb1bd30c, Repetier subtree 10aeb310bf944fa61bea745984499ef5890b650a. Production remains identical; #1951 test-only Task0032 chronology follow-up does not invalidate these #1950 witnesses. Do not assert exact #1951 binary identity before comparing the qualified artifact. Task0032 owns its UART/ADC wrap diagnosis. Continue the general stationary outer-foreground budget and moving-to-stationary chronology rather than repeating these finite partial PWM and powered wrap cases. All-off wrap, fault behavior and arbitrary phase proof remain distinct; no production modification, hardware experiment, or release authorization. releaseProof=false.

## Conditional current joint budget

Locally executed [joint-reserve-budget-1950.tar.xz](joint-reserve-budget-1950.tar.xz) (3824 bytes, SHA256 e5a047d0aadd6a450e2cc92ad30221126da9357b4a26e41a01b5430e504f4d89). Contains exact analysis script SHA256 5f290562e968ac4e0da8e749cb55497966046e02677eae35014a6aa027889df4 and report SHA256 676467b39dadc919657727f6054444e7f39a18bd1726ae08f883903f8ba45c6c. Inputs #1949/#1950 ZIPs and archived stationary report. It checks executable-image identity, IRQ/transport costs and actual prior stationary proof identity, then derives a conservative additive finite-window requirement. Inherits numeric 282624 own-cycle fit bound and clean healthy stationary assumptions; no general entry/host admission proof. Charges T1/PWM/OVF visible spacings 2999/4032/16320, +3 carry-in per vector, phase-grouped PWM event costs and exact UART counts including separate empty interrupts. Fit alone: no foreground TX publication or parser, RX<=129, TX<=64, empty<=2. One ordinary receive visit before reserve permits RX<=256 in continuously healthy transport. The following TX/empty counts are explicit scenarios, not proved outer-path caps.

| Board | Fit-only wall upper | Other own/non-IRQ wait allowance with TX128/empty129 | TX256/empty257 | TX1280/empty1281 | Full TX wire |
|---|---:|---:|---:|---:|---:|
| RF1000 | 496627 | 471250 | 451538 | 293842 | 176032 |
| RF2000 | 502022 | 289969 | 270257 | 112561 | 63743 |
| RF2000v2 | 502022 | 289969 | 270257 | 112561 | 63743 |
| X44 | 500695 | 379592 | 359880 | 202184 | 117946 |

All in CPU clocks. At RF2000/v2, fit-only response 31.376375ms under these premises. Short TX profile leaves 18.1230625ms of permissible other own-work plus non-IRQ wait, **not an established margin**; large synchronous report sensitivity leaves only 7.0350625ms. Current M360 finite witnesses remain successful, so the coarse sufficient ledger not closing a whole report is not a counterexample. Need prove actual dispatch/preview/thermal path costs and non-IRQ TX waiting/overlap, or coordinate a minimal temperature-service checkpoint with Task0032 if needed; do not extend safety deadlines. No production modification; releaseProof=false.
