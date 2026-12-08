# Task0043 — combined ADC, E pulse and prime reference observation

Research only, 2026-12-07. [Roadmap](adaptive-sense-offset-roadmap.md), [delivery](adaptive-sense-offset-delivery.md), [pulse observation](adaptive-sense-offset-pulse-observation.md), [PR #189](https://github.com/Nibbels/Repetier-Firmware/pull/189). Candidate 19137db9 and follow-up arithmetic regression. Inspected main 1d5d6974: StrainGauge.h/.cpp, PressureMeasurement.h, ExtrusionOutput.h, HAL.cpp, PhysicalEClock.h and ADC fixture are byte-identical to candidate baseline. Extruder.h changed elsewhere; timedStep exactly equal. Task0032 retains production ownership. No runtime, heater, Z, E, settings, build-manifest or history changes.

## Acceptance question

Can the two small generated observation candidates, together with the existing settled pressure evaluator and reference collector, reject unsupported ADC windows and form a bounded V-F reference from eligible measured E-drive intervals, without a second shipping implementation?

[PrimeAperture](../../research/task0043/PrimeAperture.h) consumes Started/Published/Failed events. On Started it stores a broad time/pulse bracket, trigger submission time and external context epoch. On Published it first verifies the actual fresh publication and matching start timestamp, then closes the old bracket, checking sticky pulse-owner invalidation, continuous context, bounded count/time and the entire drive-rate interval. When the same visit has both flags it closes the old interval before opening the new one. A Fault or malformed event revokes evidence. An initially untracked in-flight sample or an ineligible aperture is Unqualified, not a zero-force or zero-speed measurement.

PrimeReference.poll now requires an explicit aperture-admission argument. A sample that PressureMeasurement would include but which has no qualified aperture rejects the incomplete reference; an earlier sample may be ignored for knot formation during settling, but still undergoes raw force/fault checks. No change to FWS1 stable-window math, minimum knot count, anchor, interpolation, sign handling, timeouts or reference lifetime. FWS1 legacy tests supply external aperture=true explicitly; only the combined test derives it from the candidate. A missing event cannot silently authorize a new sample via cached latest(). Existing FreshCursor is retained in this experiment to independently check duplicates, time/sequence gaps and unavailability; later select a single evidence-delivery contract and remove redundant experimental paths.

## Rate comparison

For N forward physical drive pulses in a bounded interval [t_min,t_max] (microseconds), and fixed integer steps/mm S, drive-rate bounds in um/s are N*1e9/(S*t_max) and N*1e9/(S*t_min). Both must fit an explicitly admitted band. Foreground-only uint64 cross-products avoid division and signed/float rounding of the test domain. Under the prototype limits N <=65535, S <=262142 integer, band <=65535 um/s, time <=200000us, the largest RHS <=3,435,895,194,000,000 <2^64. This is a representational bound, not a selected motion domain. Preserve fractional real tool calibration; no conversion to rounded integer steps/mm in production without a bounded error proof. Observation rejection must never modify the actual rate/print. The broad bracket encloses acquisition but need not have uniform rate; equal counts can hide stop/burst patterns. Require a separate continuous steady-motion witness and process settling. A constant average drive rate cannot prove deposited material or rule out slip.

## Combined replay

[Replay driver](../../tests/task0043-prime-aperture.py) reuses both previous task-private source generators, shared [physical E fixture](../../tests/task0043-e-device.h) and actual ADC fixture. No duplicate source generator, runtime selector or production executor. Single/dual host test schedules synthetic demand with integer 400 steps/mm at 4us Timer0 ticks, fires the actual extracted pulse owner only at compare equality, and advances the actual gauge per simulated ms. Synthetic pressure and context are supplied separately; no actual Timer1 planner, physical ADC aperture, queue, XY/Z, melt, thermal or IRQ-latency simulation. No simulated time passes between service and snapshot; real TWI ordering remains a separately required proof.

[Cases](../../tests/task0043-prime-aperture.cpp): three rate knots (500/1000/1500 um/s), repeated first-rate anchor, interpolation, wrap, mismatched actual drive rate, transient context change, pressure inhibit then recovery, unadmitted motion, zero change, suppressed events, ADC fault/timeout, over-ceiling and sealed reference revocation. Independently count effect sites; pulse snapshots checked against emitted pin pulse oracle. Explicit whole-interval rate-bound tests, 1024 wide-integer comparisons. Rates, force and tolerance are synthetic test values, not shipping thresholds.

## Local diagnostic versus full proof

A local C++11 GCC/UBSan diagnostic used exact committed PrimeAperture.h (Git blob 848f1ecaaa02a6ac2383f9087226dcdba32c60b5), exact retained PulseObservation.h and actual StrainGauge.cpp/.h/TwiTransfer.h/RMathBounds.h and strain-gauge-device.h, previously verified Git blobs. The local earlier ADC event generator was adapted to the same event names and start-phase predicate (not claimed byte-identical to the current Python generator). Synthetic pulse snapshots were supplied rather than executing the physical E owner or collecting a full prime reference. Over 12000 visits: 88 publications/combined, 66 qualified, 20 unqualified, 6 fault reports, 1024 wide-integer arithmetic cases passed, with millisecond/microsecond/count wrap, wrong rate, invalid context, bus disconnect/recovery and event suppression. These are separate counters, not a partition of publications because suppression and fault reports differ. This is an independent scoped diagnostic, not a completed full combined replay or AVR qualification. Reproduction source retained in PR evidence; canonical auto-discovered combined actual-source test is authoritative for the new head. The earlier full research qualification was 38496ce5 (#2218/#654/#1174); later queued candidates are not counted as passed.

## Next decision

First obtain the new combined, event and owner replay results. Then determine the cheapest real continuous-context witness: tool/temperature/zero/reference changes, phase/skip/pause, executed positive XY/E, actual applied Z, Advance lead/ECMP/debt and clipping over each acquisition and settling interval, not merely endpoint equality. Preserve normal M3912 when no reference is available. The gate is still deliberately strict, not a chosen prime schedule; test usable coverage and conditioning cost before making it the first production feature. No automatic approach, no persistent mesh writes, no new safety threshold and no DMS history reduction. Production write scope remains serialized after core qualification.

[Replay failure repair and current FastIO migration](adaptive-sense-offset-replay-repair.md) records the first full local actual-owner/ADC/collector pass, exact original CI failure and replacement source evidence. Canonical exact-head qualification remains separate.

## Actual TWI service chronology and successful late publication (2026-12-07)

Independent local work while CI is busy. [Directed TWI aperture test](../../tests/task0043-twi-aperture.py) reuses the actual register fixture from tests/twi-transfer.cpp (blob fbb21fd4bf7fac2657aced99c999fbce4824c911, extracted original prefix blob 4e96d908f921d37826feb5899043c9794b0295f1) and the existing actual-gauge event generator (82fcdafecf6d3506cf9bec6bd86ed2515b8a0dca). It executes the real TwiTransfer and generated event-return StrainGauge against prescribed register events, including finishActive()/wait(), without adding another bus or sensor state machine. Source from #2540 artifact, generated first #line removed: TwiTransfer.cpp 17dfb896302889445ed6d74f8b2764c125b7a980, TwiTransfer.h 5a7b065ca2351797e8d3cada13b69a587b30fb1d, StrainGauge.cpp 74945b8841736179a3ae230373711f8ff57ca84b, StrainGauge.h bac2f7b9eedc87e5085f299b9f2e35a3e3d9646e, RMathBounds.h 5442331a651267ba8019ea8b8bdcc96f5b2f6885. GCC 14.2.0 C++11/O2/Wall/Wextra/Werror/UBSan/no-recover. Exact local C++ and runner pins f0082890f99da6dd9e8ea29ab1a5180ce6f0b26a / b9a5a93e353935884a0d44d89c1b5910c620a79a.

Four scenarios start near uint32 milliseconds wrap: ordinary trigger/read; trigger completed by finishActive before another bus user; result completed externally as well; and same externally completed transfers with additional 85ms foreground delay. The independent effect-site counts match the event flags on every visit. The directed data ACK proves accepted trigger occurs after the immediate Started observation; actual START submission only sets TWSTA and there is no address or command until subsequent service. Completing a transfer with finishActive does not itself publish a gauge sample or another start event. Ready status frames contain deliberately different data and are not published; the separate result frame supplies the value. In every scenario the result service combines Published|Started; consumer closes prior observation first. The next stuck START times out after the existing 3ms TWI budget, reports Failed, and leaves old history but latest() Fault. Exact local stdout:

    Task0043 actual TWI chronology: starts=8 accepted=4 published=4 failed=4 combined=4 within200ms=3 lateSuccess=1 maxSubmissionToPublishMs=225 PASS

**Important distinction:** a successful published conversion can exceed the 200ms observation cap from *trigger submission* to *publication*. StrainGauge sets its conversion timeout and first status poll when the foreground observes completed trigger transfer, not when START is submitted or the ADC actually accepts its command. In the delayed case the actual driver accepts the fresh result after 225ms; a research aperture must reject it without changing driver timeout, history, latest() or independent pressure protection. The local timing is prescribed, not measured AVR TWI latency or a claim that such delay occurs during normal prime. The next test should connect the actual aperture consumer and check this late-success case explicitly.

**Caller inventory (source audit):** the 188 extracted firmware C/C++/assembly sources were searched. The only direct gauge.service call is Commands::serviceStrainGauge (Commands.cpp f0a2101aa8acec9f94ef216ed39f37c7ce53186e, lines 120–123). Its consumers are ordinary periodic actions (line 180), EepromZoneAvr::AvrDevice::service (line 32), and Printer::disableCMPnow(bool wait) (line 696). A consumer at the central service wrapper, immediately after service and before any other foreground work/reentry, covers those paths; do not put it only in loopFeatures or add another destructive consumer. The actual TWI owner does not have a TWI ISR; foreground finishActive calls from ExternalEeprom::writeByte/readWord can complete an already submitted transfer but cannot publish a gauge sample. They cannot intervene between a service return and its immediate consumer unless a new call/reentry is introduced. AVR split-compare, linked foreground scheduling and actual aperture timestamp/lock duration still require separate qualification. The existing Task0032 WarmTwi/linked evidence remains the peripheral timing authority; this small source replay is not a replacement model. Zeroing can change via UI and EEPROM live restore, even if its endpoint value returns to the original; retain a sticky context witness rather than endpoint-only comparison. No shipping code or safety change.

### Actual aperture consumer on that chronology

Follow-up reuses the unchanged existing PrimeAperture.h fc9bf4c36f61eaefdcec95ddd3b3240d8faeb613 and PulseObservation.h 347f5a546930fe2a891ee89ea3f7c47a896b1708, exact locally verified blobs. On each actual gauge service return, call the real aperture consumer immediately, supplying a synthetic coherent constant positive pulse snapshot (1mm/s, 400 steps/mm, illustrative 900..1100um/s band). This isolates event/timestamp behavior, not the actual M3912 motion or the alternative signed E-demand observer. The uint32 clock and uint16 count wrap are covered. Add a fifth directed case with an independently observed context change and restoration before publication. Ordinary three samples qualify, late successful publication and transient context both return Unqualified, and all subsequent five stuck-START failures return Fault. All original bus event/site, sample and history assertions remain. Local runner passes with the same compiler/flags; exact C++ blob 263976fa539bdc9c922321046327fe16794cc280. Stdout:

    Task0043 actual aperture consumer: qualified=3 unqualified=2 faults=5 PASS
    Task0043 actual TWI chronology: starts=10 accepted=5 published=5 failed=5 combined=5 within200ms=4 lateSuccess=1 maxSubmissionToPublishMs=225 PASS

A late but valid sample remains available to the existing driver/pressure protections; only research aperture admission rejects it. The next signed-accounting adapter should reuse this tested event lifecycle, not introduce a second DMS reader or loosen the 200ms cap to match driver successes. A transient context must be witnessed by the actual owner; the artificial context input here is not a proof of all real owner transitions. No production activation, no new threshold. Both local diagnostics are now prepared as one discoverable additional host replay; canonical execution remains open.

## Deferred arithmetic after coherent close/open

The existing DemandObservation already supports copying its small raw state. Before introducing another shipping collector or changing its exact arithmetic, [deferred-demand-snapshot.cpp](research/deferred-demand-snapshot.cpp) tests the simpler conditional strategy: while holding the same owner lock, capture the complete old observer, pending/lead and externally witnessed uninterrupted-context flag; invalidate the live observer and optionally begin the next aperture at that same coherent owner state. Outside the lock, call the unchanged finish arithmetic on the captured copy only. Its result cannot consume or modify the next live observation. Use one consuming foreground owner and an independent true base-count bound, not a plausible modulo result. The copied context describes the closed interval, not continued session eligibility after the boundary; a later pause/stop/reference invalidation must still revoke any reference before its use, independently of this cold arithmetic. The abstract fixture has no IRQ or hardware/timing simulation.

GCC 14.2.0 C++11/O2/Wall/Wextra/Werror/UBSan/no-recover, exact DemandObservation.h blob 890dac0e4a8e1cdd5475d2dbbb8e1242d3dde4e0 and local C++ blob a97901cd77ad67b59ccaba158b9fca4d3e4dc64e. 90 start states x 216 three-effect sequences x 2 context flags = 38,880 cases; mutations include signed lead publication, physical pulse, admitted base step, and invalidation. The immediate finish API is the equivalence comparator (independently proved against physical pin counts by previous tests). Delayed finish equals immediate finish for acceptance and every result field, rejects duplicate decode without altering result, and stays isolated from the freshly started observer and subsequent changes. Next-window positive results independently equal base and physical pulse counts. Local stdout:

    Task0043 deferred snapshot: 38880 cases, 11250 accepted, 27630 rejected; combined close/open, owner changes, duplicate decode PASS; state bytes(host)=12 captured bytes(host)=18

The temporary capture contains a field payload of 16 bytes (11-byte observer payload plus 4 bytes pending/lead plus 1 context byte), actual host sizeof above. AVR layout, stack, lock length, timestamp bracket and ISR resource impact are not established. No second runtime formula or persistent duplicate collector needed by this experiment. Keep the executable diagnostic outside the canonical test directory until its integration decision; do not duplicate the prior finite arithmetic suite. The real actual-motion replay and TWI aperture test still qualify on the active PR. Do not select signed admission or add production hooks until actual q/cadence results and sticky owner context are established.

## Common time bracket and conditional signed-demand evidence

Recovered and rerun after the interrupted conversation. [DemandApertureEvidence.h](../../research/task0043/DemandApertureEvidence.h) composes the existing DemandObservation and RateBand; [PulseObservation.h](../../research/task0043/PulseObservation.h) extracts the existing timestamp enclosure arithmetic, without changing its strict physical-pulse gate. No new runtime driver, reader or admission policy. Describe a closed coherent accounting window outside the owner lock; consume it even on malformed time/context, preserve the caller's result on failure. Return base-rate and signed-net-rate predicates separately, q span and actual time enclosure. Zero and negative net may be described but never satisfy the positive signed rate band. A signed count exceeding the conditional physical edge bound is rejected. This does not bound reverse pulse frequency or ADC weighting, and is not sufficient for pressure learning.

Extend the existing directed actual-TWI/gauge test with an **abstract** independent signed motor effect stream (400 base steps/s, alternating lead 0/3, drain effects), not real Timer0/Timer1 timing. The original strict consumer still receives its original synthetic unidirectional pulse stream; its acceptance is a chronology comparator, NOT acceptance of the reversing stream by the strict pulse gate. Compare exact independent base, net and q extrema on coherent close/open; test duplicate consumption, zero/negative net, impossible short interval and 384 time boundary/wrap cases. Keep every original gauge event, history, late success, transient context and bus fault assertion.

Local GCC C++11/O2/Wall/Wextra/Werror/UBSan/no-recover replay passed twice with identical output SHA256 b9742626c33f19ac620ce6a47c9ddde27ef72daafd416494c13693aa2fafa728. Exact source blobs f79b48fa6192640ff3e9e62882a3deac4102774b, 13e81f2130f17cdce9bf3e09d5b14017179f7e9b, ce4acd4264fa0a69663f45326a49080dfd47bfa1. Actual output:

    Task0043 common time bracket: 384 boundary cases and signed controls PASS
    Task0043 actual bus with synthetic signed demand: both=3 rejected=2 faults=5 reverseWindows=3 PASS
    Task0043 actual aperture consumer: qualified=3 unqualified=2 faults=5 PASS
    Task0043 actual TWI chronology: starts=10 accepted=5 published=5 failed=5 combined=5 within200ms=4 lateSuccess=1 maxSubmissionToPublishMs=225 PASS

The two rejected windows are the late successful conversion and independently witnessed transient context. Five bus faults remain independent. The actual signed motion trace is not yet joined to physical ADC time; the new adapter remains research-only. Need actual context witness, conditioning and exact-image timing/resource proof before any runtime selection.

## Conditional quality-only partial-batch restart

Question raised by first-group coverage: can the existing averaging owner discard an incomplete group without delaying the immediately following conversion, resetting the completed instability budget or extending the existing plateau deadline? [Research overlay and executable test](research/quality-batch-restart.py), [fixture](research/quality-batch-restart.cpp). Use the actual pinned PressureMeasurement.h 67a8861de9a453f301c7e0775565a054df01ca5f in a scratch directory; add only a candidate discardPartialBatchAfter(rejectedStartedAtMs) method to the generated header. It first checks acceptsSample, then reuses existing startBatch(rejectedStartedAtMs,0), preserving attempts and all observed extrema. With the prime's minimum spacing 1ms, this excludes the rejected conversion but permits the new conversion that starts at its publication timestamp, including a combined Published|Started event. Using begin again would reset completed instability attempts; restarting from publication time plus one would skip the combined-event conversion. No shipping API changed.

Independent abstract stream with good, quality-only miss and hard-fault symbols, 9 events, two clock origins (including wrap), 125/195ms period and three fixed deadlines (1000/2000/3000ms). Compare actual average/min/max and exact first/last timestamps/last sequence with the contiguous four-good oracle; never include pre-settle data or mix across a quality miss. Check the original five-completed-unstable-batch budget survives partial resets and terminal states cannot restart. Hard errors and deadline are imposed by the fixture's independent caller. The test stops evaluating a batch after stable or hard failure; it is NOT a proof of post-seal session revocation or of actual quality classification. 236196 sequences = 2*2*3*3^9. Of these 2736 stable, 230964 hard/deadline reject, 2496 still pending at the finite trace end. GCC C++11/O2/Wall/Wextra/Werror/UBSan/no-recover; actual stdout:

    Task0043 quality-batch restart: 236196 sequences, 2736 stable, 230964 hard/deadline rejects; unstable budget preserved PASS

Exact source blobs 370cdef01546052f8f4e8b52c97d50dd48c915e8 / f9a36005ea31892d7d06db4ab494a446700000cd, stdout SHA256 8716c0daa9262e16826eeb802959b18e4eb653eebc670a1af13509d940ad9d5f. Keep this as a conditional experiment: PrimeReference still fails closed on an unqualified required window, no chosen retry or threshold policy. A quality-only miss would require proven uninterrupted session, coherent acquisition, no loss/gap/late observation or owner/thermal/force fault, and an independently classified bounded motion-quality deviation. Do not retry an uncertain observation or reset absolute plateau/session deadlines, do not modify independent pressure protection. Await full actual-motion q/cadence yield before selecting the minimal integration.

## Qualified common-time and signed aperture chronology, #2565/#1001/#1521

Research HEAD [c8a99e8e](https://github.com/Nibbels/Repetier-Firmware/commit/c8a99e8e9db26ff75dff3a74b577e9fcb7a22e27), base 8734b1ac87033f0fb7d714c9305cff805e6e5215, exact tested merge 0fcb0093b9f031e5ef96ccafebaefc96fa316b7f. [Canonical #2565](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47916447950), [native #1001](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47916448110), [supplemental #1521](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47916448148) completed success. Downloaded exact canonical [16104807810](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47916447950/artifacts/16104807810) SHA256 dde62c82b99389ec873d1800e902467274cfdff6aa37717573e35f312127517e and native [16105760520](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47916448110/artifacts/16105760520) SHA256 77ee7ca9973090060a141aa10b59c30770973e60d78ff8be7e8c8d007103ced0. Both summary.json identify that tested SHA and empty failures. Native build-comparison.json SHA256 981891b82d29ca449d3c05e7e52b2184485278666052bc218b9a2161b510223a binds the canonical archive digest and tested merge, all four board differences resolved (574/491/546/557 changed bytes, not native/Arduino literal identity), six negative checks. All four canonical image_sha256 dictionaries match #2560; Flash/SRAM unchanged. No new shipping code linked.

The only changed Task0043 host stdout member versus #2560 is [exact host/task0043-twi-aperture.txt](research/twi-aperture-2565.txt), 395 bytes, SHA256 b9742626c33f19ac620ce6a47c9ddde27ef72daafd416494c13693aa2fafa728, Git blob e6790139f7576a927b037655a646935bf324e397. It exactly matches the local signed/time-bracket replay above. All other eight Task0043 host logs are byte-identical to #2560. Reuse earlier full M3912 stdout and evidence rather than rearchive duplicate logs. The standalone deferred snapshot, first-batch and conditional quality-only restart experiments remain local executable research evidence; canonical green does not separately execute those scripts outside tests. No runtime policy selected. The new two-line staged motion overlay and generalized fixed XY frame witness are successors, not covered by this qualification.

## Real ADC service on a recorded ideal motion chronology (consumer first)

Question: can the already tested event-return gauge and signed E evidence consume actual motion boundaries independently of the 125ms Timer1-aligned diagnostic windows? Use the existing motion replay as the only motion source; no new planner or material simulation. [Standalone trace consumer](../../tests/task0043-staged-adc.cpp) executes the actual generated StrainGauge service and existing MCP342x device fixture, with timestamped coherent S boundaries and ordered completed A (signed demand publication) / Q (independent actual q oracle) effects. No timed real TWI register model here; that chronology was independently qualified above. The consumer requires every preceding motion interval to have the same valid stage, independent uninterrupted owner and positive-base context, then uses the existing common-time/signed-rate helper outside any lock. Verify exact actual base and signed pin counts, exact max q and conservative min q on each described aperture, and reject crossed stages or revocations. Start and publication identities and combined close/open are checked against the actual independent driver effect counts. Clock wrap covered. Illustrative 250ms continuous same-stage time, rate bands from the previous geometry fixture; no claimed pressure conditioning or reference seal.

Local consumer control test only, GCC 14.2.0 C++11/O2/Wall/Wextra/Werror/UBSan/no-recover, exact locally executed C++ blob 763784e17732b40a5b54e4e12b5bd87f2de7003b. Firmware source blobs StrainGauge.cpp 74945b8841736179a3ae230373711f8ff57ca84b, StrainGauge.h bac2f7b9eedc87e5085f299b9f2e35a3e3d9646e, TwiTransfer.h 5a7b065ca2351797e8d3cada13b69a587b30fb1d, RMathBounds.h 5442331a651267ba8019ea8b8bdcc96f5b2f6885; actual device fixture 98408af6e2d0ea2b7919b974d9a92d887ef1d04b, existing event generator 82fcdafecf6d3506cf9bec6bd86ed2515b8a0dca. Abstract 7200ms low/high/low effect sequence with alternating lead 0/1, positive base 210/420/210 steps/s, signed independent output effects and a hidden owner revocation. No actual Timer0 pulse spacing simulated by the control. Exact stdout SHA256 dec8a891bacb7b8c8e7317df1cdcdf429050a01209ad9c35eb706a332132ad07:

    Task0043 staged ADC: stage=1 whole=18 settled=16 both=16 longest=16 reverse=16 maxQSpan=3 PASS
    Task0043 staged ADC: stage=2 whole=17 settled=13 both=13 longest=7 reverse=12 maxQSpan=3 PASS
    Task0043 staged ADC: stage=3 whole=17 settled=15 both=15 longest=15 reverse=15 maxQSpan=3 PASS
    Task0043 staged ADC chronology: visits=7201 starts=56 published=55 combined=55 faults=0 described=52 rejected=3 crossed=3 PASS

This proves the consumer's synthetic controls, not actual stage coverage. The next step is a small trace capture at the existing staged motion effect sites and an invocation from that task-private runner; no duplicate motion execution. The stage trace must preserve every original motion assertion and distinguish publication/trigger timing from actual ADC weighting and bus/AVR latency. No new firmware hook, pressure setting, or runtime admission selected.

### Actual staged-motion trace bridge (prepared)

Keep the successful staged-motion replay's independent pin/debt/geometry assertions and all old window statistics. [Trace bridge](../../tests/task0043-staged-trace.inc) records ordered completed additions at the existing test-only shared pending publication, q at the existing exact compare and post-add oracle sites, and the actual ideal Timer1 foreground boundary including the interval's already independently witnessed stage, cumulative actual base/physical pin counts and owner revocation. Include ordinary/zero-time boundaries; no data from the subsequent first G1. Open a single temporary trace per two-line scenario, close it before the model G1. The original four single-line scenarios remain unchanged. The ADC executable from the preceding local control is compiled using the actual event generator and reads the four captured traces (ordinary comparator, staged complete, staged Play, staged pause). A/Q ordering is exact; only S has an ideal CPU timestamp, because the gauge is serviced at those modeled foreground boundaries, never between internal E effects. This does not claim that every real firmware foreground call occurs at such a boundary or that the real ADC responds instantly. The previous actual register chronology test is retained. Long gaps and zero-time or cross-context observations must reject. No extra production execution path or per-slot field. New actual trace integration is prepared and unexecuted; first inspect #2568 stage output, then run this successor in the next necessary qualification. No physical force, ADC timing, reference seal or shipping runtime conclusion.


## Qualified ADC on the actual ideal stage chronology: #2571/#1007/#1527

Research HEAD [8395e038](https://github.com/Nibbels/Repetier-Firmware/commit/8395e0382c4e024c7439cf8b4e4ea7c555c92b4e), base `c4e6797eb2672cd5628cff16172b283b14e9cec6`, exact tested merge `65e4fe2aeffabc54633571c8f41e9dcc2aa68cd1`. [Canonical #2571](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47934716377), [native #1007](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47934716571), [supplemental #1527](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47934716396) completed success. Downloaded [canonical 16113178495](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47934716377/artifacts/16113178495) SHA256 `bb97e51cb0bab70a057c06b1e9143b8c1d2c2723eb50d2b8da45f786392c0b57`, [native 16114150009](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47934716571/artifacts/16114150009) SHA256 `785e97bb63e9065a748f10ac82bc3fc57c45ec5b2e2722ea645ae6d57540ea37`; all ZIP member CRCs pass, both summary.json tested SHA and empty failures. Native build-comparison.json SHA256 `2224399b4fe094d747640a6231ba931f8a4800ef12fbe90e52a036d52b474d42` binds canonical archive digest and tested merge, all four board differences resolved (515/430/489/562 changed bytes, not literal identity), six negative checks. Since Main changed since #2568, do not assert identical production image vs predecessor. Research production tree is identical to synchronized Main. Exact new host/task0043-motion-context.txt 104002 bytes SHA256 `1750eed71dcbe3f3579d60ed4aa7073ef206712bc1146a364840aa32f626d8f5`; the other eight Task0043 host members byte-identical to #2568. Preserve unique full host member and exact pair/summary/provenance via separately assigned archive work; run links alone are not permanent retention.

| Scenario | Stage | Whole | Settled | Both rate bands | Longest contiguous | With reverse | Max per-window q span (steps) |
|---|---|---:|---:|---:|---:|---:|---:|
| Unchanged feed | Low | 6 | 4 | 0 | 0 | 0 | — |
| Unchanged feed | High | 13 | 11 | 10 | 7 | 10 | 10 |
| Unchanged feed | Anchor | 6 | 4 | 0 | 0 | 0 | — |
| Staged complete | Low | 13 | 11 | 3 | 3 | 3 | 6 |
| Staged complete | High | 13 | 11 | 11 | 11 | 11 | 10 |
| Staged complete | Anchor | 13 | 11 | 7 | 4 | 7 | 6 |
| Staged Play | Low | 13 | 11 | 3 | 3 | 3 | 6 |
| Staged Play | High / Anchor | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | — |
| Staged pause + Play | Low | 3 | 1 | 0 | 0 | 0 | — |
| Staged pause + Play | High / Anchor | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | — |

Chronology oracle visits / starts / published / combined / faults / described / rejected / crossed: unchanged feed 43687/124/123/123/0/25/98/3; staged complete 43687/138/137/137/0/39/98/3; staged Play 29718/85/84/84/0/13/71/2; staged pause + Play 33684/92/91/91/0/3/88/1. All event identities and exact scoped base/signed-pulse and q oracles pass. The original abstract control remains 7201/56/55/55/0/52/3/3, byte-identical control stdout. All previous motion-window results and independent motion/geometry/debt/first-G1/interrupt assertions pass.

**Negative result:** the complete staged trace supplies 4/9/8 both-band windows under the original ideal motion-aligned diagnostic, but only 3/11/7 under actual StrainGauge service on that chronology with the existing ideal device fixture. Longest 3/11/4; no low-stage four-group at this activation phase, even if a quality-only partial-batch restart were allowed. The unchanged-feed and interrupted comparators cannot supply all three stages. This is actual motion source plus gauge state machine replay, NOT real timed bus/ADC weighting, measured AVR foreground latency, physical pressure or material stationarity. All qualified windows have reverse physical pulses, so signed demand still is a conditional proxy. Illustrative bands and 250ms elapsed time unchanged; no threshold or deadline selected. One phase is insufficient to infer how often first vs incidental four-group acquisition would succeed. Next use the prepared phase sweep on the same captured trace; if poor low-stage yield persists, separate base-vs-signed-band rejection and q variation before selecting a geometry or batch-policy change. Do not retry an uncertain observation or extend an absolute deadline.


## Advance zero as independent controlled prime experiment

Owner question 2026-12-08: why not disable Advance during the test? The older pinned conditional owner experiment already includes A0 positive controls, but the actual two-line staged M3912/ADC replay used A100 only. Prioritize a matched A/B actual-source replay before pursuing relaxed net-rate groups or longer stages. [Previous conditional A0 control](adaptive-sense-offset-motion-context.md).

Add a fifth staged scenario with mode 3, identical Low/High/Low stage feed, geometry, nominal E total, fractional E carry, XY origin, real tool selection, actual planner/Timer1/E service, DMS device fixture, 250ms diagnostic elapsed time and original rate bands. The only configured difference is T1 advanceL=0 before the actual tool handoff; the physical E owner must be disabled and no lead/reverse edges may occur in the prime. The existing independent A100 geometry/debt/first-G1/pause/skip and actual effect/ADC oracles remain. A0 has its own independent first G1 at A0 (no inserted drain/reinitialization). Keep every previous scenario and compare both 125 initial activation delays, reporting first and incidental four-window coverage per stage plus the three-stage joint result and distinct offsets. Do not assume a positive yield, and do not infer physical pressure from simulated delivery.

A0 can change nominal-debt admission and timing: it is not equivalent to ignoring an Advance term in a calculation. This is intentionally a test of the actual A0 shipping motion mode, not a second output implementation. If simpler A0 acquisition is robust, assess whether temporarily suppressing Advance only during prime is worthwhile, then separately prove saved configuration, safe all-output handoff and restoration (including skip, pause, stop/fault, first G1). Do not simply flip the live flag while queued/physical E debt exists; the existing configureAdvance contract first waits for AllOutputs. Whether an A0-derived pressure reference transfers to ordinary Advance-enabled printing remains a process-model/physical question. No production modification or selected retry/threshold. Prepared group diagnostic 1a78b3e0 remains pinned for optional later comparison; do not make a larger statistic implementation a prerequisite to this simpler experiment. This A0 variant is prepared with exact source-anchor checks; canonical execution pending.


## Qualified A100 activation-phase sweep: #2577/#1013/#1533

Research HEAD [7e43c274](https://github.com/Nibbels/Repetier-Firmware/commit/7e43c274cb170c62b4cec533e836f5c8c870b80e), base `cb0744968761e38307b045fc9d7a02ebcd038260`, exact tested merge `9b03092e4164286b689e04c41c7082190a650d09`. [Canonical #2577](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47940566336), [native #1013](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47940566668), [supplemental #1533](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47940566545) completed success. Downloaded [canonical 16115717838](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47940566336/artifacts/16115717838), 64137489 bytes SHA256 `d6b9cc8f35d72258972bf5c2e4371b8c26da5c7c0ba8c7101554617206018a33`, [native 16115101969](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47940566668/artifacts/16115101969), 27488326 bytes SHA256 `eb4303f9d9ce4ee8355c50db9e0e527d31af113a88889621ecefd93cfb1f45c9`. All 1730 canonical / 730 native ZIP member CRCs pass, both summary.json tested SHA and empty failures. Native build-comparison.json SHA256 `8f158b71458353ae366b2cd037864f9f11e49948afc788ca67dbf24b69f96dd3` binds exact canonical archive digest and tested merge, all four board differences resolved (515/430/489/562 changed bytes, not literal identity), six negative checks. All four canonical image_sha256 dictionaries match #2571, all four native image_sha256 and ELF hashes match #1007. Only changed Task0043 host member is host/task0043-motion-context.txt, 118836 bytes SHA256 `2ac504e0e455f0b554053d835af794d7a8e9d71c949e4ab57adc5e0dc2176571`; 126 phase rows including the extra abstract control, combined newline-terminated SHA256 `2901a6e042eb2b70ce2615f2cdd8c7854825884e34499635477bc51125ddd587`. Preserve unique full host member and provenance through separate archive work; not duplicated on this branch.

Positive/negative abstract 125-case phase oracles match previously pinned local hashes. Actual full-motion staged trace sweep at 125 initial ADC activation delays (0..124ms) yields the following, no fault phases. These are counts of delay runs, not independent samples or equiprobable physical phases: only 35 distinct firstRequiredUs triples (35/35/31 per individual stage).

| Criterion | Low | High | Anchor | All three in same run |
|---|---:|---:|---:|---:|
| First four required post-elapsed-time windows all both-band | 13 | 73 | 24 | 0 |
| Any contiguous four both-band windows | 78 | 116 | 79 | 54 |
| No contiguous four | 47 | 9 | 46 | 71 |

For Low longest-run histogram (length: count) 1:4, 2:19, 3:24, 4:38, 5:30, 6:4, 7:3, 10:3. For High 3:9, 4:6, 5:9, 6:38, 7:9, 8:9, 10:12, 11:33. For Anchor 1:7, 2:15, 3:24, 4:34, 5:33, 6:6, 7:6. First-required diagnostic uses illustrative >=250ms elapsed since continuous stage start, not complete collector with 1ms minimum spacing. A100 alone does not provide robust simple first-batch acquisition. Even perfect quality-only later-group search could not supply three eligible groups in 71 of 125 modeled runs. This result is an ideal motion/gauge-fixture replay, not real ADC weighting, physical pressure, or proof of the cause of each missed band. No relaxed policy selected. The owner now explicitly prioritizes coarse reference acquisition with clean measurement conditions over reconstructing individual E transients during printing; compare controlled A0 before pursuing further group heuristics.


## Historical two-knot rate-uncertainty sensitivity (2026-12-08)

Question: with the owner's coarse throughput-conditioned Andruck objective, what error can a simple two-knot curve and an approximate E-rate estimate introduce? Reuse the owner-authorized unchanged [historical dataset](research/historical-viscosity-2017/historical_vf_clean.csv) (exact Git blob a4fb9869f5423b20107cf599477dba19e3ad0f3a, 33 curves/1930 points), not invented material values. [Executable diagnostic](research/historical-rate-uncertainty.mjs), [complete deterministic result](research/historical-rate-uncertainty.json). The same pure JS function was executed twice on the exact connector-read CSV; equality and independent linear, decreasing, missing and out-of-support controls passed. CLI wrapper pins the original Git blob. No physical or canonical firmware test in this experiment.

For each historical run choose two actually recorded endpoint values; reject missing/decreasing endpoints, evaluate all strictly interior held-out measured points in the same run. No smoothing or extrapolation. For +/-5/10% hypothetical rate uncertainty retain only points for which the entire interval lies within the measured knot range. The nominal error in each row uses exactly the same retained observations as the worst-case error over the rate interval, computed at the two interval endpoints of the monotone line. The error concerns reported historical digits; a constant zero shift cancels within a curve. Rates 0.75..1.50 match the illustrative current prime fixture; other intervals are sensitivity controls, not selected operating ranges. No extrapolation or physical minimum inferred.

| E interval mm/s | Rate uncertainty | Curves | Supported held-out / all | Nominal MAE / P95 digits | Mean worst / P95 digits | Worst error >=500 digits |
|---|---:|---:|---:|---:|---:|---:|
| 0.75–1.50 | 0% | 25 | 350/350 | 336.44 / 731.07 | 336.44 / 731.07 | 81/350 |
| 0.75–1.50 | 5% | 25 | 325/350 | 357.36 / 738 | 421.96 / 774.92 | 101/325 |
| 0.75–1.50 | 10% | 25 | 275/350 | 394.01 / 756.4 | 523.21 / 863.6 | 139/275 |
| 1.00–1.50 | 0% | 33 | 297/297 | 112.14 / 305.3 | 112.14 / 305.3 | 5/297 |
| 1.00–1.50 | 5% | 33 | 231/297 | 124.3 / 306.4 | 246.78 / 427.21 | 6/231 |
| 1.00–1.50 | 10% | 33 | 165/297 | 134.44 / 308.5 | 379.41 / 557.92 | 20/165 |
| 1.00–2.00 | 0% | 32 | 608/608 | 122.18 / 397 | 122.18 / 397 | 18/608 |
| 1.00–2.00 | 5% | 32 | 544/608 | 128.64 / 398 | 290.53 / 567.5 | 42/544 |
| 1.00–2.00 | 10% | 32 | 448/608 | 135.73 / 440.6 | 454.1 / 778.16 | 136/448 |
| 1.00–2.50 | 0% | 26 | 754/754 | 173.44 / 420.47 | 173.44 / 420.47 | 10/754 |
| 1.00–2.50 | 5% | 26 | 676/754 | 184.5 / 441.4 | 377.13 / 678.59 | 158/676 |
| 1.00–2.50 | 10% | 26 | 598/754 | 189.48 / 448.2 | 569.15 / 942.57 | 358/598 |

Even approximate reference values need a bounded applicability range and an estimate of whether errors materially consume the illustrative +500-digit allowance. The older data include start transients and clogged labels, so errors cannot be treated as expected current-printer accuracy or a safe force limit. This does not select a knot interval, a percentage, a material setting, a rate-error tolerance or a larger observer. The A0 comparison remains first priority; distinguish useful coarse reference from deliberately suppressed Advance before deciding print-time rate witness.


## Conditional zero-gain writer comparison (2026-12-08)

Question: can the prime suppress only the prepared segment lead gain, keeping the configured Advance value and physical owner policy, instead of temporarily changing and restoring both? The actual MotionPlanner.cpp blob 5bc332334fef4aeaefd0f3c936c9f3668f454003 calculates the gain before queue publication. Actual StepExecutor.cpp d2dd1c6cae975f7d9a34a52d1660d198d8929f1d computes the lead from this gain. Do not confuse zero gain with disabled writer: ExtrusionOutput::canChangeDirection holds a single opposite-direction step when Advance mode is enabled. The ordinary configureAdvance path waits for AllOutputs before changing settings; changing the live tool field introduces persistence/UI/stop restoration interactions. A prime-specific prepared gain could avoid these changes if clean measurement conditions are equivalent. No production decision.

[Executable conditional source extraction](research/zero-gain-writer.py) pins actual HAL.cpp/Extruder.h/ExtrusionOutput.h/PhysicalEClock.h from the verified #2577 artifact. Exact tested script Git blob 046586007c6f38c56878c1dff20a8ea236836e8f. C++11/O2/Wall/Wextra/Werror/UBSan/no-recover; actual owner service and timedStep, independent physical forward/reverse count, lead/debt conservation at each compare/admission, ideal Timer0 scheduling. Four initial histories (unknown direction, prior positive, prior negative, drained old 6-step lead), two imposed single-base-pulse periods (1190/595 timer ticks at 250kHz, approximately 0.75/1.5 mm/s with 280 steps/mm). All four histories end with zero debt/lead before the test line. Each 3s line is compared in both configured writer modes; 125 1ms initial ideal aperture phases, 125ms nonoverlapping windows after 250ms. Not actual Timer1, ADC service, guarded linked timing, actual material or physical settling.

All 8 paired runs, 21,008 compared windows, have identical counts and both in the illustrative rate band (zero reverse edges on each line). The first pulse can be delayed by exactly one imposed base period when the previous direction is unknown or negative and enabled writer has zero gain; after positive prehistory first delay equals disabled mode. Delays measured in this ideal Timer0 model, not AVR latency bounds. Independent isolated-reversal negative control: after negative prehistory the single positive step stays pending in enabled mode, disabled mode emits it, drain delivers it in both. Old lead release explicitly checked, cooldown completes; no ignored debt. [Exact local stdout](research/zero-gain-writer.txt) SHA256 48cee7f44765257f5c42bdc7e4b5528fe1bc489df58989ae870b993e89881150. This conditional result supports comparing a prime-local zero prepared gain with full A0 using the existing actual motion and ADC fixture, without changing global configured mode; not proof of their equivalence for all prime scenarios. Preserve A100/A0 and pause/skip/first-G1 oracles. Separately prove entry old-lead/debt clearance and terminal behavior; do not make a new global policy, longer blocking mask, or settings transaction. No hardware authorization.


## Prepared actual-source prime-local zero gain experiment

The conditional actual E-owner comparison above motivates an additional private replay mode 4. The overlay modifies a scratch MotionPlanner.cpp, retains the existing numeric checks and forces the prepared gain to zero only on queued moves while M3912 is active. Each published prime slot is independently checked to have zero gain. The configured T1 advanceL remains 100 and physical writer remains enabled throughout, including first model G1. The entry wait in the scratch StartLine uses the existing AllOutputs contract before entering prime; exit retains existing QueueAndZ because no output-mode restoration is needed. No new runtime mode switch, persistent field, or production mutation. The fixture's original prehistory already drains: do not claim new old-debt/terminal-path proof from that prehistory.

Reuse the canonical start-line-motion fixture for complete, Play and full pause/held-resume/Play mode-4 cases; retain all older A100/A0 cases. Independent prime XY/E/debt/fractional carry/first model G1 assertions remain, the new complete/Play additionally require zero lead changes/reverse edges; pause intentionally retracts, so do not forbid direct reverse edges there. Compare actual zero-gain ideal trace through the same gauge consumer at 125 initial activation delays; report same first/any groups and distinct offsets. Do not select this mode until its actual replay is qualified and entry debt, admission rechecks, interruptions and fault/terminal behavior have appropriate witnesses. The candidate is prepared, not executed or shipped. Existing gain/debt behavior outside prime unchanged by construction in the overlay; exact linked proof still separate. This may eliminate the need for any temporary global Advance setting or restoration transaction.


## Bounded Andruck allowance versus outlet resistance (synthetic feasibility)

Reuse the previously pinned [operator envelope input](research/adaptive-sense-offset-envelope.json), Git blob 1bafc08ed817b90a2dd979f43638ad09f1c07ec6, its invented Flex/PLA/PETG-like coefficients, manual gap 70um, pitch .4mm, area .04mm2, thin-gap exponent 2 and ideal obround closure formula. [New diagnostic](research/adaptive-sense-offset-andruck.mjs) and [complete column-labelled data](research/adaptive-sense-offset-andruck.json). Pure JS function evaluated twice with identical results, independent Flex infeasibility, hidden slip and equal-reference/different-outlet controls pass. This is **static feasibility**, not measured material laws, a dynamic controller result, protection timing or a settings recommendation.

Reference F_ref(q)=Ffree*q+K*q^.7*(.1/.35)^2 at illustrative prime gap .35mm; print force F(h)=Ffree*q_actual+clog+K*q_actual^.7*outlet*(.1/h)^2. Same q can have a different outlet scale independent of prime. Compare absolute P, min(P,F_ref+500), min(P,1.5*F_ref) and min(P,F_ref*(1+500/F_ref(1))) (matched at nominal q=1 to additive). If F_ref>=P, no reference at this rate; use P fallback for every candidate. A reference below P is only analytically eligible, not proof of safe dynamic acquisition. For q=.5/1/1.5/2, area multiplier 1/1.25, outlet .5/1/2, actual delivery 1/.6, added clog 0/500 digits, each model/policy solves ideal minimum nonnegative lift from manual gap. No finite solution when free+clog>=limit; otherwise compare required gap to ideal closure maximum. No approach allowed, no arbitrary 100um target. Model values deliberately not selected machine defaults. 1152 rows (288 distinct plant combinations x four policies).

Full-delivery, unclogged subset (24 equally weighted synthetic cases per material/policy):

| Model | Limit | Compatible | Closure conflict | No finite lift | No-reference fallback |
|---|---|---:|---:|---:|---:|
| Flex | absolute | 12/24 | 0 | 12 | 12 |
| Flex | add500 | 12/24 | 0 | 12 | 12 |
| Flex | relative150 | 12/24 | 0 | 12 | 12 |
| Flex | relativeMatched | 12/24 | 0 | 12 | 12 |
| PLA | absolute | 14/24 | 4 | 6 | 6 |
| PLA | add500 | 13/24 | 5 | 6 | 6 |
| PLA | relative150 | 12/24 | 6 | 6 | 6 |
| PLA | relativeMatched | 12/24 | 6 | 6 | 6 |
| PETG | absolute | 12/24 | 0 | 12 | 12 |
| PETG | add500 | 9/24 | 3 | 12 | 12 |
| PETG | relative150 | 12/24 | 0 | 12 | 12 |
| PETG | relativeMatched | 8/24 | 4 | 12 | 12 |

The independently checked paired PETG-like q=1 cases with the same prime reference and additive allowance but outlet scale .5 vs 2 require different opening; the same Andruck allowance is not a universal geometric setpoint. Flex-like q=1.5: reference alone already exceeds the synthetic absolute ceiling; no reference and no finite clearance solution under that force limit. Flex-like hidden delivery .6 may report low force yet lack bead closure already at manual gap. Preserve absolute ceiling, no-reference fallback and no permission to approach. Neither policy can be declared preferable simply from the counts: tighter allowance trades force reduction against closure, and the unknown actual material/outlet coefficient is central. Next compare time-domain overload responses only after choosing the simplest supported rate witness. No production modification or selected pressure/relative setting.


## Prepared coarse active-slot rate sensitivity diagnostic

Question: can an existing foreground coherent snapshot of active queued slot delta[E]/delta[primary], already armed primary interval and positive deposition context estimate the mean effective E velocity accurately enough for a coarse force reference? Do not use nominal fullSpeed alone, nor add an unconditional pulse counter by default. For fixed zero ECMP and admitted single slots, the instantaneous proxy in E steps/clock is e/(primary*armedPeriod). The existing actual independent base/ECMP count remains the oracle, not a proposed runtime accumulator. Nonzero ECMP, partial/clipped/packed/guarded/retry execution, service delays, context revocations and model-deposition load classes require separate evidence before production selection.

[Prepared host-only analyzer](../../research/task0043/rate-snapshot-oracle.py), locally executed exact Git blob afc2d7c47816af3791980775fe59b9b424f257f2. It builds independent same-stage actual windows of nominal 125/500/1000ms after an illustrative 250ms continuous stage; no stitching gaps or counting missing snapshots as zero. Evaluate dense per-boundary comparison and sampled hold at 10/25/50/125ms, 16 equally spaced initial grid phases, actual available foreground boundary at/after due. Sample uses existing armed period rather than oracle actual duration. Score only independently valid motion windows; runtime ability to witness the entire scope is NOT supplied by this diagnostic. Use independent base count and report rejects/errors (not assume positive coverage). Local abstract controls: dense exact integral over complete segments, constant rate sparse exact, alternate 1/10 and 9/10 E/primary every 10ms with 20ms sampling aliases to low, causing 80% error in each 500ms window even with uninterrupted motion. Gap and missing snapshot controls pass. This does not predict actual printer error; preserve counterexample and evaluate actual staged trace before choosing sampling cadence or new hot-path state. Actual-source trace wiring still to be prepared; no new runtime observer or pressure policy.


## Prepared actual rate-trace wiring

On the same existing ideal motion dispatches, capture pre-interval active-slot E/primary counts, already armed primary interval and snapshot gate; after the actual interval append its independently verified stage and observed base/ECMP count deltas. Emit separate rate-2/3/4.txt scratch records for complete A100, A0 and prime-local-zero-gain scenarios. Fixed zero ECMP is asserted; no per-step runtime state or change to the original A/Q/S ADC trace schema. The analyzer compares only independently qualified continuous same-stage windows, so its error figures would be conditional rate-estimation evidence rather than proof of a runtime admission gate. Record exact scratch trace digests and complete summary stdout, retain prior oracles. No claim of preserving raw scratch traces in CI artifact. Local analyzer's abstract controls are already tested; the actual trace wiring is prepared and unexecuted. Broader print-time flow/ECMP/short-path service timing remains open. No selected sampling interval or force threshold.


## Qualified full A0 comparison: #2579/#1015/#1535

Research HEAD [7423d877](https://github.com/Nibbels/Repetier-Firmware/commit/7423d87783d3ce21b91420b1087b465bb7e42417), base `765f87f40875cb75588b22bd314f3456c5c9c89a`, exact tested merge `3a5ae65308a9019398aa5f942fe30d9e169bb166`. [Canonical #2579](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47944307752), [native #1015](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47944308000), [supplemental #1535](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47944307713) all completed success. Downloaded [canonical 16117231909](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47944307752/artifacts/16117231909), 64139985 bytes SHA256 `acb03559fb7e483994ec3d3a9b22d9170de97e98ff38cdb80221c2b55f018993`, [native 16118400316](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47944308000/artifacts/16118400316), 27488180 bytes SHA256 `6644ad5be8e3ee984eaf7b22fff422ab1ef1f6360507d460bff42966f84d7d91`. All 1730/730 ZIP members CRC-verified, exact summary.sha and empty failures. Native build-comparison.json 8343 bytes SHA256 `74881220509def0cade4222064c15c6d41c3b6affae655b3002b5ad33d4db066` binds canonical archive digest and tested merge, all four board differences resolved (515/430/489/562 changed bytes, not literal identity), six negative checks. Native comparison's nativeSha256 identifies its pre-comparison input, not final archive ZIP digest. All four canonical/native image_sha256 dictionaries match predecessor; independently compared all 20/13 common .elf/.hex/.bin files byte-identical to #2577/#1013. Eight other Task0043 host members unchanged. New host/task0043-motion-context.txt 160787 bytes SHA256 `de2c13075392aa7b3082e6e77728dcb8af6343e9839e0678e91a62ae3a7f19ce`; full A0 125 phase rows newline-terminated SHA256 `4e46a013771593e6fd30e3b75e99676d426fcdc060c449abb0008c08dfab0f7d`. Preserve unique full host member and companion provenance in archive worker's scope; do not duplicate large artifacts.

| Criterion | A100 | A0 |
|---|---:|---:|
| Initial activation delays | 125 | 125 |
| Distinct first-trigger offset triples | 35 | 42 |
| All first required four in all stages | 0 | 125 |
| Any four in all stages | 54 | 125 |
| Fault phases | 0 | 0 |
| Initial phase both-band Low/High/Anchor | 3/11/7 | 11/11/11 |
| Initial phase longest Low/High/Anchor | 3/11/4 | 11/11/11 |

All 125 A0 rows independently parsed with delay 0..124, first=4/4/4 and longest at least four, zero faults. Longest ranges across A0 phases 11..12 / 10..11 / 11..12. Actual A0 initial ADC: 43684 visits, 138 starts, 137 published, 137 combined, zero faults, 39 described/98 rejected/3 crossed. Stage whole=13/13/13, elapsed-settled=11/11/11, all both-band, reverse=0, qSpan=2 each. Ideal motion-only stage whole 14/13/13, settled/both/longest 12/11/11, qSpan 2. A0 actual low/high primary cadence 1197..1198/2396..2397, ideal periods 13356..13362/6676..6677 CPU clocks. Complete prime independent total 803 published moves, motor XY=2400,4800 with fixed T1 origin, 5936 forward, no reverse/lead/debt. First model G1 A0 exact 283 base/forward, no reverse, gain=0, same geometry and final XY, fractional carry retained. Previous A100 and interruption/first-G1 oracles unchanged.

**Decision:** the full A0 control removes the initial-phase yield failure in this fixture; pursue simple first required acquisition, defer quality-only partial restart and aggregate signed-rate policy, retain their historical witnesses. This is ideal actual-source motion/gauge-fixture evidence, not physical pressure stationarity, real ADC weighting, exact PressureMeasurement settle+spacing, real foreground/AVR timing, actual printed material or proof of a safe temporary production setting. The alternative prime-local zero prepared gain may preserve configured writer without a restoration transaction; its full replay and admission/terminal/old-debt proof remain open. No new firmware setting, pressure threshold or hardware authorization.


## Qualified prime-local zero gain and rate trace: #2581/#1017/#1537

Research HEAD [9708d6b4](https://github.com/Nibbels/Repetier-Firmware/commit/9708d6b47074f508f359997e88d02c0b5bd9cbbe), base `fa934a382184848449d227790cd115b367792a0a`, exact tested merge `0ee3be8d6357c532efb5842b11af799b716c7059`. [Canonical #2581](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47949218322), [native #1017](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47949218336), [supplemental #1537](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47949218308) success. Independently downloaded [16120627422](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47949218322/artifacts/16120627422) 64143923 bytes SHA256 `9fd4de9b88326ae55c0addfe730b3ef094936da37fafacf0a4dc6af83db9def8` and [16118489597](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47949218336/artifacts/16118489597) 27488269 bytes SHA256 `715545b18daa8a4239c99edd40f8802e6fee54ea3696ebbbd60e6907e2994f91`; 1730/730 members CRC-good, exact summary SHA and empty failures. Native comparison SHA256 `81da2d4f589cc9580b26bd6d87ee711d8b44805abdd1021607c6eea516bc2f14` binds canonical archive and tested merge, all four board differences resolved (515/430/489/562 changed bytes, not literal equivalence), six negative checks. All 20/13 common .elf/.hex/.bin files byte-identical to #2579/#1015; eight other Task0043 host logs unchanged. Unique host/task0043-motion-context.txt 253715 bytes SHA256 `3392d82a9709d8866ccf7eb8dba8a5f076b9c65051d140c81b8d1f02fa43f74b`. Archive this member and provenance, not another full binary duplication.

| Criterion | A100 | A0 | A100 writer, prime-local zero gain (mode 4) |
|---|---:|---:|---:|
| Initial activation delays | 125 | 125 | 125 |
| Distinct offset triples | 35 | 42 | 35 |
| First four in all stages | 0 | 125 | 125 |
| Any four in all stages | 54 | 125 | 125 |
| Fault phases | 0 | 0 | 0 |
| Phase 0 both-band Low/High/Anchor | 3/11/7 | 11/11/11 | 11/11/11 |
| Phase 0 longest Low/High/Anchor | 3/11/4 | 11/11/11 | 11/11/11 |

125 newline-terminated phase rows per mode SHA256: A100 `e1d3d22a1f38bdf5ae26ab6f10b286b8ed66ced00264f29ec246f941c7003b49`, A0 `4e46a013771593e6fd30e3b75e99676d426fcdc060c449abb0008c08dfab0f7d`, mode 4 `9d75c399b0cd9599ba3ea9eec0386ff6ecb7a66eec09dbd4cae52f8e116410d7`. Mode-4 full: 43687 visits, 138 starts, 137 published/combined, 39 described/98 rejected/3 crossed; 13/13/13 whole, 11/11/11 elapsed-settled/both/longest, no reverse, qSpan2 each. Complete 803 published moves, 5936 expected/delivered E, debt0 lead0, first normal G1 gain177, 290 forward/7 reverse, net283, predrain284 debt -1. Play and pause/Play each 482 moves, 3562 E debt0 lead0, first G1 gain391, 297/14 net283; independent geometry and pause/return tests passed. Play low-only 11 both-band windows; pause low-only 1; neither can form the full three-stage reference. Entry old lead/debt not yet separately challenged: prehistory of this fixture is drained. No actual Z/force or hardware measurement. Prefer mode 4 for further prototype: only prepared gain zero in prime, configured writer remains enabled, AllOutputs at entry, ordinary QueueAndZ at exit, no restore transaction. Qualification of old-lead/debt/terminal and separate production ownership still open.

### Actual sampled rate sensitivity

Rate sidecar hashes: A100 and mode 4 identical `a8b9c8bf5311b0aec6be84c9a529658582e647d7608e35c7ec9fb3a2a6463398`; A0 `2e71955c90ebcd793ab56f496c82e189af912b85e4f67b63f60ddd290ac9f2e2`. Hashes and full diagnostic stdout preserved; scratch sidecars not themselves in artifact. Mode-4 observed mean absolute/max absolute error (%) in independently valid continuous, zero-ECMP staged motion windows:

| Sampling cadence | 125 ms | 500 ms | 1000 ms |
|---|---:|---:|---:|
| Dense oracle visits | 1.0858 / 3.5314 | 0.2250 / 0.6708 | 0.2279 / 0.3873 |
| 10 ms | 1.2998 / 4.9268 | 0.3704 / 1.1900 | 0.2470 / 0.6235 |
| 25 ms | 1.8149 / 6.8811 | 1.1081 / 2.8288 | 1.1088 / 2.6727 |
| 50 ms | 2.8725 / 10.7241 | 1.2704 / 3.4918 | 1.1199 / 2.3787 |
| 125 ms | 5.2615 / 13.9068 | 3.5973 / 8.1203 | 2.8317 / 6.2105 |

Dense 36/9/3 and sampled 576/144/48 windows per mode, sampled 16 initial phases, zero rejects within independently eligible windows. A0 at 500 ms, 25/50 ms cadence: 1.1203/1.2581% mean, 2.6170/3.4694% max. This is ideal fixture sampling of active-slot ratio and actual armed primary period; not measured foreground latency, ECMP, arbitrary short-slot alias, true melt throughput or force. Retain the synthetic alias negative control and eventually qualify mixed model-deposition paths, with no unconditional per-step writer or cadence choice now. First complete the real collector on the same captured ADC chronology. 


## Prepared staged real collector chronology

[Adapter and replay 9f651c23](https://github.com/Nibbels/Repetier-Firmware/commit/9f651c23e85078213016f95872649fa14b19362c), qualification pending. This consumes the **same** real-source ideal motion chronology and actual gauge state-machine events, no second motion simulation or production changes. Only fixture digits change for the new optional collector mode: ordinary/low 600, high 1000, repeated low 610, assigned at each trigger; synthetic, not measured force or evidence of conditioning. Old gauge/demand/phase counters remain, abstract phase oracle still uses its original raw sequence. Independent integer rate-band check now uses actual base and signed pin counts with the known +/-4 us clock bracket, in addition to existing debt/pulse/geometry/continuous-context checks.

Start once at first actual admitted Low boundary with a ready baseline; real PressureMeasurement settles 250 ms plus its actual minimum spacing 1 ms. The caller observes owner generation, continuous label and actual qualified closed aperture on every gauge visit. Close old conversion before opening a new one in a combined event. For this fixed constant-digit fixture, independent expected collector transition counts the first four distinct eligible publications, not polls; no later-group search or stage restart. Low/high knots at 750/1500 um/s, repeat anchor at 750; estimate 1125=800 only if sealed, refuse extrapolation and preserve output on rejection. Between completed stages a normal unlabeled transition is allowed, but lost context/ordering or interruption during measurement invalidates. Check force even before settling; a late overload while still in this test prime invalidates via external prime lifecycle contract, not a change to the collector's Ready-state behavior during printing.

Evaluate all 125 activation delays for each of A100, A0, mode 4 on the existing traces, with both old phase summary and new ready/sealed/accepted/reason output. Do not equate four eligible diagnostic windows to successful collector readiness: measured qualification result still open. Explicit controls reuse actual wrong-rate/Play/pause traces, plus identical complete mode-4 trace with repeat low 700 (reject after all 12 samples), early overload 2800 (reject before first eligible sample), and test-injected context revocation after seal (no usable estimate). Existing combined replay retains its independent real ADC disconnection/recovery, event-gap, zero-offset and owner-inhibit controls. This new chronology does not inject a separate bus fault, establish physical material settling, guarantee uninterrupted real foreground service, or prove complete runtime session identity across tool/job/terminal boundaries; those obligations remain. No numeric settings selected, no changes to protection, hardware or production authorization.


## Qualified complete staged collector: #2582/#1018/#1538

Research HEAD [fff732dc](https://github.com/Nibbels/Repetier-Firmware/commit/fff732dc6b0052f98c855f66c978128969b0ea3b), base fa934a382184848449d227790cd115b367792a0a, exact tested merge 71c19b8f9c37b19d55854d1073bcba61c3f72a22. [Canonical #2582](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47999429841), [native #1018](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47999430298), [supplemental #1538](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47999429933) all completed success. Downloaded [canonical 16140759069](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47999429841/artifacts/16140759069), 64145463 bytes SHA256 `db5d5e8db3439c233c6c3008d41b95a685ace319f21100d02775d8cdb3e57852`; [native 16141293638](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47999430298/artifacts/16141293638), 27488183 bytes SHA256 `f700019bf0122fc9aea8ebcb9878ddceb166da4c02863b1b39fc804ccb301f57`. Full 1730/730 ZIP CRC, exact summary.sha and empty failures. Native build-comparison.json 8343 bytes SHA256 `3b913369d8866fbdc31fdd59369124ab7e8ddb11185229ad6d5b28cf7ce336c8`, exact canonical digest/tested merge, all four board differences resolved (515/430/489/562 changed bytes, not literal equivalence), six negative checks. Native comparison's nativeSha256 identifies pre-comparison input, not final archive. Against #2581/#1017 all 20/13 common .elf/.hex/.bin files differ: specifically each recovery-text.bin in both modes has unchanged length and exactly one changed byte in M115 COMPILED string (Dec 7 -> Dec 8) at RF1000 5007, RF2000 7397, RF2000v2 7399, X44 9156. No claim of literal binary identity. Repetier source tree unchanged. Eight other Task0043 host logs byte-identical. Unique host/task0043-motion-context.txt 294401 bytes SHA256 `6e53aecbfc3df11d543d992c701dcb76b658d10f21ed64b073dab221de69bf4c`; retain member and exact archive provenance, including build-date image distinction, in archive scope.

Independent parse all 375 delay rows 0..124 per mode, previous three phase-row hashes unchanged. Actual reference ready/sealed: ordinary A100 0/0 (125 aperture failures), full A0 125/125, prime-local zero gain 125/125. Each successful case accepted 4/4/4, two actual knots (750,600) and (1500,1000), midpoint (1125,800), repeat anchor 610, no extrapolation. New collector row hashes (newline terminated): A100 `efefb8faaf8babeb6631e0959f9cd622c20d1d0a9862d457a87fdfc2a58849cc`; A0 and mode 4 both `983359869b55df592d56af402dd078e8b77c796af2ba351b927424e18cee4bb5`. A100 rejects: 114 during low (77/9/6/22 after 0/1/2/3 samples), 5 during high (4/0/0), 6 during anchor (four 4/4/0, two 4/4/2). All eight negative controls rejected: wrong-rate and interrupted A100 (0/0/0), mode-4 Play (4/0/0), mode-4 pause/Play (1/0/0), bad anchor (4/4/4, not sealed), early overload (0/0/0), post-seal revoke (4/4/4, sealed then no estimate). No new physical force measurement, actual collector uses explicitly synthetic constant digits. Retain prior independent ADC fault/gap/zero/inhibit tests and all phase oracles.

## Prepared old-E-debt entry test

Next question: can the prime-local zero-gain candidate enter with genuine outstanding E-owner balance and old lead, rather than only the already-drained prehistory? Add three separate mode-4 invocations retaining original cases and all first-G1/geometry/carry/debt assertions. The genuine old G1 produces the prior fractional carry; a test-only old-owner seed uses actual setLeadSteps(6), ideal Timer0 service to emit six forward steps, then admits +5/+7/-5 nominal old steps via the actual owner without further service. This is a deliberately constructed owner boundary, not a prior queued planner trajectory. The new mode-4 AllOutputs wait must settle lead and exact old debt -1/+1/-11 before any prime admission. The independent physical pin count, E balance and no-discard assertion run at the actual pre-runPrepared boundary after original admission rechecks. Only then begin the prime observer, with unchanged mode/settings and original fractional carry. No extra ADC phase sweep for these cases; existing mode-4 traces unchanged. No direct mutation of private debt fields or fake drain. Qualification pending; terminal interruption during entry remains separate.


## Two-knot reference: time-weighted arithmetic and limits (synthetic)

Question: can the current two-knot reference evaluate one expected force per slow time window rather than interpolate on every observation? Within a single affine segment and strictly positive weights, the exact identity mean_w(F_ref(v_i)) = F_ref(mean_w(v_i)) holds. This is purely arithmetic, not a proof of matching melt/ADC delay or a reason to admit arbitrary motion. Every constituent observation still needs supported rate, eligible context and known duration; do not average unsupported observations into the valid knot range.

[Reproducible diagnostic](research/two-knot-time-weighting.mjs), [exact output](research/two-knot-time-weighting.json). Same pure JS function executed twice with identical results, independent integer weighted sum versus rational interpolation, and actual PrimeReference's integer truncation reproduced as an arithmetic comparator (not executed production code). For an illustrative max 2000 ms window, rate <=65535 um/s, sum(v*dt)+half weight <=131071000, fits uint32. Nearest rounded mean rate then existing signed interpolation differs from exact affine weighted mean by at most |F_hi-F_lo|/(2*(v_hi-v_lo))+1 digits (quantization and truncation). This is derived arithmetic, not measurement error or a chosen window. The actual collector's supported domain restricts knot spacing <=32767 and same-polarity nondecreasing magnitude. For fixture knots 750/1500 um/s, 600/1000 digits the bound is 1.2667 digits; 95256 paired-input sign/time cases maximum 1.1984 digits. 50000 deterministic additional domain cases pass; explicit steep spacing=1, delta=32767 case has 16383.5-digit rounding error. Do not treat integer-rate rounding as universally negligible or select a general tolerance from the fixture.

Independent counterexamples: rates 500/1750 with equal duration have mean 1125 but both outside measured 750..1500 support; reject adaptive reference for that window, do not hide missing support. Three knots 750/1125/1500 at 600/700/1400 digits: equal end-rate exposure has reference mean 1000 vs reference at mean 700 (300-digit difference); affine shortcut is valid only within one segment or exactly linear knots. Absolute ceiling P=1500, additive 500, equal exposure with reference 600/1400: mean instantaneous min(P,F_ref+500)=1300 vs min(P,mean F_ref+500)=1500; 1400 observed mean triggers the former but not latter. These are different policies, not interchangeable operations. Keep an independent absolute ceiling and fast protection unchanged, explicitly decide whether to test time-weighted residual plus absolute load or time-weighted clipped threshold. Do not use a zero/reference-relative threshold to infer gap or authorize approach. For no reference support or reference alone at/above absolute ceiling, distinguish unavailable vs no headroom, preserve bounded absolute-only fallback and diagnosis; no automatic change to P or speed/flow here. Next choose a simple supported-window policy and compare on identical fresh observations; acquisition, context and timing remain separate. No runtime change or selected controller.


## Slow one-sided Andruck: matched observations and bounded dynamic comparison

Question: does a throughput-conditioned allowance improve force exposure without sacrificing ideal bead closure, at identical time filter, positive increment, cap and settle contract? [Input](research/adaptive-sense-offset-andruck.json) blob 7b0a6ba74713c246ac1a8e537a65d36d05d908a8, [executable](research/andruck-time-comparison.mjs), [complete results](research/andruck-time-comparison.json). Two identical evaluations of the pure JS study, explicit duplicate, gap, invalid, unsettled, epoch, fallback and clipping-order controls. 486 matched exogenous cases, 2430 closed-loop cases; distinct open-loop comparison supplies identical measured inputs to every policy. Synthetic coefficients from the prior envelope, not historical measurements, current machine calibration or linked firmware.

Compare absolute-only P, min(P,mean F_ref+500), min(P,1.5*mean F_ref), matched relative multiplier 1+500/F_ref(1), and mean of instantaneous clipped additive limits. Two-knot q=.5/1 reference from prior finite-gap .35mm model, both knots below P required, whole-block absolute-only fallback if any constituent unsupported; no extrapolation. A modeled context change invalidates reference permanently. 25ms step, 125ms boxcar, 25ms read delay, lag .2/.8s, +4um proposal capped 30um, 25um/s quantized positive Z follower, require applied settlement plus 250ms. Blocks 500/1000/2000ms; never bridge interrupted windows. Eight 100mm lanes at 10/40/80mm/s, 400ms travel, variable flow/area/outlet, ridge, clog, slip, dropped observations, unsupported rate and lost reference. Exact commanded q in model, not proven delivery/real rate estimate. Force lag not explicitly matched by reference filter; this is a stress case, not a selected estimator. No independent protection, DigitFlow, actual legacy source, motion or thermal safety model; all numbers are illustrative comparisons, not defaults. Normal subset uniform/variable/ridge/outlet, 72 equally weighted cases per policy/window. Excess is distance-weighted positive amount above P; closure is ideal obround proxy, not real adhesion.

| Policy | Window ms | Over-P distance % | Mean excess digits | Ideal unclosed distance % | Mean lift um | No decision |
|---|---:|---:|---:|---:|---:|---:|
| absolute | 500 | 1.564 | 1.32 | 0 | 0.598 | 0/72 |
| absolute | 1000 | 2.303 | 2.638 | 0 | 0.435 | 24/72 |
| absolute | 2000 | 3.075 | 3.397 | 0 | 0.299 | 24/72 |
| add500 | 500 | 0.81 | 0.935 | 0 | 7.401 | 0/72 |
| add500 | 1000 | 1.654 | 2.33 | 0 | 5.518 | 24/72 |
| add500 | 2000 | 1.968 | 2.849 | 0 | 4.49 | 24/72 |
| relative150 | 500 | 0.727 | 0.86 | 0 | 8.173 | 0/72 |
| relative150 | 1000 | 1.653 | 2.329 | 0 | 5.697 | 24/72 |
| relative150 | 2000 | 1.968 | 2.849 | 0 | 4.283 | 24/72 |
| relativeMatched | 500 | 0.727 | 0.86 | 0 | 10.255 | 0/72 |
| relativeMatched | 1000 | 1.623 | 2.326 | 0 | 7.413 | 24/72 |
| relativeMatched | 2000 | 1.945 | 2.846 | 0 | 6.327 | 24/72 |
| addClipped | 500 | 0.81 | 0.935 | 0 | 7.401 | 0/72 |
| addClipped | 1000 | 1.654 | 2.33 | 0 | 5.518 | 24/72 |
| addClipped | 2000 | 1.968 | 2.849 | 0 | 4.49 | 24/72 |

Interpret separately the same-input decision counts and closed-loop feedback. No claim that model frequencies equal real print probabilities. Longer nonoverlapping blocks can lose all coverage on short fast lanes; tighter force limits can lose closure while reducing excess force. No selected regulator, speed change or numeric settings. Next compare the actual old controller with a minimal fresh-window prototype using exactly shared source observations; do not extend spatial or path complexity without measured necessity.


## Qualified old E-debt entry: #2584/#1020/#1540

Research HEAD [1fa4d1dd](https://github.com/Nibbels/Repetier-Firmware/commit/1fa4d1dd27875577262a69d22225489b643a3688), base fa934a382184848449d227790cd115b367792a0a, exact tested merge 993fe6c360fc18e4dc91c5012518d17f713a2b5e. [Canonical #2584](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48003572185), [native #1020](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48003572157), [supplemental #1540](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48003572179) completed success. Downloaded canonical [16143274973](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48003572185/artifacts/16143274973) 64146497 bytes SHA256 `12a7d0d09b598485dfc24cc25b21a38faa22ac855ea115525a6ca02a7d0135a7`, native [16144508390](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48003572157/artifacts/16144508390) 27488295 bytes SHA256 `1692eb7175ec89a054714267f33ff1e16311e274e319af5931842b363b70a709`. Both archives full 1730/730 member CRC verified, embedded exact merge and empty failures. Native build-comparison.json 8343 bytes SHA256 `4ba61792405ece1bf70ce8350cf6f406ac9b8c28e5a1f52ac8098ebf384891d5`, binds canonical digest and exact merge, all four board differences resolved (515/430/489/562 changed bytes, not literal equivalence between build modes), six negative checks. Compared every common .elf/.hex/.bin member 20/13 with #2582/#1018, all byte-identical across revision. Eight other Task0043 host logs unchanged. Unique changed host/task0043-motion-context.txt 374171 bytes SHA256 `c8208ec868e677e10a789a2c2f5c8d07ccce41dbc9a71d43a48149e2f00e52fa`; retain member and exact artifact provenance in separate archive scope. All 376 previous phase rows (including abstract control), 375 collector rows, three rate trace digests and 135 rate snapshot rows identical.

Three new independent owner-entry cases pass: pending +5/+7/-5 with old lead six physically emitted, then actual AllOutputs wait releases -1/+1/-11 before new prime admission, exact physical delivered total 9/11/-1 including earlier four-step G1. Each retains original logical E and .375 fractional carry, no discard, no new gain change, 803 prime moves, 5936 delivered E, zero debt and peak lead, then model G1 290 forward/7 reverse, net283, gain177, first G1 peak lead7, final motor XY 12800/9760. These are owner-boundary seeds, not three actual preceding planned mixed trajectories; no separate phase sweep for seeded cases. Ordinary mode4 collector still Ready 125/125. Terminal interruption/revalidation while the wait pumps foreground remain open. No shipping change or physical force result.

### Dynamic model disposition

The saved model has identical closed-loop rows and common-input counts for additive and clipped-additive variants across its tested support/plant values. This does not invalidate the explicit clipping-order counterexample outside these conditions. Prefer one simple additive time-window comparison next, not both clipping implementations. Across all 162 synthetic cases per 500ms policy: P-only/additive/150% mean over-P distance 4.084/3.324/3.006%, mean lift 1.724/8.011/8.059um, ideal unclosed 5.556% in each (hidden slip remains); summed additional lift during the 18 clog cases 224/332/354um, respectively. Tighter residual policy raises even when internal restriction is the hidden cause. Do not select the +500 or 150% examples as defaults or equate reduced over-P exposure with correct gap. Use exact old source and shared streams next; retain all unique controls.


## Actual legacy arithmetic versus fresh-window diagnostic

Question: separate the effect of repeated cached ADC values from the choice of absolute or reference-conditioned threshold. [Host replay](../../tests/task0043-fresh-window.py), exact locally executed C++ blob `c422ce0dbcb51b7cbd77a76e1d7ac994941b1a78`. Actual SenseOffsetControl.h blob `53c9e366f242649b7b1499a6c8e415a3bde703d5` extracted from verified #2584 RF1000 build sketch, verified identical to synchronized HEAD. GCC host C++11/O2/Wall/Wextra/Werror/UBSan/no-recover; full stdout 162061 bytes SHA256 `377223ca3761bdfde93d536c4a428718aaf7a07a5ff03b3c4798562cd049547d`, reproducible from these exact inputs. The CI runner is prepared, not yet executed in CI.

Four paths see identical synthetic open-loop digits: actual legacy takeSampleSlot()/observe() at its cached >50ms polling; actual observe() once per fresh publication (diagnostic isolation of repetition, not a complete new controller); 500ms nonoverlapping fresh blocks at absolute P; same blocks with min(P,F_ref+allowance) if all constituent reference support valid. For the latter compare weighted sums exactly. Shared cap30um, illustrative P1500/allowance500/reference600, fresh proposal +4um. No actual ZOffset owner or actuator: cap is a fixture stub, no force feedback, actual settle, pressure-protection or real gauge execution. PressureFeatures eligibility is modeled as otherwise enabled/first-layer, old travel does not get a separate deposition gate; fresh candidate receives externally witnessed eligible aperture. Distinct conversions ideal 125ms, 125 phases, 7 streams = 875 rows. Local controls pass duplicate invariance, uint16 sequence and uint32 clock wrap, gap/interruption/revoke, whole-block unsupported fallback and exact unequal-duration weighted equality. Conflicting same-sequence, stale/ADC faults, wrong polarity, actual aperture admission and context validity belong to previously qualified collector/oracles or future runtime tests, not supplied by this small diagnostic.

| Stream | Cached legacy: phases requesting lift | Fresh legacy | Fresh absolute | Fresh additive |
|---|---:|---:|---:|---:|
| sustained 2000 | 125 | 125 | 125 | 125 |
| sustained 1400 | 0 | 0 | 0 | 125 |
| one 3000 sample among 1000 | 67 | 0 | 0 | 125 |
| only travel, 2000 | 125 | 125 | 0 | 0 |
| travel interruption | 125 | 125 | 125 | 125 |
| one dropped publication | 125 | 125 | 125 | 125 |
| unsupported rate every fourth group | 125 | 125 | 125 | 125 |

First request on sustained 2000: actual cached 612..714ms; same legacy arithmetic only fresh 1250..1374ms; new blocks 500..624ms. Mean capped final proposal 30/14/20.032/20.032um, respectively. Single transient: absolute fresh mean equals P in the containing block (no request), additive limit1100 generates a 4um request in every phase. This isolates an important tradeoff: fresh observations alone can avoid a cache-phase-dependent transient response, while tightening the force limit may intentionally restore it. Do not select an adaptive target from reduced over-P exposure alone. Need a sustained-excess/actuator-settle contract, actual rate/context and independent absolute protection, not more complicated pressure extrapolation. Retain the negative fixture and compare next against paired sustained/transient and lag-mismatch cases with identical force limits. No production settings, threshold or actuator behavior selected.


## Sustained additive excess: local exact block comparison

Question: can a very small persistence check reject an isolated adaptive-only pressure peak without weakening the fresh absolute-mean path? Extend the existing host-only diagnostic (same actual legacy source header, original 875 rows **byte-identical**) with two alternative predicates on the same closed block. Only the extra reference-conditioned request is gated. In all modes absolute mean above P requests the same +4um proposal; no reference support means absolute-only fallback. Independent protection is not part of this test and is unchanged. For supported apertures count distinct samples with force > reference + allowance, or sum their eligible aperture duration; require at least two or strictly more than half of total block weight respectively, in addition to the weighted mean residual above allowance. This is per-aperture residual comparison, not equivalence to a threshold evaluated only once after averaging. No selected persistence policy or setting.

Exact local source blob b91c3bad5a6c56a03e914cf76bbb7b3b7cb1c985, actual SenseOffsetControl.h blob 53c9e366f242649b7b1499a6c8e415a3bde703d5. C++11/O2/Wall/Wextra/Werror/UBSan/no-recover; full stdout SHA256 09636beffd6924a3c0c8f55154e94ce1161f0c27e407f98e20c000b3576bfb47. First 162061 bytes identical to prior result 9e34cfb9. Independent exhaustive **specified discrete domain**, 2,099,520 four-sample blocks: six forces, three references per sample, four duration patterns (100..200ms, total 500/600ms), all-supported or each one unsupported, time/sequence wrap and duplicate probes. Requests absolute=1020195, additive=1048388, two=1042322, majority=1032715. All equal their independent weighted-sum/count predicates. Both preserve every absolute request; 6066 single above-limit adaptive-only cases rejected by both; 9607 differences between two/majority. No claim of exhaustive full numeric or runtime domain.

Additional 3500 synthetic piecewise-constant 125ms boxcar pulse cases, 500 onset phases in 1ms increments relative to a 500ms block; baseline1000, high1400, reference600, P1500, allowance500. Absolute never requests on these inputs. Hits and maximum first-request delay among hits (ms), additive/two/majority:

| High duration ms | Hits of 500 | Max delay ms |
|---:|---:|---:|
|125|0/0/0|0/0/0|
|250|499/437/124|624/593/468|
|375|500/500/312|625/656/593|
|500|500/500/437|625/656/718|
|750|500/500/500|625/656/781|
|1000|500/500/500|625/656/781|
|2000|500/500/500|625/656/781|

The shorter max delay among hits for the more selective predicate is not a faster worst-case response for all phases: it excludes missed cases. Compare both coverage and latency. A high aperture mean is a time-weighted sample predicate, not proof that instantaneous force exceeded its threshold throughout that conversion. No actual ADC weighting or clock guarantee.

**Counterexample: a persistence gate alone cannot repair reference/force lag mismatch.** Synthetic first-order response to reference 1000->600, constant extra force300 (<500 allowance), force < P throughout. Compare current commanded reference averaged over the aperture versus the exactly lag-matched reference in this artificial plant (oracle, not production capability). 500 onset phases each at tau200ms/800ms. At tau200 no false requests in any variant; at tau800 the raw reference causes additive/two/majority requests in 500/500/425 phases, while exactly matched reference yields zero for all. No actual gap change. A simple conservative treatment of falling rate and/or lag-aligned slow reference is therefore needed before selecting adaptive use; exact matching is not promised. Preserve fallback and independent absolute force protection; do not fit an unverified universal lag. Next test a low-cost conservative reference response and quantify false positive suppression versus coverage of genuine sustained excess. Do not select either persistence predicate merely because it passed the discrete checks. Local diagnostic only; CI pending, no production or hardware changes.


## Conservative falling-reference envelope: bounded synthetic comparison

Question: can a single slow-decaying reference state suppress the previously observed falling-rate false adaptive requests, without delaying any absolute-mean request, and what is the detection cost? [Executable](research/falling-reference-envelope.mjs), [complete deterministic results](research/falling-reference-envelope.json). Two identical pure JS evaluations, 14000 exogenous cases, 196000 policy evaluations. Exact analytic integration of the illustrative first-order plant (piecewise-constant commanded reference 600/1000 digits, tau 200/800/1600/3200ms), ideal 125ms boxcar rounded force, independent constant/scheduled extra load and no physical plant/Advance/ADC/service/actuator claim. Seven scenarios: down, near-threshold down, rise then fall, alternating, falling then genuine extra load, steady genuine extra load, absolute overload. 500 onset phases per plant/scenario, 500ms closed blocks. Compare raw mean, aperture maximum, four one-state decay choices, matched plant oracle, each with and without prior majority gate. Only reference-conditioned requests are gated; absolute branch evaluated identically and independently checked against direct force sums in every case.

A conservative candidate for this model only: store nonnegative magnitude R in Q8; let U be the **maximum supported reference throughout the aperture**, not merely its mean. Compare with max(R,U), then set R := max(R,U) - floor((max(R,U)-U)*dt/(tauFilter+dt)). Instant rise, slow fall, no new history ring. In the stipulated first-order plant, if initial R bounds the initial plant state, U bounds every input in the aperture and tauFilter >= tauPlant, the comparison bounds the whole aperture by the convex-combination solution; the next R also bounds end state because tauFilter/(tauFilter+dt) >= exp(-dt/tauPlant) and directed rounding is conservative. 3360000 independent modeled aperture/end-state checks pass. Derived integer bound: for reference <=32767 digits, dt<=200ms, Q8 difference times dt <=1,677,670,400 < INT32_MAX. Finite release rounding may retain a fractional residual: at dt125/tau4000 the stalled difference is <33 Q8 units (0.129 digits). This is a **conditional mathematical bound**, not an actual printer time constant, force response or runtime proof of U. The actual cheap rate snapshots do not yet establish a continuous maximum. No reference if unsupported/context lost; absolute path retained. No selected tau or majority.

Near-threshold and true-extra cases with majority gate (additional-only requests; genuine-hit delay from synthetic onset, not a safety response bound):

| Scenario | Plant tau ms | Reference | False phases | Genuine hit phases | Max delay ms |
|---|---:|---|---:|---:|---:|
| downNear | 200 | raw | 500/500 | 0/500 | — |
| downNear | 200 | fall500 | 0/500 | 0/500 | — |
| downNear | 200 | fall1000 | 0/500 | 0/500 | — |
| downNear | 200 | fall2000 | 0/500 | 0/500 | — |
| downNear | 200 | fall4000 | 0/500 | 0/500 | — |
| downNear | 200 | matchedOracle | 0/500 | 0/500 | — |
| downNear | 800 | raw | 500/500 | 0/500 | — |
| downNear | 800 | fall500 | 500/500 | 0/500 | — |
| downNear | 800 | fall1000 | 0/500 | 0/500 | — |
| downNear | 800 | fall2000 | 0/500 | 0/500 | — |
| downNear | 800 | fall4000 | 0/500 | 0/500 | — |
| downNear | 800 | matchedOracle | 0/500 | 0/500 | — |
| downNear | 1600 | raw | 500/500 | 0/500 | — |
| downNear | 1600 | fall500 | 500/500 | 0/500 | — |
| downNear | 1600 | fall1000 | 500/500 | 0/500 | — |
| downNear | 1600 | fall2000 | 0/500 | 0/500 | — |
| downNear | 1600 | fall4000 | 0/500 | 0/500 | — |
| downNear | 1600 | matchedOracle | 0/500 | 0/500 | — |
| downNear | 3200 | raw | 500/500 | 0/500 | — |
| downNear | 3200 | fall500 | 500/500 | 0/500 | — |
| downNear | 3200 | fall1000 | 500/500 | 0/500 | — |
| downNear | 3200 | fall2000 | 500/500 | 0/500 | — |
| downNear | 3200 | fall4000 | 0/500 | 0/500 | — |
| downNear | 3200 | matchedOracle | 0/500 | 0/500 | — |
| downThenExcess | 200 | raw | 0/500 | 500/500 | 833 |
| downThenExcess | 200 | fall500 | 0/500 | 500/500 | 898 |
| downThenExcess | 200 | fall1000 | 0/500 | 500/500 | 1124 |
| downThenExcess | 200 | fall2000 | 0/500 | 500/500 | 2499 |
| downThenExcess | 200 | fall4000 | 0/500 | 0/500 | — |
| downThenExcess | 200 | matchedOracle | 0/500 | 500/500 | 833 |
| downThenExcess | 800 | raw | 425/500 | 500/500 | 797 |
| downThenExcess | 800 | fall500 | 0/500 | 500/500 | 821 |
| downThenExcess | 800 | fall1000 | 0/500 | 500/500 | 912 |
| downThenExcess | 800 | fall2000 | 0/500 | 500/500 | 2374 |
| downThenExcess | 800 | fall4000 | 0/500 | 0/500 | — |
| downThenExcess | 800 | matchedOracle | 0/500 | 500/500 | 833 |
| downThenExcess | 1600 | raw | 500/500 | 500/500 | 500 |
| downThenExcess | 1600 | fall500 | 0/500 | 500/500 | 777 |
| downThenExcess | 1600 | fall1000 | 0/500 | 500/500 | 814 |
| downThenExcess | 1600 | fall2000 | 0/500 | 500/500 | 910 |
| downThenExcess | 1600 | fall4000 | 0/500 | 40/500 | 4250 |
| downThenExcess | 1600 | matchedOracle | 0/500 | 500/500 | 833 |
| downThenExcess | 3200 | raw | 500/500 | 500/500 | 500 |
| downThenExcess | 3200 | fall500 | 62/500 | 500/500 | 500 |
| downThenExcess | 3200 | fall1000 | 0/500 | 500/500 | 777 |
| downThenExcess | 3200 | fall2000 | 0/500 | 500/500 | 817 |
| downThenExcess | 3200 | fall4000 | 0/500 | 500/500 | 882 |
| downThenExcess | 3200 | matchedOracle | 0/500 | 500/500 | 833 |

Longer decay suppresses falling-rate false requests under its modeled premises but can conceal genuine extra load for longer. Even ideal arithmetic cannot make a wrong reference correct: independent -50-digit reference bias control gives 2 false-request blocks with fall2000 and majority; an unobserved high initial state after reset gives 2 false blocks when initialized to low rate versus 0 when initialized to a proven upper state. Actual initial state may not be bounded by a learned knot; do not silently seed a low value or claim universal material lag. This motivates a simpler alternative if credible max/initial/lag evidence is unavailable: suspend adaptive requests after a material rate/context transition and retain absolute-only behavior, then compare coverage on actual mixed model-deposition traces. Do not select or ship the filter now, and do not spend interrupt work on its behalf. Physical conditioning, terminal/context and actual E-rate/ECMP remain open; no new limits or DMS history change.


## Adaptive-only transition hold versus slow reference

Question: can an adaptive-only refractory period replace the conservative decay while retaining sufficient eligible blocks? Reuse exact [analytic first-order plant](research/falling-reference-envelope.mjs) and pinned [previous result](research/falling-reference-envelope.json) blob 3db0e343b7b225ca142d1ce509595b6778e88df6. Optional argument original result JSON enables the new study; original no-argument model/output contract retained. [Full new results](research/transition-hold-comparison.json). 16000 exogenous cases, 128000 policy evaluations; pure JS study executed twice identically, 112 aggregate rows of the four existing comparators independently matched pinned old result (absolute blocks, additional/false phases, post-onset hit counts and delays). New alternatingExcess control alternates the same 375ms command plateaus while adding real synthetic excess at 1500+phase. This is **ideal exact commanded transition chronology**, not actual print motion, rate estimate or physical material. No new runtime or protection code.

Compare raw and fall1000/2000/4000 with hold500/1000/2000/4000ms. All use the previous 500ms closed-block mean plus majority gate for adaptive-only requests. The hold admits adaptive correction only if every contributing 125ms aperture begins after the most recent commanded reference transition plus the hold; transition at publication revokes that block too. Reset only adaptive eligibility, not the independent fresh absolute-mean calculation. Independent sum oracle checks identical absolute requests in all modes. Hold uses exact transitions in this model; real snapshots may miss them, and unsupported or invalid reference still requires fallback. Hand control for boundary transition, full hold, first admissible later block passed. No claimed safety response from these synthetic force sums.

Selected cases (additional-only false before extra-load onset, post-onset hit phases, max delay among hits; eligible fraction counts all 12 blocks per trace, not just the pre-onset interval):

| Scenario | Plant tau ms | Policy | False phases | Post-onset hit phases | Max delay ms | Eligible blocks |
|---|---:|---|---:|---:|---:|---:|
| downNear | 800 | raw | 500/500 | 0/500 | — | 100.0% |
| downNear | 800 | fall1000 | 0/500 | 0/500 | — | 100.0% |
| downNear | 800 | fall2000 | 0/500 | 0/500 | — | 100.0% |
| downNear | 800 | fall4000 | 0/500 | 0/500 | — | 100.0% |
| downNear | 800 | hold500 | 500/500 | 0/500 | — | 83.3% |
| downNear | 800 | hold1000 | 500/500 | 0/500 | — | 75.0% |
| downNear | 800 | hold2000 | 500/500 | 0/500 | — | 58.3% |
| downNear | 800 | hold4000 | 0/500 | 0/500 | — | 25.0% |
| downNear | 3200 | raw | 500/500 | 0/500 | — | 100.0% |
| downNear | 3200 | fall1000 | 500/500 | 0/500 | — | 100.0% |
| downNear | 3200 | fall2000 | 500/500 | 0/500 | — | 100.0% |
| downNear | 3200 | fall4000 | 0/500 | 0/500 | — | 100.0% |
| downNear | 3200 | hold500 | 500/500 | 0/500 | — | 83.3% |
| downNear | 3200 | hold1000 | 500/500 | 0/500 | — | 75.0% |
| downNear | 3200 | hold2000 | 500/500 | 0/500 | — | 58.3% |
| downNear | 3200 | hold4000 | 500/500 | 0/500 | — | 25.0% |
| downThenExcess | 800 | raw | 425/500 | 500/500 | 797 | 100.0% |
| downThenExcess | 800 | fall1000 | 0/500 | 500/500 | 912 | 100.0% |
| downThenExcess | 800 | fall2000 | 0/500 | 500/500 | 2374 | 100.0% |
| downThenExcess | 800 | fall4000 | 0/500 | 0/500 | — | 100.0% |
| downThenExcess | 800 | hold500 | 0/500 | 500/500 | 797 | 83.3% |
| downThenExcess | 800 | hold1000 | 0/500 | 500/500 | 797 | 75.0% |
| downThenExcess | 800 | hold2000 | 0/500 | 500/500 | 1749 | 58.3% |
| downThenExcess | 800 | hold4000 | 0/500 | 500/500 | 3749 | 25.0% |
| downThenExcess | 3200 | raw | 500/500 | 500/500 | 500 | 100.0% |
| downThenExcess | 3200 | fall1000 | 0/500 | 500/500 | 777 | 100.0% |
| downThenExcess | 3200 | fall2000 | 0/500 | 500/500 | 817 | 100.0% |
| downThenExcess | 3200 | fall4000 | 0/500 | 500/500 | 882 | 100.0% |
| downThenExcess | 3200 | hold500 | 251/500 | 500/500 | 500 | 83.3% |
| downThenExcess | 3200 | hold1000 | 0/500 | 500/500 | 749 | 75.0% |
| downThenExcess | 3200 | hold2000 | 0/500 | 500/500 | 1749 | 58.3% |
| downThenExcess | 3200 | hold4000 | 0/500 | 500/500 | 3749 | 25.0% |
| alternatingExcess | 800 | raw | 0/500 | 500/500 | 1406 | 100.0% |
| alternatingExcess | 800 | fall1000 | 0/500 | 500/500 | 3624 | 100.0% |
| alternatingExcess | 800 | fall2000 | 0/500 | 0/500 | — | 100.0% |
| alternatingExcess | 800 | fall4000 | 0/500 | 0/500 | — | 100.0% |
| alternatingExcess | 800 | hold500 | 0/500 | 500/500 | 3124 | 39.6% |
| alternatingExcess | 800 | hold1000 | 0/500 | 500/500 | 3624 | 31.3% |
| alternatingExcess | 800 | hold2000 | 0/500 | 376/500 | 4500 | 14.6% |
| alternatingExcess | 800 | hold4000 | 0/500 | 0/500 | — | 8.3% |
| alternatingExcess | 3200 | raw | 0/500 | 500/500 | 2185 | 100.0% |
| alternatingExcess | 3200 | fall1000 | 0/500 | 500/500 | 3374 | 100.0% |
| alternatingExcess | 3200 | fall2000 | 0/500 | 500/500 | 4374 | 100.0% |
| alternatingExcess | 3200 | fall4000 | 0/500 | 0/500 | — | 100.0% |
| alternatingExcess | 3200 | hold500 | 0/500 | 500/500 | 3124 | 39.6% |
| alternatingExcess | 3200 | hold1000 | 0/500 | 500/500 | 3624 | 31.3% |
| alternatingExcess | 3200 | hold2000 | 0/500 | 376/500 | 4500 | 14.6% |
| alternatingExcess | 3200 | hold4000 | 0/500 | 0/500 | — | 8.3% |

A short hold is not a robust substitute for knowing pressure lag. In the exact plant near-threshold counterexample (400-digit drop, extra490, allowance500, tau3200ms), even the ideal residual reaches the 10-digit margin only after 11804.4ms; this is a derived first-order bound for that invented case, not a printer time constant. Repeated 375ms transitions can suppress much of the adaptive window coverage; no threshold is selected from these results. Unknown initial pressure can also cause apparent residual without a new rate transition; initial hold reduces but cannot generally prove a bound. Preserve absolute-only fallback, no approach, no automatic speed/flow or new settings. Stop increasing synthetic policy variants. Next priority is actual variable-rate model-deposition/ECMP replay to establish useful reference coverage and rate estimator limits, plus prime terminal/context ownership. No hardware evidence.


## Qualified Main synchronization: #2587/#1023/#1543

Research HEAD [147a0f47](https://github.com/Nibbels/Repetier-Firmware/commit/147a0f4750b312a451d115e757060fefcc00f595), base 2e892efa7362826d8872de77e901f6226aca998c, exact tested merge 11db77351abd54331a7303c8c875b9d074115632. [Canonical #2587](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48010395680), [native #1023](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48010395632), [supplemental #1543](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48010395748) completed success. Downloaded canonical [16147555453](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48010395680/artifacts/16147555453), 64154084 bytes SHA256 `0eefdaa8d1646115ab11121fda60f33d02be71c28161ddc1bc3ed9553790237d`, native [16146504778](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48010395632/artifacts/16146504778), 27493176 bytes SHA256 `1ca341d1cac021aa8f08fa80e369378cda132a0440ab13b026e78de00c58e92e`. Full 1731/730 ZIP members CRC verified, both summary.sha exact merge, failures empty. Native build-comparison.json 8343 bytes SHA256 `5c42b5170d5f6996177ec12001f6be74114960cdaea41a5f43042c27f234f840`, canonical digest/tested merge bound, all four board differences resolved (515/430/489/562 changed bytes, not literal equivalence across build modes), six negative checks. Native comparison's nativeSha256 identifies pre-comparison input, not final archive. Against #2584/#1020 original artifact files all 9 Task0043 host logs byte-identical (motion-context still 374171 bytes SHA256 c8208ec868e677e10a789a2c2f5c8d07ccce41dbc9a71d43a48149e2f00e52fa). All 16/9 common HEX/BIN files byte-identical, four common ELF files per mode differ in non-HEX/BIN representation; no claim of literal ELF identity. Canonical and native resource totals unchanged RF1000 219390/4274, RF2000 226430/4384, RF2000v2 226420/4404, X44 221994/4279 Flash/global SRAM bytes. This is the synchronized menu/LCD source variant's actual build result, not a new feature or hardware proof. Reuse identical Task0043 host content; retain new exact run/provenance and distinct ELF evidence in archive scope. The prepared actual legacy/persistence tests and transition model are not part of this qualified head.
