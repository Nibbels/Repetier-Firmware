# Task0032 — Task0044 development integration, 12 December 2026

## Previous development integration checkpoint — 12 December 2026

The new exact f602 acceptance, retained reference and active PR267/268 disposition are authoritative in [the 13 December checkpoint](#exact-ui-main-acceptance-and-g1-test-composition--13-december-2026).

Exact Main `64c42da17c0ee4893487846a4f9d5a4b33d03969` is now accepted for its bounded development scope: Canonical [#2842](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785714), Native/CMake/Pair [#1278](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785691), Supplemental [#1798](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785722), all SUCCESS/Attempt1. PR266 head e580a1f8/testmerge ab77093f31a032b7bbc7819ddf53c77b18a0158e passed [#2843](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005253), [#1279](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005258), [#1799](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005296), all SUCCESS/Attempt1. [PR266](https://github.com/Nibbels/Repetier-Firmware/pull/266) is now normally merged/closed on Main `f602147d837869ae81cdd9d4aa1fc15b13d114e1`, parents af0e61ba and e580a1f8. Complete recursive file/mode/blob union verified, all eight intervening excluded Markdown paths preserved, exactly three qualified UI/test changes; resulting firmware tree eb7a3d47370931a9e9ffc13a4f0f727d5b486509, full tree 408f1a00b2a63071d43bb278f74600b8e595b2d6. No other production or test change. New exact Main [Canonical #2844](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49035702437), [Native #1280](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49035702476), [Supplemental #1800](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49035702402) in progress. Do not treat PR measurements as a new Main build or start further functional integration until accepted.

| Original ZIP | Artifact ID | Bytes | SHA-256 |
|---|---:|---:|---|
| 64c Canonical | 16642141393 | 83352628 | e113e9d2faef89122831dcd4abe49fa4aacd9d58f814f7e6ce533596b520300b |
| 64c Native | 16641946963 | 30837716 | a574bc60c47c2a4205ee543ce588c63fb385ddd5dbbcf6bccb276db99e59fdf8 |
| ab77093 Canonical | 16641749154 | 83327429 | 02d85a71951d8f1927da6b810f63a2521cd6abb7eafae5e9e2422591de450347 |
| ab77093 Native | 16641603755 | 30811495 | 1e9c415e2e3c0fa345a8c558814f1bc37dc957adec996d8cc39fd3e61653ae66 |

All four actual original ZIPs independently matched size and SHA-256, CRC of every member, no duplicates. On each pair: summaries bind the exact tested SHA and no failures; reconstruct all four Git Repetier trees from 199 actual staged sources per board (796 checks per pair; strict first #line name, .ino removes only generated Arduino include and appended newline, four non-staged Git entries/modes). 40 image/map/ELF hashes, 204 native object hashes and native input audit hashes/maps, four CMake report image/ELF bindings, A73 artifact-member hashes, 13 linked log identities including actual HeatWait cuts and both 256-B recovery reserves checked per pair. A73 releaseProof is false on both; no claim of global P0 or stack closure.

Fresh independent **final-ZIP byte-pair audit** on both pairs: decoded all Intel HEX records (checksum, EOF, no overlaps, complete address domain); matched actual disassembly bytes and symbol bounds, all 197 far JMP stubs per board and exact multiset of resolved executable targets; compared every constructor pointer and every entry of the 14 same-image A73-proven switch-table ranges, checking equal resolved executable destinations; no unknown changed byte and equal EEPROM images. Differences respectively 702/455/426/467 (64c) and 707/530/671/611 (ab77093). Three additional deliberate mutations per pair (executable byte, stub destination, constructor pointer) rejected. The original hosted full pair executable passed all six negative checks, startup/CRT and provenance tests; its archived report binds exact Canonical digest and the internal Native ZIP before the report was appended. **The additional final-original byte audit is not a local rerun of the full original executable or of its startup/guard derivation**; it consumes the authenticated same-image A73 table ranges and is additional to, not a replacement for, the full hosted gate.

| Board | 64c Flash | PR266 Flash | Saved | PR266 extra Flash beyond both recovery reserves | Static SRAM (both) | Conditional free SRAM 64c -> PR266 |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 246312 | 245710 | 602 | 7986 | 5457 | 886 -> 886 |
| RF2000 | 253646 | 252872 | 774 | 824 | 5600 | 767 -> 766 |
| RF2000v2 | 253606 | 252832 | 774 | 864 | 5620 | 747 -> 746 |
| RF2000-X44 | 248810 | 248202 | 608 | 5494 | 5466 | 869 -> 869 |

## G1 shared-slot witness — current detached continuation

[0b388ec2](https://github.com/Nibbels/Repetier-Firmware/commit/0b388ec2ba080300775cdb683e7354af2ecbb3c2) is the new detached test-only checkpoint atop 58f69cf6; verified remote blob 6da1cfbd64a401750ed3e3d7b84e1bfb190cd936 equals the locally executed witness (SHA256 4157f57e5146cac528c14d50ed229b38575e15c195bde7a38cd01e1b738beec4). The producer uses the shared grid oracle, binds the actual linked repeat guard even when inlined, checks eligibility, four exact masked bytes and unchanged ring metadata, tracks two logical generations per physical slot, both activations and logical retirements, first completion with physical slot retained, second with physical retirement. Previous pair guard path unchanged; grid identity contains both logical generations. No production changes. Not yet merged; independent energy/period consumers, repeat-specific negative controls and four-board coverage still open.

Fresh local RF1000 executions on final original Canonical64c (ELF d838bffcd091e414f579ce0e115721402c5fa6839e29b113ba55ae31a7aed4aa, artifact 16642141393 above). Used its authenticated mesh-live-source.zip and actual staged tree, maintained ELF layout/HEX/disassembly bindings, exact prior observer blobs and patched checked blobs. Old unmodified observer reproduces failure at _old_tail_store (G1 6, slot 3, generation 2). Grid-only 58f passes that first transaction and next rejects real inlined repeat at G1 10 / slot4 / PC0xc094 (guard0xbf34, count4); this is not a production defect. New detached observer completes all three declared RF1000 cases with Exit0 and full physical XYZ and nominal/physical E balance. No new period consumer PASS inferred.

| Case | Host G1 | Logical moving G1 | Physical new slots | Repeats | Grid updates | New X / E steps | Observed ACK-window RX B/s |
|---|---:|---:|---:|---:|---:|---|---:|
| x-quarter-96 | 96 | 24 | 17 | 7 | 20 | 24 / 0 | 5245.66 |
| xe-quarter-96 | 96 | 36 | 26 | 10 | 1 | 24 / 12 | 4835.08 |
| x-heterogeneous-64-128-256 | 3 | 3 | 3 | 0 | 2 | 448 / 0 | 3405.65 |

All also execute the three 144-step declared prefix movements (432 X); final E pending and lead both zero. X/XE max physical occupancy 11/15, heterogeneous 6. These workloads are finite and not a sustained 20k/s admission proof, no full-ring-wrap coverage. Captures' original SHA256 / bytes: x-quarter 3f036cfff2f3ac88710faeb547b796210fe42bbc3a304c11cbc969b0b0df17ef / 15979632; xe-quarter 380843ecf4e60620df117b00a04b463168ad716e3bdc14d102faefd9d6eb7f28 / 20297592; heterogeneous 13231a4cd18fba500af9d0828c0d077d6c68d1032dd3cc821dcd6d866cb3a157 / 23389592. Local observations, reproducible from named source/image; no generated capture payload committed. Preserve old 2/24 reference and consider retention of actual64c Canonical as the selected pre-UI G1 reference through approved external bridge, not bulk archiving.

Previous next-step checkpoint (partially completed below): finish exact f602 qualification; verify logical slot-period/energy semantics, repeat-specific controls, four-board and wrap evidence; then joint service/timing/domain/stack and path quality. CU057 and CU062 remain open.

## Independent four-board heterogeneous grid scope — 13 December 2026

**Completed for this finite distinct-slot case, not the global shared-slot or service proof.** Detached [2e7cae4f](https://github.com/Nibbels/Repetier-Firmware/commit/2e7cae4ffe335bdcac4fca41aa42056bf574055c) atop 0b388ec2 adds the independent energy/period consumer with explicit grid mode and the complete two-guard pair admission retained. All four modified source blobs match the locally executed versions: heterogeneous 208f5bfd44b2402bf85fe8e829e87e4c647f024f; energy cfe2a80742c069840eb3a727983f4e06669072f3; period d6e3c6123bf7b76e608b7fd83aca77f8666d544f; heterogeneous_scope ccad49d39f95a089d704f233528ed5e37bc5933d. [26059acc](https://github.com/Nibbels/Repetier-Firmware/commit/26059accc804df1cb682a129f61ca07a22f2b95a) adds the locally executed independent host test (blob 9cea0ba9294074bd2a81f1d885c59e1725af5f77) and adapts the existing synthetic queue fixture with mandatory grid/repeat/finish symbols (blob debf3d09ff4e2729d2fcd6461eac7b05150a9690, full old fixture suite not locally rerun). No production edits or test merge; exact combined hosted qualification remains required.

New actual captures: all four boards on exact Canonical64c / artifact16642141393 (original SHA256 above), independent consumer run from the same modified source root, 13 producer hash bindings per capture, actual staged declared sources and four timer-source bindings including the pinned new StepExecutor.cpp; exact linked suffix symbol and store PCs authenticated against the same ELF/HEX/disassembly. No old capture re-labelled. All four producer processes and the strict four-board CLI returned 0. The independent all-downstream speed/braking constraints give both grid exit energies 2,808,976 (primary steps/s)^2; actual grid continuation is 1676/1676, not the legacy quantized pair endpoints 1676->1675 and 1675->1676. All three profiles exceed their stop horizon (21/7/12 slots). The independent reachable-interval model gives exactly 448 periods, 70 four-byte period publications, 378 retained periods per board, 449 Timer1 boundaries, 897 raw counter pairs, 449 queue and 448 correction returns. All 18 grid store bytes per board are checked with their distinct generations, correct prefix protection, old/new bytes, continuous mask and authenticated linked store sites; no extra backwards write allowed when the existing ceiling is already reached. Both original pair gates remain in force. Complete 896 physical target X edges, 447 target gaps per board, no early target. This selected case requires both grid links and no repeats; a missing link fails the new scope rather than falling back to an old proof.

| Board | Capture bytes | Capture SHA-256 | Join physical gaps (cycles) | Max guard extension / min headroom (cycles) |
|---|---:|---|---|---|
| RF1000 | 23389592 | 9f89acf20dbfe5046383e441edc129b1e1f27134657f6967470360f5084fb234 | 10009 / 9650 | 315 / 38 |
| RF2000 | 23049730 | fd3b87b3ff5c47ec3eeae7f72a0c5c2c7f3b9677ba6c9faa2e3d971a7de9c827 | 10006 / 9648 | 248 / 38 |
| RF2000v2 | 23042029 | a95a19de0604d0f8e3cbc26742f56b894e81fa49c9e39aa252e26a995d5efaf0 | 10009 / 9648 | 250 / 38 |
| RF2000-X44 | 23122740 | 7efff00cb364ddc9d62d81858808086e64b3d3cadac98ef777b467121ee9c594 | 10013 / 9647 | 249 / 38 |

The independent report is 1,273,190 bytes / SHA256 5fd9b0c960e1d275f97b45ba4683e95fdd030f29a473e2e931f0ec9a3c1ad60b. Minimum within-profile excess remains 459 cycles. Actual nominal join periods 9547/9188 clocks. Mean physical speed shortfall within the three profiles is approximately 7.24–7.25 / 5.32–5.36 / 6.64–6.75 percent across boards: still an open system performance question, not a permission to subtract 459 clocks. Same-image finite guard headroom does not constitute a WCET. No positive correction, pending/sticky compare, timer wrap, exhausted E retry, reduction, short-hump or repeated-slot energy proof. The prepared-queue source-review's no-grid/no-repeat premise remains scoped to its earlier analysis, not a claim that it already covers this case.

Rejection controls: on the authentic RF1000 report, 13 isolated mutations rejected (new/old grid byte, missing byte/transaction, stale generation, wrong PC, protected count, wrong mask epoch, enabled store, old pair transfer rate, old squared pair exit, wrong armed period, wrong physical edge). Original restored row passed again. New maintained synthetic host test independently fixes both numeric grid energies and 70/378 vs legacy 71/377, four board positive contracts, rejects eight malformed contracts and 13 transaction mutations. No full host suite PASS claimed until the combined detached changes are run by CI. Generated captures/reports remain outside Git. Reproduction: exact source checkpoint2e7 (or its test-only successor26059 with same producer and consumer blobs), original archive16642141393, four g1_stream_linked runs in declared x-heterogeneous-64-128-256 case, followed by g1_heterogeneous_scope in explicit grid mode with exactly those four reports and same original archive. Keep exact source/ELF/report identities; no broad fallback.

CI status when recorded: f602 Canonical #2844 and Native #1280 still running; Supplemental #1800 SUCCESS (two executed jobs, historical skips not passes). No further functional Main integration. **Resume:** finish f602 exact-image acceptance, then independent logical repeat-half and XE energy/period contract (owner handoff in the same slot, exact fractional energy transfer, repeat-first vs repeat-second exit reserve, short-hump horizons), repeat-specific negative controls and full ring-wrap/other-board coverage. Re-run the selected complete tests on final combined composition before integration. No additional workers. No hardware/release authorization.

## Independent one-step shared-slot X/XE energy scope — 13 December 2026

**Completed for these eight finite declared warm traces on accepted Main64c.** Detached [0b353436](https://github.com/Nibbels/Repetier-Firmware/commit/0b353436d092c73e6fdce548ec7bc6786c06473b) atop26059acc adds the explicit shared-slot energy/period consumer and enables existing raw Timer1 observation on x-quarter-96 too. Exact locally executed and remote Git blobs: g1_energy_witness.py c06d445c7e82cbc234d40ccef1c8a4312586aeee, g1_stream_linked.py 51c497f51c77ac20e98110b2476a58f61948cd01, g1_period_scope.py 620227fbe9d1db3c1872f69345f75759498f8792, g1_shared_energy.py c26f49e90dda78b371aad4cfc5b213c553b59c91. No production edit, new branch, or unqualified test merge.

All eight fresh linked producer executions and strict eight-capture consumer returned Exit0 on Canonical artifact16642141393 (original SHA256 above). Same reviewed source tree, all eight producer hashes per capture, actual staged declaration/timer source bindings, exact authenticated ELF/HEX/disassembly, both actual pair count guards and repeat count guard (including inlined LTO owner), suffix and repeat store sites. Independent manifest/modal expected values and geometry/occupancy maxima; reconstruct physical ring count and each logical publication/retirement, independently recompute pair rates and all recorded grid suffix gain/exit constraints. Four exact masked repeat stores (two endpoint bytes, flags and repeat marker), no physical count decrement or pointer release at the first half, distinct second activation and timer publication. Final exit reserve of first half equals min(vMax^2, outer grid reserve + 2a); second half uses outer reserve or stationary zero. Each one-step reachable interval uses integer energy and exact ceil period. Between repeated halves and grid neighbors attained energy is retained rather than squared floor root. 33 observed shared-slot transfers have nonsquare attained energy, including 457140 vs 676^2=456976, and 494776 vs 703^2=494209. No additional policy or numerical approximation.

| Board | Case | Logical steps | Shared handoffs | Grid handoffs | Non-square shared handoffs | Timer1 boundaries |
|---|---|---:|---:|---:|---:|---:|
| RF1000 | X | 24 | 7 | 16 | 2 | 71 |
| RF1000 | XE | 36 | 10 | 1 | 7 | 141 |
| RF2000 | X | 24 | 8 | 15 | 1 | 79 |
| RF2000 | XE | 36 | 9 | 2 | 7 | 144 |
| RF2000v2 | X | 24 | 8 | 15 | 1 | 79 |
| RF2000v2 | XE | 36 | 9 | 2 | 7 | 136 |
| RF2000-X44 | X | 24 | 8 | 15 | 1 | 77 |
| RF2000-X44 | XE | 36 | 9 | 2 | 7 | 141 |
| Total | | 240 | 68 | 68 | 33 | 868 |

240 exact initial logical arm/period publications and consumptions, 136 same-vector transfers, 1108 raw counter pairs, 344 queue and 764 correction returns. All final E balances zero by the actual producer. Minimum observed compare headroom 38 cycles in every case; maximum guard extension 1038 cycles (v2 XE). Neither is WCET. 14 isolated report mutations on each RF1000 case rejected (repeat byte/gate/occupancy/transaction, shared retirement/count/flag, root/reserve/energy/period, missing or misassigned second timer publication); restored original passes. Existing synthetic grid/legacy test also rerun locally, 21 rejection controls pass. Full maintained host suite remains unexecuted at this new detached checkpoint.

| Fresh capture | Bytes | SHA-256 |
|---|---:|---|
| RF1000 X | 16777324 | 618eb849b0709e19e2d91bcbee60c33aa7f689cdd2f85607215d7609d23a143b |
| RF1000 XE | 20297592 | c6c32c1f7fa8c92b27d41ecac8abbcb2b02119728f88f612663bae1409c3dbb3 |
| RF2000 X | 16610667 | be63abd6c1de2751a7e2e69ea57b991df25bdb8aa8afff42b986ddac896ae934 |
| RF2000 XE | 19994961 | 490ac81a9a7a97ddf64a1d17b121308b6afbf390a2d9ede02f23b5187da63601 |
| RF2000v2 X | 16607772 | f2b661ae00c07292c62e9ec8b2709ad5fff63f7fd2c6fbfbc814b2b3b3f75f35 |
| RF2000v2 XE | 19978234 | 1a57137d3548412bd18da6f135a68db1a62626560a6670e8981f2fa76e5dc248 |
| RF2000-X44 X | 16662381 | 57c11cd3c15f93f00d93a77bb83fb237212071ffd8014b26188863446c48a4d3 |
| RF2000-X44 XE | 20054503 | 45f5a7903d40f33242f4188a744f97a43542776d3fbc87bcfcb49e1fdf1ea3b7 |

Independent report 481657 bytes / SHA256 7a8dc277d9fb9f595d58ee9597bd8f36eaef514125d7e03f92e2651980b5cfab. Reproduce from source0b353436 and exact64c archive using g1_stream_linked for the two declared cases on each of four boards, then g1_shared_energy strict eight-report CLI with the original archive/evidence. No generated payloads committed.

**Limits and resume:** one-step logical movements only; all observed recorded publications independently checked, no general proof that a legal backward pass could not have been omitted or of planner optimality. No multistep repeat halves, short-hump horizon, ring reuse/wrap, reduced-rate or abort admission, mixed within-slot XY/E, positive CMP, pending compare, exhausted E retry, general deadlines or joint service proof. The preceding heterogeneous distinct-slot long-profile proof remains its own exact capture/source checkpoint. f602 exact push Canonical #2844 and Native #1280 still running, Supplemental #1800 passed. Finish f602 acceptance; run complete host regression for detached0b353436, coordinate selected test integration and rerun affected exact-image witnesses on actual combined Main. Then close the broader joint workload/IRQ/stack/domain and remaining CU057/CU062 gates. No additional worker or hardware/release authorization.

## Exact UI Main acceptance and G1 test composition — 13 December 2026

**Accepted exact development Main is now f602147d837869ae81cdd9d4aa1fc15b13d114e1.** All three push workflows SUCCESS/Attempt1: [Canonical #2844](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49035702437), [Native #1280](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49035702476), [Supplemental #1800](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49035702402). Independent actual final-original acceptance:

| Archive | Artifact ID | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical f602 | 16645276513 | 83327520 | df3d38e160ee9346acfc17d741180a5e52538306cd58e9813e62e43485e36a22 |
| Native f602 | 16645760484 | 30811503 | 20892aa87f20efa6b9965242d663dd15e19cf5c34911764c84383fab34dac06b |

Both downloaded ZIP sizes/digests, all member CRCs and unique member names match. Summaries bind f602. 796 staged source checks reconstruct the same exact Repetier tree eb7a3d47370931a9e9ffc13a4f0f727d5b486509, 40 image/map/ELF hashes, 204 native object hashes, four CMake report image/ELF bindings, exact A73 member hashes, 13 linked log identities, and both recovery reserves pass. Actual Flash 245710/252872/252832/248202 B, extra reserve 7986/824/864/5494 B, static SRAM 5457/5600/5620/5466 B, conditional free SRAM 886/766/746/869 B in normal board order. Same values as accepted UI PR; not a new local compiler prediction. Fresh independent final-original byte comparison resolves all 707/530/671/611 application differences, 197 stubs and 14 switch-table ranges per board, equal EEPROM; three code/stub/constructor corruptions rejected. The hosted full pair gate passed all six negative checks; archived report binds exact Canonical digest and internal Native digest 549d01e049305a1335e02abbf97b51820cfb690be1ee9788c36b3e841b61f159. Additional independent audit consumes authenticated A73 table ranges, not a local rerun of the full startup/guard derivation. A73 releaseProof remains false. No global or hardware acceptance.

**Selective retention:** f602 is the accepted UI/pre-XY-calibration reference and source/image input for the twelve fresh G1 captures below. Approved bridge [run49042543854](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49042543854), request commit b33bb7c74104861143efcf04fca746e2029cbb91, request id task0032-main2844-f602147d-16645276513-20261213. Actual upload/readback both 83,327,520 bytes and SHA256 df3d38e160ee9346acfc17d741180a5e52538306cd58e9813e62e43485e36a22, create-only 201, write_readback PASS. Path `Repetier-Firmware-Archive/new-evidence/Task0032/main-2844-f602147d-artifact-16645276513.zip`. Previous 1ed95699 comparison remains retained. No bulk retention or generated payloads in Git.

**Test-only [Draft PR268](https://github.com/Nibbels/Repetier-Firmware/pull/268)** head 7700fe98dd21044a6f25fb2a4483b0f9395ed981, tested merge 08b598543edab984bc37ef154eb0c750f021063c, base 313c8001. Reused the existing closed-PR266 branch; complete recursive file/mode/blob union of Main and detached0b353436 (all six small source commits preserved), full tree a9f000f307d8dd25a762cf011a2c7341b962da13. Exactly 12 test/observer paths, no production/UI/calibration/workflow edits; Repetier tree identical to f602. Canonical [#2847](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49042324683) and Native [#1283](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49042324591) in progress; Supplemental [#1803](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49042324597) SUCCESS. Full hosted host suite not yet accepted. Keep draft until exact PR qualification and remaining checks. New separate owner-requested XY calibration [PR267](https://github.com/Nibbels/Repetier-Firmware/pull/267) head 5cf066d94eca5ad9fdf5fe5181aa435878e6fc14, exact tested merge 03aae74112da0960b5905ca6fd04215e5ad62a34, #2846/#1282 running, #1802 green; no test-path overlap with268. Do not edit the worker branch or its Task0044.md in parallel. Serialize actual Main integration and revalidate the other candidate's source/image assumptions after any production merge. Calibration compatibility and exact checks remain its own review, not waived by G1 results.

### Fresh exact f602 G1 captures with selected test source

Extracted the original f602 Canonical mesh-live-source.zip, all 146 manifest hashes verified, reconstructed 199 staged production files per board; copied only eight changed observer/consumer blobs matching detached0b353436 / PR268 source. All twelve producer executions and both strict independent consumers completed on actual f602 images. The source/report/ELF/HEX/staged and linked timer/site bindings remain mandatory, not inferred from same UI metrics. No observer was relaxed after capture.

| Board | Case | Bytes | SHA-256 |
|---|---|---:|---|
| RF1000 | X | 16764496 | 39f20335b9bcb829937b3974a5ab0eaa989dc5853ffeb3adcc7d156a301a5243 |
| RF1000 | XE | 20282393 | ba22db40f2db42a004a50db19458294dc4ae4a4baa6452db59e77b910c08452e |
| RF1000 | heterogeneous | 23366282 | 5e8f5d72c54e8123dcf6e8c9ab140d5b3ac48c2791b8ca776f8643999647739a |
| RF2000 | X | 16610111 | 1e862399f894c3f9ce03c63510b49073e03d538876312b9eceb626cad65a0303 |
| RF2000 | XE | 19992248 | fac5dcfb292129a6b045c84d775b7acfe5049ef117a8143322d2dd87156837fc |
| RF2000 | heterogeneous | 23049381 | db99fb0575d7d19f3fe996cae6f1fafcaf86d2607d9d8337b55c8d30f4090124 |
| RF2000v2 | X | 16596979 | 53b70f1456bfc568a922986b070ef7d30dd19d99a869fb4fed34bb390c240a83 |
| RF2000v2 | XE | 19967748 | 5e28ae20e19a02a307c6c1f548b37371dab93934d3445937bcdfb20c7b26c150 |
| RF2000v2 | heterogeneous | 23032003 | 38ca9f5922c380232f3b71e51489824c3c72ef05885fbbe5536599af3b63c0f1 |
| RF2000-X44 | X | 16660771 | 4477a6ddfd0ec51300c1002e866dc87eea8d55217dbdda750cc5cce988492641 |
| RF2000-X44 | XE | 20039218 | 33125209a9fa7c4307d2cd1ee2f2c85a56eae2a7f1666a9988b63fa9f3317be6 |
| RF2000-X44 | heterogeneous | 23132846 | 7826b7a98568410c3f12b2e5beed459baee9abe895ead970774e09d7ea574fb6 |

Independent shared consumer 481652 B / a24e715f8ad6f89d1f2c6c4b3e881ce5070f0d95890bd4b27f08116ed04d8e68; distinct grid consumer 1273200 B / aba7488eb651cc2d1dd31b20fad837e02362fe552999db5af4daaa5c5b2cd6db. Both bind f602, original archive, exact selected observer/consumer sources. Eight X/XE cases reconfirm 240 exact logical arms/period writes and consumptions, 868 Timer1 boundaries, 68 repeat +68 grid same-vector handoffs, 28 rejected RF1000 report mutations and final E balance zero. Min compare headroom 38 cycles, max observed extension 970 cycles (v2 XE), not a bound. Four heterogeneous cases reconfirm 1792 periods, 1788 physical gaps, 280 stores and 1512 reuses; same two 2808976 grid exit energies per board. Minimum excess still 459 cycles; profile mean-rate shortfall ranges 7.24–7.26 / 5.32–5.37 / 6.64–6.75 percent. These are fresh results on the actual accepted UI production images, not PR268 testmerge images. Initial 45-s consumer invocation timed out after partial output; subsequently executed a complete new consumer invocation, both full reports present. No partial pass relabelled. Source/image domain remains finite; no sustained20k, multistep repeat, short hump, reduction/abort/ring reuse or general IRQ deadline claim.

**Resume:** qualify PR268 including full legacy host suite (repair fixture/source contract failures without relaxing assertions) and fresh exact testmerge replays where needed. PR267 production calibration separately; serialized integration only after relevant exact gates and current-head recheck. CU057 source audit on accepted f602 still confirms positive-duty None 19<error<=20 gap, no production patch or new thermal test in this checkpoint; the minimal threshold repair and actual-source failing/healthy/retarget/wrap tests remain separate. CU062 and final joint E/DMS/IRQ/CPU/domain/stack/path quality remain open. No new hardware/release authorization.

## Historical initial integration snapshot (superseded by current checkpoint)


The owner forwarded Task0044's completed handoff and authorized continuation in 0032. [PR #265](https://github.com/Nibbels/Repetier-Firmware/pull/265) is now merged/closed on Main `64c42da17c0ee4893487846a4f9d5a4b33d03969`. This is a **development integration with exact Main qualification pending**, not the final joint motion/thermal acceptance. No hardware run or release authorization. No additional Worker A/B or Task0043/0044 owner work is requested; 0032/0039 now owns the common integration and remaining path-quality disposition. The old 2/24 accepted reference remains `1ed9569943d63e1a2487bc4e4202c1c1925b1db5`.

The selected PR head is `bcda509fb1a0c2bea6519609fa77994c6673d065`. Exact tested merge `60292491d83c243159b6455267f09cd6c3eaddea` has parents e2a1b75b and bcda509f. Its production tree `2c8d81ba85ad017dccd5681a2e47e45c3c6e51f6` is unchanged by the integration. A complete recursive file/mode/blob union check constructed tree `b5d56a6abd9e7ce7426007d49c6dcd42a598c5b7`: 111 changes versus the incoming Main1290586f, exactly six additional thermal-measurement/evidence paths versus the qualified tested merge, zero overlapping changes. Both parent histories and all six new evidence files remain. The guarded fast-forward update preserved the Main parent; PR265 was verified merged, not merely closed.

## Incoming exact PR qualification and independent archive audit

| Run | Result |
|---|---|
| [Canonical #2840](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49022448425) | SUCCESS, complete job150787070616, actual linked motion/transport included |
| [Native #1276](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49022448471) | SUCCESS, job150787070783, all native/CMake/linked 0044 checks and pair |
| [Supplemental #1796](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49022448359) | SUCCESS, two executed jobs150787070403/150787070928, 28 skips are not passes |

| Original final archive | Artifact ID | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16639317011 | 83352547 | `9639662997fe1540c745f12c4ff2c4c1fc6c673128d50e056067e50e223796b0` |
| Native | 16639715820 | 30837677 | `6f6fa512aff2be2f288cf49db9c3fd8d7ee27981ef88984ac137c45f84941ee0` |

Both actual downloaded ZIPs matched size and SHA-256, CRC of every member, and had no duplicate member names. Both summaries bind 60292491 and report no failures. Independently reconstructed the entire Git Repetier subtree on each board from 199 actual Arduino-staged sources: strictly checked first #line naming, removed Arduino's generated include and one appended newline for the .ino wrapper, combined with four exact non-staged Git entries, recomputed all Git blob and tree hashes. All four reconstructed tree hashes are 2c8d81ba (796 staged source checks). Independently checked all 40 actual image/ELF/map SHA-256s, both 256-B recovery margins, four CMake report image/ELF hashes against Native and 13 actual linked logs binding exact tested SHA and native ELF digest. The archived pair report binds 60292491, actual Canonical archive digest, four resolved pairs and six negative controls; it refers to the earlier internal Native package before the final archive. The worker's final-original rerun is recorded in PR265; 0032 did not independently rerun the pair executable in this checkpoint. The three HeatWait cuts after detected failure are present in the exact Native log (phase0/32/96, queue depths13/6/6). This does not constitute a physical heater failure or full UART/DMS service proof.

| Board | Flash (B) | Global SRAM (B) | Extra Flash after both recovery margins (B) | Conditional SRAM remainder reported by 0044 (B) |
|---|---:|---:|---:|---:|
| RF1000 | 246312 | 5457 | 7384 | 886 |
| RF2000 | 253646 | 5600 | 50 | 767 |
| RF2000v2 | 253606 | 5620 | 90 | 747 |
| RF2000-X44 | 248810 | 5466 | 4886 | 869 |

First three numerical columns checked from both original final archive summaries. Conditional remainder is the worker's bounded A73 result, not a global stack guarantee. Static SRAM grows by 1051 B versus 2/24, mostly 16 additional 65-B slots. Neither 50/90 B remaining Flash nor the current timing diagnosis authorizes additional features without fresh resource/qualification evidence.

The selected 2/40 queue, L20 default, multi-segment reservation rules and improved Advance rounding are preserved. [Path and E evidence](../../docs/task0044-reservations.md#qualifizierter-pr-kandidat), [independent path reference](../../docs/task0044-reference.md), [final PR handoff](https://github.com/Nibbels/Repetier-Firmware/pull/265). RF1000 mixed short-segment nominal rate span 4.40–54.88 → 11.73–19.49 mm/s in the specified limited test; L30/L40 diagonal reverse pulses 513→7 / 423→10 with correct net E. Do not equate this with a general physical print-quality improvement. Shallow primary-axis swaps and diagonal speed ripple remain open; the rejected diagonal projection must not be reintroduced based only on aligned paths.

## Exact Main qualification started

| Run | State when checkpoint recorded |
|---|---|
| [Canonical #2842](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785714) | in progress |
| [Native #1278](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785691) | in progress |
| [Supplemental #1798](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49029785722) | SUCCESS |

All bind exact Main64c42da1. The preceding Main1290586f evidence-only wave #2841/#1277/#1797 is not automatically cancelled (SHA-specific push concurrency); #1797 succeeded, the other two were still running at the check. No CI result is inferred from elapsed time. The 0032 accepted exact development reference remains 1ed95699 until the relevant new waves are fully accepted. Markdown-only successor records do not claim new exact builds.

## Separate UI composition

The already merged Task0044 branch is reused under 0032 ownership for [Draft PR #266](https://github.com/Nibbels/Repetier-Firmware/pull/266). No new branch or worker. Recovered original Worker A library package Task0044-Worker-A.zip; authenticated 01-02-ui.patch SHA-256 `440bea7db6991310d2952e78b4a41e0a15e232d496bed91f13219084db5408bc`; exactly re-applied all old-side hunks, checked all three postimage Git blob prefixes and full resulting Repetier subtree. Two small commits:

- `48d2f694b0fa2e4bd9a024e88d4734361b743377`: share cold setting increment arithmetic (original detached 3895962b).
- `e580a1f8af469cb635e65391b7626175a8f7f12c`: share LCD conversions and retain expanded formatter fixture (original detached 59ff7e04 / d542f9b6).

Full postimage blobs: UiSettingIncrement.h 23f46ca6c2da03a9810cbdbc42b4ade94f15e8fe, UiFormatting.cpp e8d8f2b11d1780ed40c2667ead6dcbda63e64c76, tests/ui-formatter-fields.py 279f11cdc94e597c367aac61feaf1cb3446a8876. Resulting Repetier tree `eb7a3d47370931a9e9ffc13a4f0f727d5b486509` is **identical** to 0044's locally built two-UI-patch composition. Exactly two production files and one extended test change; M360 probe excluded. Local expected remaining Flash RF2000/v2 824/864 B is not an accepted new image measurement.

Initial PR266 tested merge ab77093f31a032b7bbc7819ddf53c77b18a0158e; [Canonical #2843](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005253) and [Native #1279](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005258) in progress, [Supplemental #1799](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49030005296) SUCCESS at checkpoint. Recheck exact current head/base/tested merge and complete all gates before merging. Main64c and the UI candidate remain distinct; no UI production changes merged yet.

## G1 observer source review — takeover, 12 December 2026

Source review at `eaf0ebb3a2a445822c2c000f70eb012a206cc496` while the four Canonical/Native jobs above are still running. No new linked execution or production change in this checkpoint.

- Preserve the existing two decoded count-3 guards and exact three-byte pair endpoint transaction in [g1_queue_witness.py](../../tools/task0032/g1_queue_witness.py). Its current `_old_tail_store` accepts only the previous published tail during the pair call. Do not widen this generic write permission.
- [MoveQueue::extendLookahead](../../Repetier/MoveQueue.cpp) is a distinct post-publication (or post-repeat) backward pass. Its first edge updates successor gain, exit energy and the grid flag; subsequent edges update exit energy and the grid flag only. Bind to the actual linked call/PC, one coherent masked transaction per edge, occupancy at least 4+depth, exact current generation, and the active/reserved prefix exclusion. Reuse the independent all-downstream minimum from [GridWrites](../../tools/task0044/task0044-timed-admission.py), not stored grid energies as the oracle. The previous RF1000 G1-6 counterexample and nine negative store controls remain the first target; add multi-edge, wrap, stale-generation and complete-transaction checks.
- [MoveQueue::storeRepeat](../../Repetier/MoveQueue.cpp) is a third transaction, with a final count-3 guard, an open outer endpoint and FLAG_REPEAT. The current G1 witness assumes a count increment, one generation per physical slot, one activation/retirement and one total step budget. Distinguish logical command identity from physical slot incarnation and first/second repetition; count and write index do not advance for a successful repeat. Verify exact eligibility, protected slots, count, actual consumption and both logical step/E balances. No relaxation to arbitrary shared-slot mutations.
- The current snapshot treats bytes 40..47 (the lookahead float/grid overlay) as immutable and the energy consumer [g1_energy_witness.py](../../tools/task0032/g1_energy_witness.py) equates exit energy to the squared pair endpoint. Keep geometry, gain and untouched bytes immutable, but model the grid-tagged overlay separately. Prove the executed grid energy and quantized period against independent bounds, including the existing mixed XE and heterogeneous 448-step reference; do not relabel old captures.

Implementation order: separate passive transaction accounting, shared-slot logical ownership, then independent executed-energy consumer and actual-image reruns. This is a source-backed design checkpoint, not a new qualified test. No test assertions have been removed or changed.

### Detached implementation checkpoint

Two small source commits are saved, not merged and not yet qualified by hosted CI. Base is Main `2eb00c0d8be2657209b3f360f1535267970c0e17`; no new worker/branch, no production or active CI-input change.

- [6e1d0541](https://github.com/Nibbels/Repetier-Firmware/commit/6e1d05418f31c3638a058b45bec8449fac345936): extract the existing independent all-downstream byte oracle into `tools/task0032/grid_publication.py`, use it in 0044 rather than maintaining a second implementation, and bind optional live-slot identities within and between edges.
- [58f69cf6](https://github.com/Nibbels/Repetier-Firmware/commit/58f69cf6b0bb8945d7593d8b3f57b2f90bf39282): adapt the actual joint G1 post-store hook to an exact read-only pre-store view, bind ordinary backward publications to the linked `extendLookahead` call/PC, protected ring and generation, byte values and continuous I-clear interval. Record a separate grid transaction ledger. Pair guards remain unchanged. The G1 observer still deliberately fails closed on a successful repeat; no shared-slot execution or grid-energy consumer qualification yet.

Local Python host fixture passes all four positive cases and 18 negative controls, including the original G1-6/nine failures, multi-edge wrap, repeated-tail gain, retirement between edges, stale/reused/duplicate generations, partial stores, post-store reconstruction and interrupted mask without an actual IRQ. All three locally executed source files match the remote Git blob identities at 58f: grid_publication.py `2c5d7faad3ed48144122f97b406c787c62e50222`, test `dba632741e4520cb2b8cef3d20e56b4cc36e2e4e`, layout `60c7b80fdd8e1ef3aa8f26268bd8b5f8d5f36d62`. This is a byte-oracle/adapter unit test, not a linked G1 replay. The full linked observer integration and independent consumers have not been executed; the old heterogeneous producer-source set/period assertions must be explicitly updated before accepting new captures. Do not merge this intermediate as a completed witness.

Resume from detached58f: implement separately guarded repeat transactions and two logical generations per physical slot (including first/second activation and retirement/step and E accounting), finish grid-energy and provenance consumers, then rerun the documented failing preimage and full mixed XE/heterogeneous witnesses on exact images. Existing Main64c and PR266 exact CI are still in progress at this checkpoint, both Canonical waves reached linked production motion/transport replays, both Native waves reached the exact canonical/native comparison. Do not restart them or trigger another integration wave solely for this unfinished test change.

## Next bounded work

1. Finish actual original/archive and final-pair acceptance of exact Main64c. Review any failure before further functional Main integration. Qualify PR266 and then its actual Main composition, preserving recovery margins, exact UI fields, stack and IRQ bounds. No speculative removal of warnings/features to recover Flash.
2. Extend the existing G1 linked observer without weakening the two pre-publication pair guards. The documented `x-quarter-96` counterexample at G1 6 (slot3 generation2 after publication to slot4, active0/reserved1) is a new legal backward-lookahead transaction, not arbitrary writable tail. Reuse 0044's independent byte/energy reconstruction and protected-slot checks; bind every write to live generation/ring wrap, publication phase, occupancy and geometry; reject active/reserved/reused slots, stale generations, partial publication, excess energy and unrecognized stores. Preserve shared-slot repetition ownership and existing independent mixed XE/heterogeneous tests. No blanket relaxation of old G1 checker; re-run actual baseline failing case and negative controls on exact images.
3. Joint E/DMS executed-activation, actual E advance/mesh debt/arrival/service, UART underflow/overcredit, heater/service progress, workload, IRQ/CPU response, stack, timing, numeric domain and path quality closure on final selected composition; 0038 compiler comparison, mandatory0036, independent final audit. Mechanical testing remains separately authorized.
4. CU057 research is [archived physical evidence](../../docs/thermal-evidence/2026-12-12-aqua-vulcano/README.md), no firmware change. Keep existing conservative protection numbers as comparison baseline; qualify the narrow 19/20-C phase admission correction on the selected combination after resource impact is known. Do not import more complex PID model or new blanket wait deadline. Preserve latched abort, host notifications, leases, actual heater cut obligations and CU062 contract. No physical Part-Fan load case, v2 bed measurement or weaker-cartridge verification claimed.

No original CI ZIP, generated artifact or source snapshot is added to Git by this record. The selected pre-planner archive remains retained through the previous external reference. Decide new archive retention after exact combined Main acceptance per existing policy.
