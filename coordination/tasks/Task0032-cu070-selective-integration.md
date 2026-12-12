# Task0032 — selective CU070 progress, 12 December 2026

## Current checkpoint

**Accepted development checkpoint:** exact Main [7b7110fd4ab08449385cd429d1f0bc191e2d6585](https://github.com/Nibbels/Repetier-Firmware/commit/7b7110fd4ab08449385cd429d1f0bc191e2d6585), tree `9351d76af6762dc4dbbd8623c68a5097e06197ca`. All three exact push workflows passed on Attempt 1. Both final original archives, source/image bindings, Native/CMake comparison, four new heterogeneous X captures and one complete RF2000v2 XE capture have been checked. The selected scope below is complete; general Task0032, physical and release obligations remain open.

Integrated by the sole Task0032/0039 owner following the request to bring in individual ready CU070 cleanups/commits while the broader planner project continues. The preceding qualified firmware is `5ce2dcd4bb47d3b40bd28add8c94e05725445b3d`; the documentation-only parent is `9f3c5423ca211d2cc5f78f8028928042228e3cdd`. This acceptance documentation is a Markdown-only successor, not another exact-SHA firmware build.

## Selected source and scope

| Source | Disposition |
| --- | --- |
| CU070 `60232eb5c3197d85974d5314ce7b214894c65c26` / PR260 | Already a Main ancestor; no missing commits to merge. |
| CU070 `85b1cafb1624dc10bb0184b59482cc177ff94013` / PR261 | Already a Main ancestor; no missing commits to merge. |
| TS-03 disposition `6e4dc5ad965cc60a9f0a0766f9ee17316c7dac6e`, implemented in `fd29833a6e9cf1c2168ce16410ca045efc53bc56` | Remove only the redundant `StrainGauge::zeroOffset()` alias and migrate its nine test calls in three existing fixtures. `effectiveZeroOffset()` already returns the same field and remains the one API. The DMS event/runtime changes in that merge are excluded. |
| Task0044 `251ec7194510c10d44b9be3fdd94fefb33d5b437` | Select only MotionPlanner.cpp/.h: snapshot the mutable previous length under a first occupancy guard, compute the pair without blocking the published tail, then recheck occupancy and publish its endpoint under a second guard. The two-file diff against current Task0044 head `fe564f6ec5e4d9ab8485a0d8e36f1644fe5f2fe4` is identical. |

Only three production files change. No GRID/REPEAT, slot layout/capacity, extended braking suffix, executor change, DMS event delivery or Task0043 controller installation is included. The planner part is a functional concurrency change, not a pure cleanup. No Flash/SRAM saving is attributed to the unused inline DMS alias. The larger Task0044 runtime still needs its own complete qualification and intended Task0043 composition.

## Pair-planner review

The foreground is the sole slot producer. `updateLookahead` and the numerical helper do not invoke foreground service callbacks. During their calculation Timer1 can only shorten the published queue; it cannot refill or reuse a slot. The inspected Task0043 head `2a40acc0221a3737e62698d74b36235c8340bffd` adds no writer to the pair planner's immutable geometry fields.

The previous `stepsRemaining` is the mutable multi-byte exception and is copied under the first IRQ mask. The other multi-byte inputs (`fullSpeed`, axis speeds, inverse speed, acceleration and maximum rate) remain unchanged until foreground reuse. Byte changes to the active move cannot authorize a stale result: if the previous tail has entered either reserved position, the second `count >= 3` check fails. The new start is reset to zero and the old tail's exit is not written. If the second count still passes, the same tail is outside the active front and reserved successor.

Timer1 motion-fault latching inhibits output; queue discard is deferred to the foreground. Thermal/transport/Stop/DMS queue discard is likewise foreground-only. PWM panel fast action affects the separate direct owner. Reset does not return to the interrupted planner. No callback or asynchronous queue refill invalidating the count argument was found in the reviewed composition.

The existing executor still requires an actual published suitable successor before using a positive exit. A successful planner commit followed by delayed successor publication therefore retains the existing stop-only fallback. Numerical jerk/braking formulas and the queue's 24 physical slots are unchanged.

## Regression and linked evidence

Existing DMS regressions on the new sources: `pause-sense-offset.py`, `task0043-cmp-homeaxis.py` and `task0043-epoch-reopen.py` PASS. Homing failure/zero values, reading counts, pressure and independent expected offset checks remain; redundant checks of the identical alias are removed.

The actual-source pair oracle passes 20,000 pairs, including 14,306 positive joins and 5,714 primary-axis swaps. Its independent numerical reference is unchanged. The existing wrap/barrier coverage is supplemented by 192 retirement interleavings: all 24 ring positions, interruption after the first snapshot or during actual pair arithmetic, and counts 3→2, 4→3, 3→1 and 3→0. Active/retired cases also alter direction and remaining steps. Source-level monitors require both protected count reads and publication only after the second admission. Three compiled negative controls reject a missing second count, missing second mask and missing discarded-entry reset.

The bound G1 observation now uses the explicit `pair-snapshot-commit-v1` schema. It distinguishes the first protected selection from the second protected publication decision and records justified early-return barriers. Both actual endpoint bytes and END_FIXED must share the second continuous IRQ mask; C++ source order alone is insufficient. A current report cannot omit or downgrade its schema: known historical observer hashes require the old MotionPlanner source, while the current observer requires the reviewed new source. Original CPU reads are forwarded exactly once, with extra observations taken only from the emulator's existing state.

Targeted local diagnostics pass: 77 queue ownership/lifecycle and 20 count-gate negative controls, 7,168 heterogeneous slot goldens plus 27 negative cases, timer-commit checks with 35 raw negative cases and two reader-composition controls, 10 pacing/source-schema controls, and the arrival envelope over 160 manifests/40,960 windows with three counterexamples. A separate read-only review found no remaining blocker in the two-guard protocol; it caught a long-gate function-end boundary that is now fixed and negatively tested. Exact-image execution below remains necessary.

Independent consumer review found one additional current source pin in `task0032-refill-arrival.py`. Only its MotionPlanner.cpp hash changes. The conservative arrival lemma already allows any rate in [0, vMax] and nonnegative delay, while geometry, nominal Bresenham/ECMP stores and the energy-period floor remain unchanged. This narrowly justifies that lemma's rebinding; it does not transfer queue phase, actual join admission, profile timing or service bounds. The archived #1436 `planner-linked-window.py` source/topology pins remain untouched. Existing scan-motion-policy (4,665 cases), step-errors, epoch-owners and first-layer-tag (60 streams and boundary cases) replays also pass.

## Exact CI and final archives

| Check | Exact run / job | Result |
| --- | --- | --- |
| Canonical #2823 | [48967620803](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48967620803) / `150610902929` | SUCCESS, Attempt 1: host replays, four AVR/recovery builds, A73, IRQ/CPU inventory and linked motion/transport. |
| Native #1259 | [48967620858](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48967620858) / `150610903297` | SUCCESS, Attempt 1: four Native builds, four CMake comparisons and canonical comparison. |
| Supplemental #1779 | [48967620806](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48967620806) | SUCCESS, Attempt 1: both active jobs; historical dispatch-only jobs remain intentionally skipped. |

Both final ZIPs were actually downloaded and checked against their published digest, byte count and ZIP CRC. Their summaries name exact `7b7110fd…` with no failures. The canonical staged sources match all 197 tracked production C++/header files on every board after removal of only the expected Arduino line directive: 788 comparisons. All 24 canonical and 16 Native image/map manifest hashes, A73 hashes, 204 Native object hashes and four actual CMake reports were checked. CMake HEX/EEP/ELF match Native per board; CMake map files differ and are not claimed identical.

| Final artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Canonical `16615013749` | 80493184 | `5d8e1b12bea3e81bb535f57f945a370551695127a122d30639c9279b1337bde5` |
| Native `16614938612` | 30009333 | `c8b9ce3def59474a841ecaac589d75f7b39921c8ede7de0159f6a09720a96876` |

The unchanged `tools/task0039-compare-builds.py` (SHA-256 `2ced7896daac337e1e7c48954be2092968daf8e05bea0e9f39e1c8ac5ad3d664`) was independently rerun on **both final ZIPs**. Four boards pass with all executable differences resolved, plus all six negative controls. Canonical and Native are not byte-identical: 643/507/512/381 bytes differ in board order. The new result is identical to the archived CI comparison except for replacing its internal pre-upload Native ZIP identity with the actual final Native ZIP. Final-pair report: 8347 bytes, SHA-256 `624481a163e094f2936db30fbf6573a36ffb880d4f927f546e8f2a526ebffe82`.

Supplemental original artifacts were also downloaded and checked: linked-cost artifact `16614246392`, 43436 bytes, SHA-256 `c4c5171a7c8bb1e1f9837b4d803def2d03305de87cd99ad1ce5632df0c80862f`; compare-phase artifact `16613394750`, 10549 bytes, SHA-256 `a9d44a5b6bcb3a7587b0f650afb4d7766ba31c37aa682d11877878412d207f0a`. Their 14 actual tool/source hashes match this checkout. The compare-phase replay covers 3200000 operations, 76836 admitted edges, 991480 deferrals, 336149 coalescence cases and 465151 ambiguous samples without premature admission. The linked-cost sweep is a deliberately isolated historical cost model, not a fresh firmware throughput or P0 proof.

## Actual resources and retained safety limits

All sizes are bytes; changes are against qualified `5ce2dcd4…`.

| Board | Flash | Flash change | Static SRAM | SRAM change | Conditional foreground / IRQ stack | Conditional free |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 240912 | −6 | 4380 | 0 | 1670 / 136 | 2006 |
| RF2000 | 248476 | −4 | 4523 | 0 | 1680 / 137 | 1852 |
| RF2000v2 | 248436 | −4 | 4543 | 0 | 1680 / 137 | 1832 |
| RF2000-X44 | 243544 | −4 | 4389 | 0 | 1679 / 137 | 1987 |

The conditional stack/free diagnostics are unchanged; they are not a closed global stack bound. Recovery entry remains `0x20000`, padding is 256 bytes on all boards and all 36 boot cases per image pass; no direct watchdog recovery transfers. RF1000 padding changed from 258 to 256 bytes while still satisfying the existing gate.

The largest closed foreground-mask diagnostics remain 919/1192/1192/993 cycles; conditional heater responses 924/1197/1197/998 and lease responses 22868/23725/23725/23112 cycles. All masked callees are closed, with zero unresolved or changed-return-I contexts. RX/UDRE own body costs remain 77/80 cycles; these are not complete vector or nested response bounds. The A73 report retains `releaseProof=false`, unresolved P0 composition flags and no full Timer1 invocation WCET. No general timing equality follows from these unchanged diagnostic maxima.

## Fresh actual-image G1 acceptance

All five captures were newly executed from a clean checkout at exact `7b7110fd…`, with the complete original Canonical archive above and explicit `cancel-old-match`. The maintained consumers were then run separately without executing firmware. The seven capture/consumer processes exited successfully; source files remained unchanged during execution. Neither historical captures nor their old admission schema were substituted.

A separate read-only review recomputed the original read/store census: per X board three first and two second count reads with two admitted publications; XE has 36 first and 11 second reads with 11 publications. Across all five captures, all 67 actual reads and 57 tail stores are accounted for. Every successful commit read and its two endpoint bytes plus END_FIXED share the same actual 19-cycle interrupt-disabled interval. The review also checks all gate bytes against the four final ELF text sections, 60 heterogeneous/four XE archive source bindings, 21 full XE source pins and all observer pins. XE includes three unchanged-value high-byte writes and an actual count15→14 retirement during line42; it still admits on the second read. Twenty-four incompatible-pair barriers and one protected prefix tail publish no result. An actual 3→2 admission loss does not occur in these five captures; its separate adversarial host/witness coverage is not presented as a fresh observed execution. These are finite observations, not coverage of every possible runtime interleaving.

### Four heterogeneous X chains

The unchanged declared `x-heterogeneous-64-128-256` case uses three Binary-V2 X+F frames, 54 wire bytes, SHA-256 `2eb1e6f7aaf8a7550b153602edb2267731fedea608b7482ad862da22a95bcab3`. Each new board capture passes 448 logical slots, 447 physical target gaps, both unequal joins, 71 period stores and 377 storeless reuses. The consumer checks 449 Timer1 boundaries, 897 raw counter pairs, 449 queue and 448 correction returns per board. Source/ELF/HEX/timer bindings are to the new images.

All four boards retain minimum inner physical gaps 5711/10006/7462 cycles and minimum excess 459 cycles. The independently required nominal periods remain unchanged. Actual finite phase differences are retained rather than described as a speed improvement:

| Board | Largest excess for 64 / 128 / 256 slots | Join gaps 1→2 / 2→3 | Largest observed guard extension |
| --- | ---: | ---: | ---: |
| RF1000 | 854 / 803 / 1026 | 10009 / 9648 | 279 |
| RF2000 | 923 / 816 / 1098 | 10009 / 9647 | 192 |
| RF2000v2 | 910 / 814 / 1097 | 10009 / 9647 | 192 |
| RF2000-X44 | 908 / 818 / 1102 | 10009 / 9647 | 193 |

The RF1000 observed guard extension is 279 rather than the previous 196 cycles; the larger conservative extension is preserved as an actual changed observation. Each board has one guard intervention, at most 112 cycles from guard read to return and at least 38 cycles of compare headroom. No physical target gap is below its independently required period. These observations do not establish a general deadline bound or authorize subtracting the 459-cycle excess.

### Complete RF2000v2 XE case

The new `xe-quarter-96` capture has 96 dispatched commands and 36 nonzero generations. Its actual occupancy reaches 24, including ring wrap and 12 reused slots. The existing independent period consumer passes all 36 pacing maxima, all 36 nominal consumed periods, all 36 energy and raw Timer1 commit chains, and 11 actual same-vector joins. It checks 47 actual lookahead count reads, 121 Timer1 boundaries and 157 raw counter pairs. All nine report mutation controls are rejected, including missing/downgraded current schema, late publication and missing/partial timer records.

The complete 36-generation consumer uses the fresh same-image `task0032/linked-fastroot98.json` witness from the Canonical archive (SHA-256 `ccf7f581c2129e441c464a471a621f3871f2e69e0fc735d26a5611851cd14f62`), with exact tested commit, ELF and instruction-byte binding. That witness's early archive identity is distinct from the final Canonical ZIP; no archive equality is assumed. The legacy 12-generation projection does not replace complete coverage. This is one RF2000v2 XE case, not a four-board E service, physical E-gap or global deadline proof.

### Capture and consumer identities

| Newly generated result | Bytes | SHA-256 |
| --- | ---: | --- |
| Heterogeneous RF1000 | 23797478 | `e697b38bcd0a23e722dd9cc4915bc680a4254af632a4dd3b5c0c9ef7582e4096` |
| Heterogeneous RF2000 | 23474433 | `a2e2324fa1fa0aee3794e41dd821b38aa6063411c5320fa8b645e0996f07bed8` |
| Heterogeneous RF2000v2 | 23454208 | `cd64d0ce595e04c5bea5157a58585d04c368303da13495aeaee3dd5d709126ab` |
| Heterogeneous RF2000-X44 | 23536349 | `595d8d0e44b6ed62d286ae0617e37200f47180fc23895fa2bbcd4c9d862f5a1e` |
| Complete four-board heterogeneous consumer | 1268654 | `ff90b0342f219f77dc982603d03c94efc32933d5e67be34c8ebe6c149f3c0de4` |
| RF2000v2 XE | 20491780 | `f863634b2a47f2d4c629cdf4b9eafe088f55e0be23328539a24064d952d61e74` |
| Complete XE consumer | 66396 | `b9ceed80009540be31101ad89a57a8afe70b69db727e227b8b8c614c288bdf30` |

Reproduction uses maintained `g1_stream_linked.py` at this commit, the exact final archive, declared cases/board and explicit E ordering; then `g1_heterogeneous_scope.py` for all four X reports and `g1_period_scope.py` for the RF2000v2 XE report with both complete energy/timer requirements, the same-image geometry-root witness and the original timer archive. Observer, independent numerical oracle, consumer and source identities are embedded in the resulting reports. Raw capture payloads are reproducible and remain outside Git.

## Selective reference retention and next ownership

Retain the new Canonical ZIP as the actual two-guard publication reference for subsequent Task0044 composition and linked comparison. Its changed image/source bindings prevent substituting the preceding 5ce archive. Native and Supplemental repetitions and reproducible captures were not copied into the archive without a separate dependency.

Source repository `Nibbels/Repetier-Firmware`, exact source/tested SHA `7b7110fd…`, Canonical run `48967620803`, artifact `16615013749`: 80493184 bytes, SHA-256 `5d8e1b12bea3e81bb535f57f945a370551695127a122d30639c9279b1337bde5`. Durable path: `Repetier-Firmware-Archive/new-evidence/Task0032/main-2823-7b7110fd-artifact-16615013749.zip`.

The serialized private bridge request used the current file lease and unique request identity. [Transfer 48971650807](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48971650807), request commit `fa6bdfb9abb88862dc06acf1fdaee633647f3cd9`, job `150623630355`: SUCCESS, PUT 201, actual upload/readback size and hash equal. The private 749-byte receipt artifact `16615298466` was downloaded, SHA-256 `9421eef4d138576ff229f047ecefb6806a3e6708b397d77e490e60e8134b4d5c` and ZIP CRC checked; `result.json` confirms the exact path/source artifact and `write_readback=PASS`. No CI payload, source snapshot or credential was committed to either Git repository.

Task0043 retains its DMS/controller composition, including the owner's decision to keep Digit CMP installed. Task0044 retains the larger queue/Lookahead design. Task0032 retains general E arrival/service/lag, actual deadlines, sustained throughput, P0/stack and the separately documented transport-loss/output-cut obligation. This selected integration creates no hardware or release authorization.
