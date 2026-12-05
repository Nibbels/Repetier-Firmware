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

Uniform foreground envelope (including IRQ arrival admission, actual supported host credit, parser/preview, bounded command dispatch, all powered heater combinations and display/DMS), moving-to-idle Timer0 chronology and four-image connected replay. Preserve current production and display ownership; no premature production patch based only on independent upper-bound addition. If a necessary upper bound does not close, coordinate minimal thermal checkpoint placement with Task0032. All reports remain conditional warm diagnostics; releaseProof=false.

Prior [thermal contract](../thermal-service-f92f669b/README.md), [fit domain](../fit-domain-bound-s3151/README.md), [isolated M360](../m360-linked-1939-takeover/README.md).

## Active four-image connected replay

Generalize the proven conditional dense fixture to all boards using the actual linked bed PWM and ADC index from DWARF, board-specific OCR3 and GPIO/LCD assignments, same canonical artifact, same sealed-trace stress, ordinary M360. The RF2000v2 rerun also checks a fixture correction: seed heaterBatchStart as its actual uint16_t rather than the inherited low-byte-only assignment. The initial prior warm batch is not evidence for the two real subsequent bed grants; recheck the result rather than assuming byte identity. No production modification. Four panel ZOS cases plus HBS on RF1000/X44 are now proposed for execution; do not claim passed until CI returns.
