# Task0032 — finite multi-G1 admission and physical-drain witness

## Acceptance question and result

Can a declared Binary V2 stream be followed from real UART input and ACK credit through every accepted modal commit, queue generation, physical step and final drain, while separating command service from later motion? **Eight finite linked cases pass on the four exact qualified #2736 images.** These synthetic quarter-step workloads do not attain sustained 20000 RX bytes/s and do not close global print-core, mechanical or release obligations. The historical 244-command print coordinates remain unavailable; these streams are not that print.

The maintained implementation is `tools/task0032/g1_stream_linked.py` with immutable `g1_manifest.py` and passive `g1_queue_witness.py`. It reuses the established CPU, IRQ, UART, peripheral and real-wire `CreditHost` owners. The existing single-G1 oracle is unchanged. The two new standard `tests/*.py` entries are discovered by the existing hosted runner. Local controls pass: 90 binary32/mask frames, 30 FIFO decodes, 11 command-return mutants, NoMotion/activity controls and **68** ownership/retained-target/lead/accounting negative traces. Hosted qualification of the commit introducing these tools is separately tracked in the active task; local linked results do not replace it.

## Exact inputs and retention

Tested source/image SHA `9c7f1e423c4353feb26928f5e2ae6c294a39ce40`, [Canonical #2736](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48602468127), artifact **16436631689**, **81085112 bytes**, SHA256 `d153f5da769ebcf777a15695244377cab6c3bba304a40501a74e79dbb36a0abf`. The driver requires that archive digest and tested SHA, verifies ELF bytes/hash and required DWARF layouts, reuses the helper's ELF-text/HEX/disassembly authentication and binds IRQ/transport reports to the same image. All 136 existing maintained source-bundle members were checked against Main `1f369e2b`; no underlying replay or firmware input changed. Each output records and rechecks the four observer source hashes.

**Selective retention reason:** these exact reference images and canonical linked rows are inputs to the still-open multi-G1/helper and inherited CU027 comparison. The existing Task0032 directory contained only the older #2727 image, so #2736 was not a duplicate. Retained at `Repetier-Firmware-Archive/new-evidence/Task0032/main-2736-9c7f1e42-artifact-16436631689.zip`. [Private bridge #16](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48657714297), exact request commit `5b11f2f7ca9b1b55ab3add90792b886514dd755b`, verified upload/readback **81085112 bytes and the same SHA256**, status PASS. No generated payload is committed to either Git repository. The new reports are reproducible from this retained input and maintained tools; hashes below identify the local accepted outputs without archiving redundant diagnostic attempts.

## Declared finite domain

Each case offers **96 consecutive numbered Binary V2 G1s**, with actual host credit 127 bytes, fixed 250000-baud byte events, an offered command-start schedule of 20000 bytes/s and a 640-clock modeled host ACK-reception delay. Credit is released only after the actual matching ACK has completed on the TX wire and that delay has elapsed. The report distinguishes first-wire to last-ACK rate from first-wire to last command execution and subsequent physical drain.

Three fully prepared 144-step X-only segments are explicit warm prehistory. They are not credited as host admission. A single four-row normal-status redraw is pending initially. Actual main, thermal, DMS, LCD and IRQ instructions run; thermal demand is zero. Absolute coordinates, unit flow, no work offsets/jog references/clipping/mesh correction and fixed calibration are explicit premises. X increments by one quarter physical step; X/E also increments logical E by one eighth physical step. All binary32 coordinate operations, ties-away step rounding and E residuals are calculated independently before execution. Retained MoveTarget bytes, integer Cartesian endpoints and E planner bytes must agree after every accepted command, including NoMotion.

X produces 24 real queue entries and 72 NoMotion commits; X/E produces 36 real entries and 60 NoMotion commits. Every case emits **456 signed X steps including 432 prepared-prefix steps**; X/E emits **12 signed physical E steps**, with peak observed pending balance2 and final pending/lead0. All generations publish, activate and retire exactly once. Queue wrap is observed; X/E reuses12 physical slots. No case reaches the full24-entry queue, reverses direction, clips, changes flow, or exercises an actual old-E-equality retarget. Running the two old-match policies on an earlier RF1000 diagnostic changed only their labels; preserve the existing single-G1 collision controls.

Drain completion is allowed from520ms/620ms with hard scopes590ms/690ms for X/XE, and five/six actual thermal passes. These fixed horizons are not throughput denominators. Every prepared-prefix armed period matches the existing independent scalar profile oracle. X-primary physical gaps satisfy the existing armed-period lower-bound check. Exact heterogeneous new-generation period/junction-speed proof remains open; counts, ownership and observed periods do not substitute for it.

## Four-board results

Rates below are actual bytes/s through the last received ACK. Execution-through-last-dispatch rates are also recorded in each output and are slightly lower. All rows have96 actual executions,96 logical commits,96 ACK receipts, complete RX consumption, sufficient modeled FIFO2, empty queues and settled E at completion.

| Board | Case | Bytes/s | Peak queue | Tail updates | Last motion retired, ms | Emergency-preview share |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | x-quarter-96 | 4699.301 | 13 | 20 | 414.861 | 18.733% |
| RF1000 | xe-quarter-96 | 4104.591 | 15 | 34 | 556.776 | 35.480% |
| RF2000 | x-quarter-96 | 4572.611 | 12 | 22 | 392.019 | 18.218% |
| RF2000 | xe-quarter-96 | 3997.446 | 15 | 35 | 558.250 | 34.547% |
| RF2000v2 | x-quarter-96 | 4570.434 | 12 | 20 | 412.499 | 18.209% |
| RF2000v2 | xe-quarter-96 | 4888.094 | 21 | 35 | 426.049 | 22.586% |
| RF2000-X44 | x-quarter-96 | 4584.465 | 12 | 21 | 410.028 | 18.299% |
| RF2000-X44 | xe-quarter-96 | 4025.157 | 15 | 35 | 557.435 | 34.800% |

## Reproduced observer defects and regression controls

- **NoMotion activity:** accepted zero-step requests commit modal/quantization state but do not publish motion or record machine activity. The inherited WIP already repaired the single-motion assumption; its strict no-write/no-timestamp-change controls were retained rather than repeated or weakened.
- **Insufficient initial drain horizon:** at390ms in the original RF1000 X attempt, all96 commands and ACKs were complete, but generations90/94 remained. The last actual motion retires at414.861ms. The declared terminal horizon was extended; ACK-rate measurement was unchanged. This was not a parser stall or a firmware timeout.
- **Retained substep target:** the previous observer accepted corrupted MoveTarget bytes while Cartesian/E endpoints were correct. The expected full48-byte target now comes from the sealed inputs, and48 one-byte corruption controls are rejected.
- **Independent Advance target:** a wrong lead and matching debt could conserve their own balance. Each Timer1 vector now checks lead from active generation gain times actual queued rate; other vectors cannot publish base/lead. Self-consistent wrong-lead/debt controls are rejected.
- **Draining blocked tail (RF2000 X):** generation70 in slot20 was blocked by command74 at cycle4065306 with count3. At4072372 the count was2 and it had become the following slot; the original unconditional following-slot prohibition rejected its still-owned endpoint write. Actual `updateLookahead` acquires at count>=3, then permits predecessor retirement while the tail remains blocked. The observer retains unconditional active-slot exclusion, initial reserved-slot exclusion, same-line ownership, held block, unactivated generation and exact allowed fields. It accepts the observed release at4072439/count2 and tests a count3→2→1 transaction. New acquisition atcount2, lost block, changed owner and premature activation are rejected. No firmware repair was needed.
- **CPU attribution:** foreground slices and top-level IRQ spans must cover the entire first-wire-to-last-ACK interval exactly once. Nested service work is assigned once, with command categories retaining their children; missing IRQ coverage and overlapping foreground slices are rejected. Residual categories may include polling and are not irreducible or worst-case budgets.

## Cost decision and next focused experiment

RF1000 X's fixed4576000-clock ACK window contains3170540 foreground and1405460 top-level IRQ clocks. Actual G1 execution consumes1263373 clocks (27.609%); emergency preview857240 (18.733%); LCD service328544 (7.180%). The LCD value is the one declared initial redraw, not recurring per-command demand. There are97 main receive/periodic visits for96 G1s. All96 actual `waitForXFreeLines` calls cost37 own clocks and contain no waiting service; this case is not blocked on a full queue.

A passive extra-call diagnostic preserved the entire prior X result after removing only added call spans. The maintained driver now records those same services and calculates a disjoint whole-window partition directly. It exposes193 emergency-preview calls (97 main,96 periodic);29 full `pendingEmergency` calls reclassify222 complete Binary frames. The164 visits that avoid the full preview still consume354190 clocks. The previously measured duplicate469-clock planner division is a much smaller part of this workload and is not the selected first optimization.

**Next question:** does caching only the leading unconsumed raw bytes already proved free of `M`, `m` and112 improve these cases with unchanged detection at every existing service point? The existing `previewedHead` already caches unchanged snapshots; do not remove main/periodic calls, cache full semantic false results, or treat a wrapped head/tail pair as a global epoch. A foreground prefix count would decrease on canonical consumption and clear on discard/resync, while append-only RX preserves its old unread bytes. A retained partial frame bypasses this shortcut exactly as today; a discovered marker still invokes the complete original classifier over all bytes. Require actual-source negative controls for partial `M1`+`12`, consume/refill ABA, marker-bearing ordinary payloads plus hostile prefixes, resend/return to Healthy and physical-loss fences before selecting a production change. No cache implementation or saving is claimed here.

All current safety, external-host, positive-heater/joint timing, E age/lag, minimum packing, numerical/mechanical and final-image/physical release obligations remain open. No flash or hardware experiment.

## Reproduction identities

The tool CLI requires the evidence directory, retained canonical archive, exact archive/tested identities, selected board/case and an output path outside Git. It records provenance and refuses an altered observer file during execution. The original source-bundle hash and all underlying input identities remain in [planner-refill](Task0032-planner-refill.md#passive-direct-helper-profile--2026-12-10).

| Accepted report | SHA256 |
| --- | --- |
| g1-x-RF1000.json | `b56486492a014545f65f9c5697cda45f47a493bfae5ba9132caee7f8c7f818eb` |
| g1-x-RF2000-X44.json | `bd1e28d76c1ae3a146cdbd0dd05e2b4f1f39557e748d85e623a30566c5da2536` |
| g1-x-RF2000.json | `97961afc6c05954a00dc287ed7f6c9744f96e95cf0731ef39ec5a2efbec55f44` |
| g1-x-RF2000v2.json | `5fc548a6d0ec1c49a5d4e6b21c74f07207b3fc42e5588cd8fb5d86128d0e7f93` |
| g1-xe-RF1000.json | `20d47b0387c6f34a34e12351c51eb957a1bf4f6b14572149e8322eb7ac353eac` |
| g1-xe-RF2000-X44.json | `b541d3b3c18ba2ceb1355fde8892f03fd81ed4a05e9968371f2e44e6a6ea6aff` |
| g1-xe-RF2000.json | `b446a4da51fc789e102b353df2481187c68e06fc1f588c94a3fd696240324e2e` |
| g1-xe-RF2000v2.json | `1c68e214d8d39c6aa7a6cb419785971c5ec378a15a7359de756f7cb82d35ff70` |

| Observer source | SHA256 |
| --- | --- |
| g1_stream_linked.py | `0c017dd1ce588c8eee6e6e0611bf98b93d5250732db68e7a4de78e9f76543eec` |
| g1_manifest.py | `5200ccf0a63d5709075095178f96d89fe1485aa56d426b4852d90ab355984372` |
| g1_queue_witness.py | `db37d22c421f4a9802e349bf893e42b635b619c5e4d907783e14e9a9b14a8ab7` |
| g1_helper_profile.py | `6804f25a93ad5a105c9eb6b558c0f67868366fab5c8e72f8b82119006fc0afdb` |

## Qualified Main recovery and current integration

Exact Main `1f369e2b5194a8a45aa5f0b06bcf0ac659d808ac` is fully development-qualified: [Canonical #2758](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48653882729), [Native #1194](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48653882680), [Supplemental #1714](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48653882632) SUCCESS. Actual four ZIP CRC/digests, 40 canonical/native member hashes, 137 maintained source hashes, 14 supplemental source hashes and four CMake identities checked. Independent native comparison passes four boards and all six negative controls; 733/560/423/633 differing bytes are fully resolved. Canonical artifact16460288817:81091257 B, SHA256 `ef6bfe607164c7ba857dbee3e37e96dbfadfd0ffc21a5cb5a5bf863a4e02cf31`; native16462353232:30014809 B, `b8e63a1f41f34b2a87c803bcf05e7e95900ad4409623c9b31c12e4fa3bfb7800`. Supplemental16459473771/16459293395 digests `f94a24e9019dd8312bc3949decb28dcec6f81af1eb3188d28add681fc5a83433` / `f8d480af2149ad7cff55a7819e7507c13e32eb00881f8bb4e944b0b26b78f75f`.

All four full canonical ELFs and16 actual image members are byte-identical to retained #2736 (20/20). Maps are separately hash-verified, not claimed equal. Resources and 7704 A73 / 29962 IRQ numeric scalars are unchanged. Thus the existing finite72-case CU027 scope and eight G1 cases apply to that unchanged canonical program. No new global/hardware claim; RF1000 progress diagnostic and release flags retain their original non-closure. Prose successors through `360eaf48` change only excluded coordination Markdown.

The next Main push is `fdabd0dea8ce62b93f41bfeba094cd97c2cf9628`: true CU056 merge `e5fbf17f`, witness `944f2521`, then true CU069 merge `fdabd0de`. Both PR226/255 are verified merged. Exact prepared source/mode identities were independently checked; CU056/069 have nine shared paths, eight merge cleanly. Arrival manually preserves the CU056 M360 Printer pin and both CU069 StepExecutor pins and their distinct source-review reasons; no oracle, numeric limit or guard changed. Nine targeted combined checks pass: hotend-limit contract, EEPROM storage, pause, preheat, thermal, UI, arrival, G1 manifest and G1 queue. No bytecode/untracked artifacts were produced. Exact combined Main acceptance is now complete: Canonical #2762, Native #1198 and Supplemental #1718 SUCCESS, independently verified artifacts/pair, fresh unchanged CU027 72/72 and all eight G1 cases on the actual combined images. [Compact acceptance, exact new results, resource/timing deltas and retained reference](Task0032-main-2762.md). This is a new execution on the combined images, independent of the individual worker results.

### Additional CU056 image checks before composition

The unchanged G1 observer also passes all eight cases against actual worker testmerge `d8f3f68acf35a63740a4df698029438f804debfa`, Canonical #2752 artifact16459602352,80683640 B,SHA256 `30f1b8068ac220c08cc13940d59484ed15180a1c07dd613e1795cb1cebf2fad1`. All four observer source hashes remain those listed above. These images are retained by CU056's already verified bridge transfer; no duplicate transfer was made. Every case preserves96 commands/ACKs, exact physical counts, complete drain and all invariants. These are individual CU056 results, not the combined CU069 program.

| Board | Case | Through last ACK, B/s | Result SHA256 |
| --- | --- | ---: | --- |
| RF1000 | x | 4699.169 | `497f76af3dea151161a9b3231afc0a4cec19f355ff6eba568a7020350a3fa84f` |
| RF1000 | xe | 4104.552 | `e9bd55049fda9d367ef0b00e3561ce2461894b7e04e86ac636be57aecd518782` |
| RF2000 | x | 4572.735 | `1880e6a951567b9d9952e97b87513684db1c9a4d677f42d3ccad1e13837c5b82` |
| RF2000 | xe | 3997.409 | `f7a390b49d295d4cd94f94ebf0c0efadeeeb3c29ca68d51af5219cf8c633e7e0` |
| RF2000v2 | x | 4570.558 | `cb3c76a911e5125bbcbd2be79fde9546fc6edac8c7f65138c3bf5bd2b5266c77` |
| RF2000v2 | xe | 4888.094 | `085deab58f48aa412fe394e43371cc14189897867b005294c7ee53d6e9a83466` |
| RF2000-X44 | x | 4584.465 | `30b3194e8d7e4c2dc0489b4425da8746fb222adacba85727c469d529ded130db` |
| RF2000-X44 | xe | 4025.157 | `d9db7ec572581a46491d9ba304b92e8e5adaa84c4196a4fcf6c32a1f916db7d1` |

The retained, unchanged CU027 `advice_linked.py` also passes72/72 on these CU056 images:24 captures +48 reports, six cold/hot/zero/negative/empty/unavailable cases per board, empty/full TX and800/640-cycle RX fixtures. Each report receives127/127 bytes, no loss, FIFO2 sufficient, RX prefix<=98 clocks; capture mask<=9 clocks, additional capture/report stack43/51 B. Max capture clocks10587/10568/10562/10568; report return279220/300336/279852/300336. Result SHA256 `d6fdc451915a09109e27a8f3bd6932f591d5e7402973a180827cca11414f269b`,69391 B. Driver17161 B SHA256 `f1e22837936cf02fa9250fa73554be23a21fe46defbdf541fb9a48efa6a57f4e`; its durable retained input/bridge receipt is already recorded in planner-refill. Dependencies come from the candidate's own137-member source bundle with all hashes checked. Scope remains seeded capture/report/USART, without physical scan or full scheduler/ADC/TWI/watchdog concurrency. Reuse on any later Main requires actual image equality; combined CU056/CU069 normally changes those images and must run this unchanged driver again.

## Full-queue extension: observer repairs in progress

**Predeclared question:** does the same 96-frame RF1000 X stream preserve real credit, command/queue ownership and full physical drain when an explicit slower carry-in prefix fills all 24 slots? The private diagnostic uses the same three 144-slot segments with maximum 1000 and endpoints 0/1000/1000/0, finish 820 ms, hard scope 890 ms and 8 thermal passes. All five prefix-rate/geometry/oracle dependencies change coherently; the independent prefix period sum is 436.41325 ms, compared with 136.306625 ms for the existing 5000-rate case. The longer horizon was declared before execution. Input is the exact CU056 #2752 image above, with the frozen pre-CU069 maintained runtime; production is unchanged.

**Reproduced failure, not a pass:** the actual queue reaches 24. NoMotion command 87 waits 982467 clocks (61.4041875 ms), with 470 actual nested periodic visits and count 24→23. Four timestamp writes at cycles 4007037/39/41/43 update 236→249 ms. Passive instruction/call-context replay reaches the identical failure and model state: PCs 0x27af0/4/8/c belong to the linked `servicePrintFeatures()` active-motion standby path, with queue 24 and bytes f9 00 00 00; the preceding millis return and active predicate are 0x27ae2/0x27ae6. The current manifest observer wrongly assigns every nested activity store to the enclosing G1. A correction must separately prove that background owner, source/clock sites, active motion, complete byte transaction and nested context, while preserving the strict direct NoMotion/no-store and Published/four-store contracts.

The same probe exposes a second bookkeeping defect: `waitForXFreeLines` jumps from 0x2eb58 back to its own entry 0x2eb38 without creating a new call frame. `Foreground.boundary` records 471 wait rows for the single actual frame. The planned correction must reject a duplicate same-function/same-return/same-depth entry while retaining genuine calls and recursion, with targeted negative controls. Original failure and both passive probes are preserved in scratch; no assertion was removed to obtain a pass. This extension is not part of the eight previously accepted non-full cases, and no full-queue pass or firmware fault is claimed.

Original failure JSON SHA256 `d59022c2ff2df47c5e08908a4ee30e674528dbc6b8140e9526769546e7d5a47f`; the maintained original driver is pinned at `944f2521`, and the declared parameter changes above reproduce this investigation. Current common Main images and repaired-observer qualification remain pending.


The declared full-queue diagnostic subsequently passes on the unchanged CU056 RF1000 image with a private passive-observer correction: 96 commands/ACKs/logical commits, 24 publications, 72 NoMotion, XYZ [456,0,0], complete queue/RX/TX/FIFO drain and eight thermal passes. Three full-count intervals total 3572516 clocks. Lines 87/91/95 wait 982467/2282430/282073 clocks with 470/1100/145 periodic calls. All 12 nested activity bytes from three proven standby quartets (249/350/401 ms) remain recorded; direct command activity is exactly 24 complete four-byte writes. End 13425544 clocks, credited rate 2853.236640 B/s. This is a bounded diagnostic on that individual worker image; maintained correction, current combined-image rerun and future candidate comparison remain required. No firmware failure, global throughput or heterogeneous-period closure is inferred.


The maintained observer correction and declared full-queue case have now been adopted in `14d6849c`. All eight original cases plus the full RF1000 queue case pass on the actual combined fdabd images; selected physical/wire/IRQ observations of the original eight are exactly unchanged. [Current baseline identities and separate prefix candidate](Task0032-emergency-prefix.md). These are updated-observer checks on the retained baseline, not qualification of the upcoming prefix firmware images.

## Next decisions from the qualified baseline — 2026-12-11

These read-only investigations use the nine corrected-observer fdabd reports above while exact prefix push `7bc4f990` completes qualification. They do not change production or replace any pending candidate gate.

### NoMotion cost location

For RF1000 X, the 72 NoMotion commands each take an average 9916.083 own foreground clocks after their actual queue wait is removed. The disjoint parts are XYZ destination preparation 4341.083 (43.78%), remaining `prepareQueueMove` work 2702 (27.25%), E quantization 1418 (14.30%), outer G1 work 1154 (11.64%) and modal staging 301 (3.04%). The same parts are exactly equal in the full-queue case after its real waits are removed. The ordinary empty wait adds 37 clocks per command. `setSegmentGeometry`, `prepareCheckedMove` and `updateLookahead` are not called for these NoMotion commands; the previously measured duplicate 469-clock planner division cannot improve this path.

The older single-G1 helper captures bound one small stateless hypothesis: reading a zero Direct target still uses 25 clocks for integer-to-float and 75 for multiplication per axis, 300 gross clocks across XYZ. This is an old measured cost, not a new candidate saving. All actual Direct snapshots, positive finite calibration, limits, Wobble, jog references and rounding must remain. The unmeasured alternative of handling an exactly zero E request must also retain signed-zero arithmetic, fractional carry and all existing input guards. Neither alternative is selected for production. A passive helper capture of the current NoMotion path is the next discriminator, particularly the 2702-clock queue-preparation remainder; do not repeat the already completed old single-G1 capture matrix.

### Independent period subset and existing timing owners

A pure offline verifier passes on all four fdabd `xe-quarter-96` reports for the fixed X pairs 38/42, 47/50, 54/58, 62/66 and following E-only generations 44, 52, 60, 68: **12 of 36 new generations per board**. The entire enclosing `prepareQueueMove` call has observed queue count at least ten, conservatively enclosing the earlier occupancy argument read. Independent declared calibration/feed and the qualified root/rounding envelope give X maximum 1523, acceleration 228570 and rest-limited join 676. The unchanged `fixed_profile_slots` oracle gives 47338 clocks for each X slot; following E rest slots require 24692, or 25828 on RF2000v2. All publication-to-tail-update-to-activation states, the actual consumed periods and same-Timer1-vector X handoff match. No observed profile value is reused as its expected input, and no favorable replacement generation is selected.

The physical X gaps exceed the nominal period by 459–810 observed clocks; they are not claimed equal to 47338 or bounded globally. Existing `review_prepared_queue_source` passes its 20 pins on each of the four actual staged sources. Its existing `finishQueuedSegment` pin rejects a private one-clock anchor-addition mutation. Together with the original actual TOP-byte, no-wrap and GPIO chronology checks, this preserves the source-backed rearm/deadline contract. It is not a newly measured arm-return-to-TOP event, nor a reason to implement a second scheduler.

The smallest useful extension is to reuse the existing `current-direct-energy-linked.py` queue-energy/queue-join boundary checks at the Multi-G1 vector end: active generation, entry rate, exit reserve, energy/root/epochs, first armed period and fixed numerical endpoints. Keep the old consumed period with the old generation and the post-vector snapshot with the newly active generation. Controls must reject a wrong inherited rate, lost reserve, wrong first energy/period and swapped generation ownership. The other 24 generations and changing low-count/pacing/junction domains remain open, so `newGenerationExactPeriodProof` stays false.

Offline verifier SHA256 `ed2594d4d3a2783cab3af316332a10fe039541a105d70718e687a4833628436a`; private analysis-package index SHA256 `8fea5c449000be8c66b9921ce155ad359a3703a93a8313ecd08e69aec0b79de9`. It reads the retained baseline reports and existing source/oracle owners without executing firmware. Candidate reuse requires the same fixed cases and every premise to pass again; fdabd success is not evidence for changed prefix images. The active next step remains the [prefix exact-image acceptance](Task0032-emergency-prefix.md).

### Current helper capture completed

The new passive RF1000-X helper capture on the retained fdabd image is now complete. Its entire original report is byte-identical to the accepted baseline (`3a1ee47b…`), with no original field removed. The first scratch adapter compared Python integer keys directly with JSON string keys; its error was preserved and exactly one required repeat followed a serializer-only correction and saving before acceptance. No production/runtime source changed. All 288 XYZ, 96 E, 24 checked-planner and 96 queue-preparation calls conserve their helper/rest budgets.

The 2702-clock NoMotion queue-preparation remainder contains 2100 inline/control clocks, 40 command-block checks, 20 child-call clocks, four 25-clock integer conversions, four 75-clock null-distance products and 142 flow-product clocks. Every NoMotion has four null-step distance pairs; every Published-X has three. A local zero selection after the existing positive finite scale guard therefore has a measured gross target of 400/300 clocks, before branch/link effects. This simpler stateless hypothesis precedes an E-zero shortcut: the latter targets 239 gross clocks but additionally needs exact signed-zero/carry behavior and raw-bit coverage. Neither is implemented or has a measured net saving.

Capture SHA256 `7459ea9e9439466adfa92c4c4870f7dc4e3b170b22a1515bb80d80216e8b88aa`; independent offline decomposition `a635bce8c6e6ef7c7c55a201f4f7a4b40c711dec9c1ab37ea842d697d8124183`, analyzer source `ba6f8e67688c37b38d3615d2a7bab2f269582fa5e2d1dd13cce02629d1f9e85e`. The final prefix candidate and unchanged fixed period subset are now accepted on actual7bc images; [complete acceptance and decision](Task0032-main-2768.md). This closes the pending comparison above, not the remaining global throughput or period domains.
