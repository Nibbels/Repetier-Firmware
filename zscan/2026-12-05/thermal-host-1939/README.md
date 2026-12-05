# Exact #1939 host and thermal endpoint replay

Source f92f669bb8194ec1ef8c6edde355e3cec989eee9, Repetier subtree 2028146ad51ed09c168a3e4a4c394c0505256ef7, canonical artifact 15935388228 SHA256 2e02bd5350b560e31efb1cb41bbc6c2f491f5ed4f41b0f22dd36e43be7d4e0e8. RF2000v2 exact ELF SHA256 eb6c5e217f6aa7957045389d744283a6c1ba9c000607de3758d1e75915031d3b. No firmware change; Task0032 owns integration. ReleaseProof=false.

## Completed initial cases

Exact archive-only push [99e9ae4e](https://github.com/Nibbels/Repetier-Firmware/commit/99e9ae4e3ff6f1106b08fe6892b79fd31d8381fa) [CI 47536767888](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47536767888): 4/4 successful. [Complete raw reports](initial-reports.tar.xz) (3248 bytes SHA256 1fcf2db02862985690b34e9180797db9681c3587097e5f27f1153f1e22cdae4d), downloaded and individual raw JSON SHA256 checked against job log. Exact executed script and workflow are in 99e9ae4e. Actual 9-point source replay capture, conditional warmed state with stationary Timer1, active bed only, prior DMS conversion and two settled samples as declared prehistory. Two genuine positive grants, two distinct sample reservations and consumptions, two progress grants, actual RX/TX, no coalesced COMPB or OVF in fixture. No arbitrary phase/host/operand or moving-path proof.

| Case | Heater grant interval | Progress interval | Second tick to reserve | Reserve to retire | Tick to progress |
|---|---:|---:|---:|---:|---:|
| panel HBS M360 | 2287924 | 2287375 | 710491 | 13709 | 724867 |
| panel ZOS M360 | 2304933 | 2305280 | 727994 | 13020 | 742577 |
| host ZOS M360 | 1623116 | 1623116 | 43998 | 12124 | 56789 |
| panel ZOS M117 | 1619244 | 1618695 | 43201 | 12124 | 55992 |

Clocks at 16MHz. Observed endpoints fit the sufficient #1939 stationary budget: reserve <=1019528, consume <=878473 and progress <=1597183 cycles (store endpoints, not clock snapshot redefinition). Second tick originated at 2158653; after first fit for HBS and host ZOS, during final tail for ZOS. M360 dispatch takes 685681/686401 cycles in panel paths; host ZOS retains one queued command, does not execute it. M117 activates one actual LCD row; in the three M360 cases no row was rendered during the measured window. Do not claim a display-inclusive worst-case proof from these cases. No RX loss; 5/21 bytes received. This confirms finite reachability of added report latency, not a deadline failure.

Individual JSON report hash/artifact:
- panel-zos-m117: 25b68d0a38aef3063bd2651180308983c8b696489698f970e5215479865d5a8f / 15940095736
- host-zos-m360: b9ec6f8dd8a927bc3169ae4c55b1ddc22c0c9f9c8e28c3c7ab6a5b3a285616ec / 15940085395
- panel-hbs-m360: b2af727aca809f79d2d460b7d70c2a91242821f17cd34f8b82c08515e593abe2 / 15939855719
- panel-zos-m360: 592cafc142cd5a413fafc57fab8731c1d52693f3f8faa1f838aa279c92b4d25a / 15939796658

## Completed fit-phase/capacity stress

Exact push [29914416](https://github.com/Nibbels/Repetier-Firmware/commit/299144168a5267e03318e794fe7b0e4e4456b7f0), [CI 47537647584](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47537647584), 5/5 successful. All five second temperature tick originating equalities fall **inside** the first linked fit. Every case renders one actual LCD row within the warm replay, with a naturally due display age. Three conditional interpolated 24-point traces retain all original 9 points and clearance endpoints; actual last DMS sample still executes; no mechanical acquisition claim for the interpolated points. Full raw reports compressed by the successful job, reconstructed from contiguous REPORT64 log chunks and retained in phase-reports; raw sizes and hashes in manifest.

| Case | Fit elapsed | Heater grant interval | Progress interval | Second tick to reserve | Reserve to retire | Tick to progress |
|---|---:|---:|---:|---:|---:|---:|
| panel HBS, 9pt | 41141 | 2331364 | 2331364 | 755510 | 13645 | 769822 |
| panel ZOS, 9pt | 41141 | 2334599 | 2334564 | 756681 | 13039 | 771283 |
| panel HBS, 24pt | 102139 | 2347979 | 2347430 | 770130 | 14125 | 784922 |
| panel ZOS, 24pt | 102139 | 2365480 | 2365480 | 788506 | 13055 | 802777 |
| host ZOS, 24pt | 102139 | 1661996 | 1661996 | 83012 | 11990 | 95669 |

Clocks at 16MHz. Maximum measured fit duration 6.3836875 ms; worst observed reserve lateness 49.281625 ms, 231022 clocks (14.438875ms) below the sufficient stationary deadline. Longest measured grant-to-grant 147.8425ms. Every test genuinely consumes a newly reserved bed ticket and renews Timer3/5; no RX loss or coalesced COMPB/OVF in these fixtures. No global proof from these finite observations, no full-rate or all-heater claim, no proven mechanical prehistory. M360 costs an actual connected ~43ms dispatch; it remains a significant part of the unclosed upper-bound analysis. Host-started scan retains the one pending M360 command in both traces.

## Remaining work

Uniform foreground envelope (including IRQ arrival admission, actual supported host credit, parser/preview, bounded command dispatch, all powered heater combinations and display/DMS), moving-to-idle Timer0 chronology and connected replay with additional arrival and powered-heater combinations. Preserve current production and display ownership; no premature production patch based only on independent upper-bound addition. If a necessary upper bound does not close, coordinate minimal thermal checkpoint placement with Task0032. All reports remain conditional warm diagnostics; releaseProof=false.

Prior [thermal contract](../thermal-service-f92f669b/README.md), [fit domain](../fit-domain-bound-s3151/README.md), [isolated M360](../m360-linked-1939-takeover/README.md).

## Completed four-image connected replay

Exact push [e6908802](https://github.com/Nibbels/Repetier-Firmware/commit/e6908802e72fe72eeb3f268f0a9bb34225b50f3b), [CI 47538239477](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47538239477): 6/6 successful. Four panel ZOS and RF1000/X44 HBS cases, dense conditional 24-point fit, M360, actual temperature tick during first fit and actual LCD row. Board-specific linked PWM/ADC mapping and LCD pins. Two actual fresh bed tickets consumed, two positive heater and progress grants, no RX loss or COMPB/OVF coalescing. Corrected inherited fixture heaterBatchStart seed to uint16_t (rather than low byte only); RF2000v2 fit duration unchanged, worst reserve endpoint moves by 48 clocks. No production modification.

| Board/owner | Fit elapsed | Heater grant interval | Progress interval | Second tick to reserve | Reserve to retire | Tick to progress |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 ZOS | 103013 | 2271571 | 2270811 | 677524 | 12161 | 690347 |
| RF2000 ZOS | 102214 | 2348836 | 2348836 | 767694 | 14104 | 782465 |
| RF2000v2 ZOS | 102139 | 2366059 | 2365510 | 788554 | 13678 | 802899 |
| X44 ZOS | 102339 | 2274075 | 2274223 | 680145 | 14613 | 695755 |
| RF1000 HBS | 102464 | 2288768 | 2288008 | 694931 | 12150 | 707743 |
| X44 HBS | 102364 | 2289990 | 2290212 | 696357 | 14515 | 712492 |

At 16MHz worst observed reserve 49.284625ms, remaining sufficient RF2000v2 stationary reserve budget 14.435875ms; largest observed grant interval 147.8786875ms. Four board reserve endpoints below their respective sufficient stationary bounds (1306776 / 1019528 / 1019528 / 1167343 cycles in RF1000/RF2000/RF2000v2/X44 order). Do not equate finite observations to arbitrary-host or release qualification. Full [report manifest](four-board-reports/manifest.json) and gzip JSON reports reconstructed from CI log chunks.

## Conditional UART credit conservation

Separate local executable model [host_credit.py](host_credit.py), [report](host-credit.json.xz), 44 exhaustive small-capacity cases, 78242 states and two premise-breaking negative controls. Raw JSON SHA256 c0bc3718923d61ede85f1ba67022aa49882fd3d9fb69b77fdd9486acd613ff39; script SHA256 e10a28aa32e3f91c4a89aeb47abe00e460c785901632c51eed7bcb608149d403. This is a mathematical relaxation, not evidence that a specific host driver enforces the premises.

For cumulative wire bytes sent S, UDR reads R, foreground bytes consumed C, and bytes credited to sender A, require A<=C<=R<=S and S-A<=127, including every in-flight/bridge byte. Then R-C<=127 and on any window R1-R0<=127+C1-C0. Hardware receive overrun needs a separate bound. Healthy readFrame has one 127-byte budget, and a readFromSerial visit calls it once. Emergency preview is nonconsuming; ordinary complete-frame ACK credit only returns after consumption. Fit-only: at most 129 RX ISR invocations with two boundary overlaps. Fit through reservation with at most one ordinary receive visit and no nested parser: at most 256. At the #1939 RF2000/v2 1019528-clock stationary reserve deadline and 87-clock RX IRQ own-cost (task0032/uart-wire-bound.json), full-wire count floor(W/640)+4=1597 versus conditional 256 gives 116667 fewer own cycles charged. Not an elapsed slack or release claim. Do not apply to malformed frames/resends/duplicate ACKs, host exceeding byte credit, or unknown host buffering policy; those and actual receive-visit chronology still need qualification.

Next: validate actual healthy sender credit/admission for supported Repetier protocol and exact combined dense trace with full legal RX burst; prove all relevant parser/IRQ/foreground paths rather than extrapolate the 15 finite warm runs. Then all powered-heater combinations and moving-to-idle chronology. No production modification; releaseProof=false.

## Full-credit burst replay setup

Six RF2000v2 dense fit witnesses: all three scan owners with 127 unnumbered ordinary ASCII bytes (M360, M105 diagnostics and blanks) and 120 bytes in twelve complete checksummed numbered Binary V2 frames (M360 then M105). No credit refill. Entire offered burst must be in the actual RX ring before first fit returns. Require zero DOR/transport loss, exact first-frame consumption, unchanged residual FIFO bytes at actual main head after the second thermal grant. Check exact ticket stamp continuity and observed age at retirement, periodic and reserve endpoint limits. This is a finite warm test and not proof of actual Repetier-Host configuration or arbitrary sender behavior. Results below; preserve first attempt and corrected observer.

### First burst attempt: observer correction

[CI 47539835251](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47539835251), exact commit 45aa29c8bf337bef9a097572c8e565d0bc71204e, panel-ZOS ASCII job 145735376426 failed at new observer assertion (not a production failure). Reserved stamp 15467 at clock 3008901, current published stamp 17515 at retire clock 3022200, reserved age 2588 Timer3 ticks. Old state 15, new state 7. Pinned HAL.cpp publishHeaterSample preserves busy/reserved and clears match on new healthy publication; HeaterSample::read captures stamp_ under lock, consume uses stamp_ and only clears SampleFresh if SampleMatch remains set. Thus the original observer equality between current global stamp at retire and old reserved stamp was invalid. Correct observer requires actual intervening publication if stamps differ, preserved fresh bit for the new batch, correct cleared reservation bits, and age of reserved stamp. No weakening of loss, grant, deadline, FIFO or ticket-age assertions. Rerun all six cases on unchanged production.

### Full-credit burst results

Exact push [cff7c0bd](https://github.com/Nibbels/Repetier-Firmware/commit/cff7c0bdb33d6beab7557cc527989f786802bf1a), [CI 47540051673](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47540051673): 6/6 green on #1939 RF2000v2. Actual 24-point conditional fit, real temperature tick during it, one LCD row, two positive bed grants and watchdog progress renewals. All 127 ASCII bytes or 120 numbered/checksummed Binary V2 bytes enter the actual ring before first fit returns. No RX hardware drop or firmware loss, no compare/overflow coalescence. Actual ordinary parser consumes only the first 5 or 10 bytes before the next reservation; exact residual 122/110 bytes match input suffix. Host-started scan retains one queued command; panel owners execute M360. No sender credit refill, no arbitrary stream/phase/liveness claim.

| Owner / protocol | Fit elapsed | Heater grant interval | Progress interval | Second tick to reserve | Reserve to retire | Tick to progress | Reserved age ticks |
|---|---:|---:|---:|---:|---:|---:|---:|
| panel HBS ASCII | 116031 | 2409675 | 2409675 | 833007 | 13036 | 847259 | 2520 |
| panel ZOS ASCII | 116644 | 2427374 | 2426825 | 850248 | 13299 | 864214 | 2588 |
| host ZOS ASCII | 116031 | 1724874 | 1724325 | 145972 | 12000 | 158639 | 1880 |
| panel HBS Binary V2 | 115450 | 2362191 | 2362573 | 785430 | 13129 | 800157 | 2334 |
| panel ZOS Binary V2 | 115122 | 2380119 | 2380119 | 802787 | 13505 | 817508 | 2403 |
| host ZOS Binary V2 | 114901 | 1677626 | 1678008 | 99122 | 11602 | 112322 | 1695 |

All clocks at 16MHz; age Timer3 quanta = 256 clocks. Maximum observed reservation lateness 850248 cycles (53.1405ms), observed difference 169280 cycles (10.58ms) below the sufficient 1019528-clock stationary deadline. Longest measured grant-to-grant 151.710875ms. All new endpoint assertions passed, including age of the **reserved** batch. In ASCII panel ZOS, the newer valid publication at 3015058 (stamp 17515) occurs after reserve of stamp 15467 at 3008901 and before retire at 3022200. Retire preserves the fresh bit for the new batch, clears reservation/match bits, and consumes the old stamp at age 2588, then grants. This is a useful exact-image witness for the two-generation handshake. No production modification; test correction only. Full [raw report manifest](burst-reports/manifest.json) and compressed reports reconstructed from CI log chunks.

### Stronger conditional RX count without assuming the sender's credit

For the specific healthy, uninterrupted, non-resync window, the firmware itself gives the same conservation bound: pinned UsbSerial.cpp receiveInterrupt reads UDR once and either publishes one ring byte or sets a sticky transport loss (existing loss, USART error, or full ring). In the continuously healthy window there is no discard or ring reset (UsbSerial::begin cold only, tryWriteResendSpan explicitly enters resync). Let P be head publications, C tail consumptions, q occupancy. q_end-q_start=P-C, 0<=q<=127. Hence P<=127+C, even if the host offers unlimited bytes. Count at most two non-nested RX ISR invocations overlapping the endpoints in addition to complete publications; <=129 for no parser, <=256 with one 127-byte readFrame budget. The prior sender-credit premise is sufficient to avoid software ring overflow but **not necessary for the conditional healthy demand bound**. This does not guarantee that an arbitrary sender stays healthy; error/resync paths, including continuous discarded RX bytes, require their own full-wire demand and fail-off reasoning. The number of receive visits between tick and reservation must still be established by the actual path (this six-case M360/host-deferral witness confirms one visit only for the finite selected states). This refinement separates conditional normal-path liveness from loss-free host admission and fault response.

## Resume

21 successful connected cases across four runs (4+5+6+6). Prior partially archived numerical proof remains as recorded. Next generalize the exact-image warm fixture to additional powered heater combinations and review transition/foreground worst-case contracts; no unconditional proof, hardware or release authorization. No need to rerun the six burst cases on unchanged inputs.


## Completed multiple powered channels

Exact push [ed1663a7](https://github.com/Nibbels/Repetier-Firmware/commit/ed1663a73c1896798e9289a507442c489255e8a4), [CI 47540721662](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47540721662): all four jobs green, all 20 nonempty subsets of fitted heaters, 3/7/7/3 in board order. Exact #1939 images, 24-point conditional panel ZOS, full 127-byte diagnostic burst, M360, actual temperature tick inside first fit, one LCD row. Every selected heater remains at positive PWM demand 255 in the tested warm state; no inactive heater armed. For each selected channel two actual distinct ticket reservations/retirements and positive Timer3 grants, all grants before each actual Timer5 progress/WDR. No overflow/compare coalescing, physical USART drop, software transport loss or deadline expiry. Exact residual FIFO 122 bytes at stop. These are maximum-demand **heater-set** fixtures, not a proof over fractional PWM, PID state, arbitrary temperatures or phase, and not hardware testing. All-off clock wrap remains a separate case.

| Board | Masks tested | Maximum second tick to reserve (clocks) | Remaining sufficient stationary reserve budget (clocks) | Maximum second reserved age (Timer3 ticks) |
|---|---:|---:|---:|---:|
| RF1000 | 1..3 | 743508 | 563268 | 1087 |
| RF2000 | 1..7 | 854038 | 165490 | 2602 |
| RF2000v2 | 1..7 | 850248 | 169280 | 2588 |
| RF2000-X44 | 1..3 | 760975 | 406368 | 1732 |

Worst observed reservation 53.377375 ms on RF2000, all three powered; 10.343125 ms difference to the sufficient deadline. Largest observed individual grant interval in this series 2427374 cycles (151.710875 ms), on RF2000v2 bed-only. Maximum reserved age 2602*256 cycles (41.632 ms), below the 6250-tick age guard. Do not equate observed differences to proven worst-case slack. No production modification.

Full reports are in [multi-reports](multi-reports/), one board JSON per file, each containing gzip/base64 for the complete original job reports, raw byte counts and SHA256 values. Data reconstructed from contiguous original REPORT64 log chunks. [Manifest](multi-reports/manifest.json) links exact executed commit and jobs. Decoder below verifies bytes and hashes before writing any raw JSON.

## Current restart

41 successful connected replay cases (4 initial + 5 phase/capacity + 6 four-board + 6 burst + 20 multiple powered channels), all exact #1939, not all independent domains. Latest inspected ai-firmware-review 246433aeec2c780fd37ee3fc187f57a4242e62b9 retains Repetier subtree 2028146ad51ed09c168a3e4a4c394c0505256ef7. Task0032 owns production; releaseProof=false. Remaining:
- Uniform finite-window foreground bound (including UART counts, emergency preview, synchronous M360 and other admitted dispatch paths). Conditional healthy RX ring bound no longer requires particular host implementation; fault/resync/physical arrival proofs still separate. M360 advertises actual receive capacity with InputBuffer:127, which does not establish sender behavior.
- PWM partial duty and clock-wrap cases, fault/abort behavior where relevant; 20 current masks are maximum duty fixtures.
- Moving-to-stationary Timer0 chronology and combined scheduling proof; rebind after any changed production image. No hardware experiments or release authorization.

The previously recorded test observer correction is essential: a newer valid ADC publication is distinct from the captured old reservation and must retain its fresh bit when the old reservation is consumed. The prior 16-bit seed correction concerns only the simulation fixture. Preserve prior reports.
