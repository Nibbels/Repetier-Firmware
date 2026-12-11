# Task0032 — unread emergency-marker prefix candidate

## Decision and current gate — 2026-12-11

**Question:** can a single foreground-owned byte remove repeated raw emergency-marker checks while preserving every existing service opportunity, full wire classification and the final physical-loss fence? Acceptance requires the normal exact-push canonical/native/CMake/pair/supplemental gates, fresh image identities and resources, unchanged emergency behavior, the original eight G1 cases and the declared RF1000 full-queue case. Compare actual own CPU work and credited wire-to-last-ACK times; report motion-limited and scheduling feedback separately. No linked net saving, sustained 20 kB/s or release claim is made before those runs.

Qualified image baseline: [`fdabd0de`](Task0032-main-2762.md), including CU056/CU069. Observer repair: [14d6849c](https://github.com/Nibbels/Repetier-Firmware/commit/14d6849c4ad6ef779419fb461c9b21f47b426416). Prefix candidate: [d42afc3d](https://github.com/Nibbels/Repetier-Firmware/commit/d42afc3d4cba025e46d8661d8b5b6308d3271eb4). These are separate source changes in the next exact integration push; local host passes do not replace that push qualification. CU067 is not included and remains with its worker. Exact final integration push is `7bc4f990c7d71b13a95e006aab141c9e466ef106`, tree `a7f04d84a97ff43bf9c30226e2b2184ecb2b3bcf`; a guarded first update rejected a concurrent CU067 coordination change, which was preserved through a true merge before the successful push. [Canonical #2768](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48673009421) and [Native #1204](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48673009443) are running. [Supplemental #1724](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48673009481) is SUCCESS and both actual ZIPs plus 14 source hashes were checked. Final source/image/timing and nine-case candidate comparison remain pending.

## Production invariant

The count describes only the first N **currently unread** RX bytes beginning at the actual tail. Every one of those bytes has already been inspected and contains none of M, m or byte 112. Initially N is zero. Each actual canonical read decrements nonzero N immediately, before either binary-synchronization continue. `discardUnadmittedFrame()` clears N before replay can replace the RX tail. The sole foreground consumer owns this state; the RX ISR only appends without overwriting unread bytes. Nominal new state is one byte; actual linked SRAM and Flash remain to be measured.

A retained partial canonical frame still bypasses the raw shortcut. The scan stops at the first marker; finding one still invokes `pendingEmergency()` on the **entire** original snapshot. A semantic false result is never cached as marker-free. `previewedHead`, its admission sentinel, all main/periodic service calls, ACK publication, replay policy and the final atomic loss/reset admission remain unchanged. No ISR or masking change, alternate parser or shipping selector is introduced.

## Why this candidate

On the existing RF1000 #2736 reference traces, 17901 of 19238 raw X scan loads and 11956 of 13730 XE loads revisit already-proven byte identities. Absolute byte identities, rather than reused ring indices, bind the shadow proof. Actual consecutive raw probes cost 19 own foreground clocks after IRQ subtraction; terminal paths cost 16/17/20. The repeated block is 340199 / 227193 clocks, 7.4344% / 3.3729% of the respective complete ACK windows. These are gross fixed-trace costs before counter bookkeeping or changed execution phases, not the measured saving of this candidate. Both traces lack discard; recovery coverage comes from the separate actual-source tests.

The linked loop already performs one payload LD per raw probe despite the twice-written C++ index expression; a local byte variable alone therefore does not remove another load. Read tracking is required 1344 / 1728 times in those streams. The full semantic preview is retained even when ordinary float/checksum bytes contain markers. The independent fixed-trace diagnostic rejects missing decrement through an invalid absolute byte identity; its source/result SHA256 are `05844eec8cf76394c727d59d3dd3f39f223b2e53bf2fda479c005541d925a293` / `8049cbc0f0935ca5cfc8318aa352381e3f5ebe031e5bc2eca2668395c415767b`.

## Maintained behavior and source checks

The normal serial/UART driver retains its complete former suite and adds eight actual-source cases: preview-only partial emergency, consume/refill, full ring ABA, discard/resend/Healthy recovery, append after snapshot, late physical loss, empty/full-FIFO no-read and an invalid preceding frame. Their assertions observe reset/admission/transport behavior and never read the cache count. Exactly four separately compiled faulty receivers produce six intended behavioral rejections: absent decrement (two cases), absent discard reset, semantic-false caching, suffix-only classification (hostile-prefix and binary-mode contexts). The final binary-mode rejection is bound to the complete catch assertion, distinct from the later negative end assertion.

All eight positives also pass with the original fdabd receiver and the **current** headers/fixtures in a single private baseline build; 26 actual compiler dependencies were hashed. This closes the earlier prototype's three changed dependency inputs. Baseline result SHA256 `f07a284d8e913c45afccd71a775d6df929870f2b970a0c8c527b1cbe731a7a24`. The full maintained serial/UART suite and six faulty-receiver rejections pass on the candidate. After tightening the last assertion identity, exactly that suffix-only mutant was separately rebuilt and rejected at the full intended catch assertion, SIGABRT -6; result SHA256 `407006a5104d41f57393b8112ead6b0d40caaf3c9e0b79963129fa529827e872`.

The ACK source guard now binds 21 spans: 13 old spans unchanged, three updated and five added. The declaration is included, as are discard-before-replay, the unchanged physical RX consumer, bulk discard, append-only RX ISR and HAL delegate. Eleven targeted mutations must hit their exact file **and** span; merely failing an earlier unrelated check does not count. Old EOF/field/queue/post-Stop controls remain. No historical image fingerprint or numeric bound is repinned to imply timing reuse.

## Passive observer correction and baseline execution

The independent manifest still determines Published versus NoMotion. The full-queue observer proves each nested standby quartet from the actual linked instruction block, actual sampled millis, strict wait/periodic/features/owner/clock nesting and positive matching queue counts. All raw stores remain. NoMotion has zero direct stores; Published has exactly one ordered direct quartet. Function-entry backedges reuse the same actual return-stack frame; recursion and new calls after return remain separately counted. The new tests cover six ownership positives, 31 partition mutations, eight linked-layout mutations, unknown live writer rejection and call-frame/lifecycle controls. No modeled CPU/IRQ state is written by these helpers.

The corrected maintained observer passes **all nine baseline cases** on the actual retained fdabd images. For the original eight, input bytes, host credit, final dispatch time, both credited rates, RX/TX evidence, IRQ spans/vector counts, E accounting, end time and all armed periods are exactly equal to the already accepted original-observer reports. Extra passive call/store metadata does not change execution.

| Baseline case | ACK rate, B/s | Result SHA256 |
| --- | ---: | --- |
| RF1000 / slow | 2852.897474 | `1b886d5749599e7b4dee9b4022feb17516902c021842c682c84c51e29c942064` |
| RF1000 / x | 4696.935809 | `3a1ee47b5dd333fbbce3c11689570098546639f86ae9ebed62dae12715707d81` |
| RF2000 / x | 4569.252737 | `882bce27ff7517d7e643bfa2f060f7d0e6b683890f263b05423171d1a0cffb19` |
| RF2000-X44 / x | 4582.463893 | `a97a45efb7d8791eb9251d825aa9880f2ae9bbd1d8e30224574ff45db9dd02ff` |
| RF2000v2 / x | 4566.147992 | `0b948af9bc1786ca68d2d28b4a01b5b2bfc59e17bb0057b1518012688a04d3d8` |
| RF1000 / xe | 4103.304490 | `8a70feac63d9ff6d0bcb95551537be793ceb66c2ace89f529ff39fd1ca5b1a88` |
| RF2000 / xe | 3994.636830 | `347a76a9188e89ba2978ecad16cd659fc333f222403f18f545dc16b3a3f8d13c` |
| RF2000-X44 / xe | 4023.470243 | `5199c4a739c4dc41fba373abf38f604b604d5e855514d731eab408b4576fb636` |
| RF2000v2 / xe | 4884.557111 | `9270e7071a272f43c5608c1c1870e003a5a18adddd704af99f598517201cca86` |

The full-queue case uses the same 96 X frames and 127-byte host credit, with three declared 144-slot prepared segments at maximum 1000, endpoint rates 0/1000/1000/0; finish 820 ms, hard scope 890 ms and eight thermal completions. These parameters preceded the failing and repaired executions. Current Main reaches count 24, accepts and executes all 96 commands, commits 24 real publications plus 72 NoMotion, emits exactly 456 signed X steps including the prefix and completely drains the queues and transport. Its three actual blocked waits take 981944/2282951/281730 clocks; count-24 occupancy is 3570071 clocks. The complete finite run ends at 13428983 clocks. This is a queue-capacity regression witness, not a stationarity or global-throughput proof.

| Observer source | SHA256 |
| --- | --- |
| g1_stream_linked.py | `6de41a0df35184bc0cac4d71baeed9c54e3bd18f859d9c55265fc84641ae9ec1` |
| g1_manifest.py | `db56b5c4c1518cd0d10f9c8a38c8c43174e174e9a6fdeea3028f6eba0101c5ed` |
| g1_queue_witness.py | `db37d22c421f4a9802e349bf893e42b635b619c5e4d907783e14e9a9b14a8ab7` |
| g1_helper_profile.py | `6804f25a93ad5a105c9eb6b558c0f67868366fab5c8e72f8b82119006fc0afdb` |
| g1_activity_witness.py | `4d1eb9ddf48762d9d77230cc3faedc54c38a79f1fd24897d3738b544c45ba440` |
| foreground_fixture.py | `e4cb50ff988b2b50eac939e946036382e8e74695dd97ff108ca3a6f5a3920020` |

The six source digests are checked before and after each run. Full original failure and context, independent CU056 prototype and limits are described in [G1 stream](Task0032-g1-stream.md#full-queue-extension-observer-repairs-in-progress); they are not overwritten by the newly passing Main execution. Exact new-generation heterogeneous periods, global E debt/lag and minimum grouping, positive-heater/joint timing, numerical domain, external-host and final hardware/release obligations remain open.
