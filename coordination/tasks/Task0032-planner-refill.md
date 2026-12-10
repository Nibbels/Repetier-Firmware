# Task0032 — real checked G1 admission, queue refill and physical output

## Reference and qualification scope

S3.127 extends the [checked command/ACK chronology](Task0032-command-ack.md)
of qualified source `54202ab990b8ed54ae1b440774de795df60168f3`.
Exact push #1837/#273/#793 succeeded on their first attempts, including
native/CMake/pair. The [complete S3.126 archive](https://github.com/Nibbels/Repetier-Firmware/blob/51b1f6083e3861b4e36f6597b1268b11a3eb5295/task0032/2026-12-03/linked-commands-s3-126/README.md)
preserves 954 member hashes, 736 Git-tree-bound source files, eight exact
retained-source command reproductions and all 40 separately read, unchanged
image/recovery references. Its ZIP SHA256 is
`f60b16bc76826e26cb095e26728ba386bdc59afde03337e9065ccbe13b600365`.

This increment changes host qualification and documentation. Production
firmware and the selected instruction interpreter remain unchanged. Eight
new local cases pass; all eight complete older G21/ACK objects remain exact.
Exact source `2b028d46959d7bb91225b1bfb8d568a9c2476af3` is now qualified
by Canonical #1841, Native/CMake/pair #277 and Supplemental #797, all attempt 1.
The [retained S3.127 package](https://github.com/Nibbels/Repetier-Firmware/blob/3f8ed5f2b254af0b768c2310cd1516a88f08fa7a/task0032/2026-12-04/linked-planner-s3-127/README.md)
checks all 40 image/recovery bytes, all previous complete board objects,
739 Git-bound source files, eight exact full-case reproductions and an
independent raw audit with 15 rejected mutations. ZIP SHA256:
`374e574186a4b1996a18c093adfdc60b3028bc935e5d020c0081cf4a80bdf874`.

## Explicit input and warm planning state

Each board retains the three prepared 144-slot dense X/E segments, nominal
maximum 5000, gain1310, Advance, ECMP0 and no active Z compensation. This
prefix remains declared prepared prehistory. Its slots were not produced
by the new host input.

The warm planner additionally needs coherent derived calibration, travel,
jerk and planned endpoint state. The earlier finite G21 fixture did not
claim those inputs. `planner_foreground.initialize_planner` declares the
compiled board lengths and jerk defaults, executes the actual
`Printer::updateDerivedParameter` and `Extruder::applyCurrentSettings`
instructions before the measured shared chronology, and records their
effects. The current tool's declared Advance is20ms, matching the prefix's
gain1310. No heater tune, physical calibration, EEPROM load or boot path is
claimed.

The compiled default Z jerk0.3 is normalized to approximately0.395285 by
the real initializer. A separate reference CPU preserves its actual warning
text. The measured warm state explicitly begins after this normalization;
its real idempotent initializer calls publish no TX bytes. This does not
discard output from an already running main/IRQ chronology. Stack/return
restoration, zero register, allowed initialization MMIO, unchanged zero
heater-tune stamps and unchanged TX state are checked.

Executed XYZ starts at `[1000,1000,1000]`; the declared prepared prefix
ends at `[1432,1000,1000]`. CartesianPlanner and MoveTarget agree at that
endpoint. Planned E is the same binary32 value `432 / actual_E_steps_per_mm`
in MoveTarget and ExtrusionPlanner, with zero remainders. XYZ rounding back
to the declared integer endpoint is independently checked. This prevents
an X-only command from acquiring accidental E demand through an incoherent
seed.

The first numbered command is now G1 with absolute X equal to the binary32
value `1440 / actual_X_steps_per_mm`; its remaining eleven commands are
G21. It requests eight additional positive X steps, no Y/Z/E movement and
no feed change. The target is approximately9.45005894mm on these images.
The existing10mm/s modal feed and low-queue pacing produce the actual
published maximum384 primary steps/s in this case. This is a finite
planner output, not a chosen sustainable rate or a new firmware clamp.

| Format | N1 | N2–N12 | Command bytes | Comment + command bytes | ACK bytes |
| --- | --- | --- | ---: | ---: | ---: |
| Checked ASCII | `G1 X9.45005894` | G21 | 134 | 214 | 75 |
| Binary V2 | G1 and binary32 X | G21 | 124 | 204 | 75 |

Binary N1 uses header0x108d, params2=0, little-endian16-bit N/G, little-endian
binary32 X and the actual Fletcher checksum. Later commands retain0x1085.
The ASCII path uses the existing XOR checksum and actual parser. No E/F,
relative-mode, arc, arbitrary text, recovery or protocol-switch coverage is
inferred from this shape.

The RX schedule remains80 comment bytes from cycle65536, then numbered
commands from1936000, with640-cycle frame starts and completion after616.
The same real main, interrupts, RX/TX, PWM/ADC, thermal/watchdog and DMS/TWI
chronology runs throughout. The initial TX ring and pipeline are empty;
all transmitted bytes originate in the real ACK producer.

## Passive planner and queue witnesses

`planner_foreground.PlannerForeground` only observes actual function
entries/returns and completed stores after the shared clock is attached.
It does not publish a queue entry, consume a command, synthesize a STEP,
advance time or substitute host planning arithmetic. Canonical DWARF gates
cover all newly used planner, target, tool, PrintLine, LookaheadData and
MoveQueue members.

The actual linked images retain separate calls for
`MotionPlanner::prepareCheckedMove` and `PrintLine::prepareQueueMove`.
`Printer::queueGCodeCoordinates` and `MotionPlanner::updateLookahead` are
inlined. Their absent separate symbols are reported explicitly; no invented
function timing is attached to them. Both observed planner calls must
restore their actual caller stack/return context and return success, with
`prepareQueueMove` returning `Published`.

The finite cases establish this ordered chain:

1. The real frame/parser admits the decoded G1 and stages its ACK.
2. The real ACK span is published and cleared before command execution.
3. During G1 execution, the actual planner writes previously unpublished
   slot3 while the third prefix move is active. Every observed foreground
   slot store excludes both the active and reserved following slot.
4. With interrupts masked, the actual count store publishes occupancy1→2
   and write index4. The entry is ready/unblocked, has delta`[8,0,0,0]`,
   eight remaining steps, zero start/end rates and zero Advance gain.
   The planned Cartesian endpoint is `[1440,1000,1000]`; planned E is exact.
5. Timer1 later activates that same published entry. No host observer
   changes the profile between publication and activation.
6. Timer1 emits exactly eight additional X rises with their real timestamps
   and armed periods. Normal profile, electrical, debt, direction and
   own-CPU class assertions remain active.
7. Timer1 retires the entry after the last physical rise, with remaining0,
   read index4, active pointer0 and count0.

The prefix's final move has a zero exit rate. The new move also starts at
zero; this is a stop boundary, not a fabricated continuous nonzero join.
The independent scalar integer profile oracle checks all432 prefix arms
and all eight appended arms, as well as the entire completed-slot lead
sequence. It uses the actual published acceleration and maximum for the
new entry, rather than assuming it shares the synthetic prefix's rate.
The eight appended intervals are83334, six times41667, and83334 cycles.

Function wall time includes interruptions. The report separately
intersects each call with real foreground execution slices to obtain its
own execution time, including foreground callees. It is not a self-only
function cost or a worst-case bound. The checked-profile call is nested
inside queue preparation; their inclusive foreground costs must not be
summed as independent work. Queue-publication, activation, each
physical rise and retirement remain separate timestamps.

## Results and limitations

Every case completes440 primary slots and640 E rises, with exact signed
balance and no nominal retry. All offered bytes are consumed, the FIFO2
certificate passes, all twelve commands retire, all75 ACK bytes finish on
the modeled wire, and the existing regular zero-demand thermal pass and
DMS result/consumer complete. Planned E and zero heater-tune stamps remain
unchanged by the appended X-only move.

| Board | Observed peak stack, ASCII | Observed peak stack, Binary V2 |
| --- | ---: | ---: |
| RF1000 | 477 B | 480 B |
| RF2000 | 476 B | 476 B |
| RF2000v2 | 544 B | 476 B |
| RF2000-X44 | 476 B | 476 B |

These are finite context observations, not global stack bounds. The
new G1's eight physical rises begin after the last ACK frame in all eight
cases. Physical X/E and RX/TX overlap within individual UART frames still
occurs in the prepared prefix. Queue refill and real G1 planning overlap
running motion; appended-G1 STEP/UART overlap is not claimed. TWI
transaction lifetimes and actual received-byte intersections remain
separate observations.

The queue has one published move at planner entry, so this fixture proves
neither old-tail lookahead rewriting nor full/wrapped queue admission.
It also does not establish repeated/sustained refill, actual host E-field
calibration/thermal admission, active ECMP, arbitrary phase/hardware order,
saturation/recovery, positive heater load or a global foreground deadline.
Prepared reverse-gain stress fixtures remain distinct from real planner
output. All general Task0032 C–H obligations remain open.

The next arrival/service step must use independently admitted geometry,
profile and publication inputs, compatible carry-in and bounded lifecycle
changes. A finite planner completion does not provide a universal slot
arrival envelope or a foreground completion lower bound. Keep the
[parallel proof review](Task0032-proof-closure.md) and its domain/phase
counterexamples with this result. **`releaseProof=false`; FLASH FORBIDDEN.**


## Current exact-image G1 cost frontier — 2026-12-10

**Question:** Can optimization of the motion IRQ or the checked planner alone close the target of 20,000 RX B/s for the observed short binary G1 shape? Use the actual disjoint own-cycle accounting, before designing a new sustained replay. No production modification, no new CI, no general schedulability claim.

Exact push-qualified Main `9c7f1e423c4353feb26928f5e2ae6c294a39ce40`, [Canonical #2736](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48602468127), artifact 16436631689 (81085112 B), original ZIP SHA256 `d153f5da769ebcf777a15695244377cab6c3bba304a40501a74e79dbb36a0abf`, CRC and all four actual ELF hashes verified. `task0032/linked-advance-debt.json` (615120926 B) SHA256 `dc1e75f1f4c095e6ca6ad4e1849c39dd3226ad387f94350ba757ef894b4b3ef6`, exact candidate_sha confirmed. Streamed the four compact `g1CostPartition` sections, not the entire JSON into memory. Rechecked twelve actual staged source Git blob identities after stripping Arduino line directive: each board MotionPlanner.cpp `5bc332334fef4aeaefd0f3c936c9f3668f454003`, Motion.cpp `2517ed2167a03185208cffd5680f4a338a21ec45`, Printer.cpp `7ef07ba11b977bcc559d80b48b28280553c1b2b1`. All 136 source bundle member hashes verified, bundle SHA256 `b920751a2d910120b4b95bb539833873a61b728bc1fa829c06ba7931852470ff`. Reviewed current actual `g1_cost_partition.py` (25d40757), `nested_e_linked.py` (5ff1028f) and `planner_foreground.py` (71084927). Existing producer measures one appended G1, not a continuous stream. Recomputed sum of nonoverlapping exclusive observed execution categories and frame/ACK costs; both old-E-match sensitivity rows agree for the Binary V2 X/E case on every board. No additional linked execution in this increment.

At 16 MHz, the average whole-CPU budget at 20,000 B/s is 800 clocks/byte. For 14-byte checked X-only G1 and 18-byte checked X/E G1 it is 11,200 / 14,400 clocks/frame respectively. Each measured append has queue count 1 before publication, delta [8,0,0,0] or [8,0,0,4], actual stored vMax=384. The latter case is from `jointSustainedRxCases`, whose 1,600 comment bytes precede a single G1 and G21/ACK sequence; it is not a continuous G1 load.

| Board | X own/frame | X excess vs 11200 | X/E own/frame | X/E excess vs 14400 | X planner + destination | X/E planner + destination |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 21207 | 10007 | 25547 | 11147 | 12648 | 14721 |
| RF2000 | 21163 | 9963 | 25695 | 11295 | 12652 | 14725 |
| RF2000v2 | 21159 | 9959 | 25429 | 11029 | 12648 | 14679 |
| X44 | 21104 | 9904 | 25444 | 11044 | 12648 | 14721 |

Own/frame means measured disjoint execution + completed-frame parsing + ACK publication only, excluding earlier receive visits, IRQs, motion and other service. If that exact measured charge recurred at 20 kB/s, it alone would require 188.4–189.3% CPU for X and 176.6–178.4% for X/E. Reductions of 46.93–47.19% / 43.37–43.96% would be needed merely to reach 100% of whole-CPU budget, not leave required service headroom. The hypothetical repeated-same-charge ceiling is 10563–10614 / 11208–11326 B/s; not measured throughput. The exclusive observed `MotionPlanner::prepareCheckedMove` category costs 8310 clocks for X and 10383/10383/10341/10383 for X/E; the three `Printer::prepareDestinationSteps` calls together cost 4338/4342/4338/4338 in both cases. Together these consume ~59.6–59.9% of measured X frame charge or ~57.3–57.9% of X/E. Even subtracting the entire attributed planner category in the hypothetical fixed-cost repetition leaves X 1594–1697 and X/E 661–912 clocks/frame above budget, before IRQs. Thus neither IRQ optimization alone nor this one planner category alone can close this particular repeated-cost example. Do not equate this with a universal impossible-rate result: occupancy, lookahead and geometry change the costs, and they are not lower bounds over all actual requests.

**Separate physical drain feasibility.** Repeating the exact 8-primary-step frames at the offered byte rate would require 11,429 (X) or 8,889 (X/E) logical slots/s; nominal E demand 4,445 steps/s for the 18-byte X/E shape, before transient lead and ECMP. The observed 384-step/s low-occupancy profile cannot serve such a stream. `paceShortMove` uses MOVE_CACHE_LOW=10 and LOW_TICKS_PER_MOVE=250000 (actual staged RFx000Defaults.h); the test begins with one queue entry at append. This example therefore cannot distinguish persistent CPU cost from low-occupancy pacing and insufficient motion drainage. No selected new rate, grouping or physical tolerance follows. The existing conditional 160k-clock joint report expressly lacks all-window motion arrivals, physical E tracking, foreground completion, Timer0 wrap-to-ack and UART RX admitted-envelope closure. Preserve these open obligations.

**Next concrete experiment:** extend the *existing* linked warm G1 fixture for a predeclared multi-G1 Binary V2 manifest with actual numbered frame bytes and checked host credit, not filler comments. Cover low occupancy and a sustained occupancy region at/above the existing threshold 10, plus the 24-entry wrap/full boundary, with independent feasible geometry/feed demand for each case. Require actual admission, ACK, publication/retirement generation and exact signed XYZ/E ledgers; preserve active and reserved successor immutability and check only legally rewritten old-tail profiles. Do not just relax the current one-G1 observer's slot-3/one-publication assertions: add a separate manifest-aware witness with independent expected slot generations, coordinates, rate/flow bounds, physical output and lookahead ownership. Record achieved offered/accepted/published/retired bytes/commands and actual wall time separately, queue depth, backlog/loss, exclusive parser/plan/IRQ/foreground costs and completed thermal/DMS services; test overload/credit throttling as distinct cases, not a failed throughput oracle disguised as success. Measure the actual direct child helper costs within the two dominant parent routines before selecting optimizations; preserve binary32 geometry, residuals, axis/safety limits and wait/revalidation barriers. Avoid extra CI merely for prose or a duplicate executor. A finer local helper profiler was attempted but could not be executed in this session (container execution mode unavailable); no new callee timing, new test pass or firmware speedup claimed. Use the existing exact report and a future replay, not an unmeasured optimization. `releaseProof=false`, no hardware/flash/release.


## Passive direct helper profile — 2026-12-10

**Question / acceptance:** which actual direct helper calls account for the two largest single-G1 cost categories, without changing the existing canonical execution? Accept only if the entire original report row remains identical, every observed instruction is authenticated against the actual ELF/HEX bytes, direct calls return to the original PC/stack, and helper plus residual charges exactly conserve each parent foreground charge. This is a measured finite-case diagnosis, not a WCET or sustained-rate proof.

`tools/task0032/g1_helper_profile.py` reuses the unchanged checked-command replay on exact #2736 above. It observes only after the original foreground boundary accepted execution, excludes suspended boundaries and IRQ intervals, authenticates direct CALL/RCALL destinations, and excludes RCALL-to-next-instruction stack allocation. Required original ELF DWARF layouts remain enforced. The independent host test includes a reproduced objdump flash-string parsing regression, wrong-target/stack controls, an IRQ-hole accounting case and the suspended-boundary control. No firmware, canonical workload, event ordering, arithmetic or timing model changed. The new maintained host test is discovered by the existing `tests/*.py` runner; the existing source bundler includes the helper automatically.

**Result:** four boards x three cases = **12/12 complete canonical report rows identical** by canonical JSON SHA256, including both existing Binary V2 X/E old-match sensitivities. No TX completion/store tie arose. Costs below are actually observed foreground clocks on the linked image, excluding nested IRQ work. A direct helper charge includes CALL/RCALL and body through RET; residual plus helpers exactly equals the parent.

| Board | G1 total X / X/E | Checked planner X / X/E | Planner helpers X / X/E | Planner residual X / X/E | Three destination calls | Destination helpers / residual |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 21207 / 25547 | 8310 / 10383 | 6487 / 8343 | 1823 / 2040 | 4338 | 2919 / 1419 |
| RF2000 | 21163 / 25695 | 8310 / 10383 | 6487 / 8343 | 1823 / 2040 | 4342 | 2923 / 1419 |
| RF2000v2 | 21159 / 25429 | 8310 / 10341 | 6487 / 8301 | 1823 / 2040 | 4338 | 2919 / 1419 |
| X44 | 21104 / 25444 | 8310 / 10383 | 6487 / 8343 | 1823 / 2040 | 4338 | 2919 / 1419 |

The checked planner executes nine float divisions costing 4296 clocks in X, eleven costing 5261 clocks in X/E (RF2000v2: 5201), and one signed integer division costing 601 clocks. RF1000 destination helpers total: multiply 1071, add 1035, roundStep 381, signed-int-to-float 203, float compare 153 and software-endstop lookup 76 clocks. These categories are measured child lifetimes, not estimates from function sizes.

**Specific candidate, not an implemented optimization:** every board and every case executes two equal `__divsf3` operations with raw R18--R25 argument bytes `000000410024744b` (denominator 8.0, numerator 16000000.0), raw R22--R25 result `0024f449` (2000000.0), and 469 foreground clocks each. The two sites are RF1000 `0x14216/0x1424a`, RF2000 `0x252e4/0x25318`, RF2000v2 `0x216d4/0x21708`, X44 `0x28a46/0x28a7a`. Reviewed source/disassembly places the duplicate `F_CPU / primarySteps` calculation around requested interval and host-clamp control flow. A later candidate may investigate the calculation's lifetime while retaining binary32 rounding, validation and safety constraints. A 469-clock saving alone would not close the preceding 20k B/s budget gap; no saving is claimed by this checkpoint.

Reproduce with the helper's documented CLI, the exact #2736 evidence directory/archive, required archive SHA256 and tested SHA, and one of its four board names. Reports are generated outside Git; compact identities follow. The original source-bundle manifest is testedMerge `9c7f1e423c4353feb26928f5e2ae6c294a39ce40`, ZIP SHA256 `b920751a2d910120b4b95bb539833873a61b728bc1fa829c06ba7931852470ff`.

| Board | Result bytes | Report SHA256 |
|---|---:|---|
| RF1000 | 227920 | `379c54cf585937cdcd1584103298e7748b35862cf62b82603de9379f9ed08edd` |
| RF2000 | 228513 | `91ed9924f0c9b9934be54dc5063f36c6cc88bfa5a1de8c99a25ab778497a77ac` |
| RF2000v2 | 228536 | `7be6f9d9f4d3db139685a162e26ec602ee284fd9002f325e358b16373eb85d80` |
| X44 | 228524 | `8b27aa3c0e87736dcc7b5e6242dc23f9a4fcdddee97274b1c14a51554f18f0d6` |

The source bundle and retained CU027 reproducer were recovered selectively. The unchanged `advice_linked.py` is 17161 B, SHA256 `f1e22837936cf02fa9250fa73554be23a21fe46defbdf541fb9a48efa6a57f4e`; retained package SHA256 `0f16c5428ee45e243c6c9d1fd68cb56e4af640c286f624aaa7fde2cb0d63a026`, existing private bridge return artifact 16408337487 from run 48550020758. GET only; no new request, no archive-history restoration and no unnecessary 72-case replay on images already proven identical. Keep its exact-source imports when replaying a changed image.

Earlier multi-G1 drivers used an obsolete 93-byte PrintLine layout and cannot be run unchanged against current 65-byte slots. Their real-credit and full-queue methodology informs the new witness, but the maintained `mesh_host_credit.py::CreditHost` is the current wire/ACK owner. The old private 244-command coordinate manifest is not present (its historical identity is SHA256 `6b78cdcd48d4af3a3ea9d71225803a91c906d0b6210e2a3584748e5af95fa326`); new declared synthetic inputs are not a reproduction of that print. Preserve legitimate NoMotion commits and E fractional residuals instead of dropping those commands. The first new local stream trial exposed an observer activity assumption on a no-step command; no linked multi-G1 pass or throughput claim yet. This helper checkpoint supersedes only the preceding statement that the finer profiler had not been executed. All sustained arrival/drain, queue, physical, joint-service and release obligations remain open. **`releaseProof=false`; FLASH FORBIDDEN.**

## Helper-test capture repair — 2026-12-10

**Question:** can the passive G1 helper's maintained host test run without changing the exact source checkout? **Acceptance:** identical observer assertions pass, no new file appears, and normal hosted exact-SHA qualification subsequently passes; an isolated diagnostic is not hosted acceptance.

Main helper commit `c3ccaad051274d8d70fd8365717e15dfb0f8c91d` failed [Canonical #2746](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48643998744) at the event-candidate capture check: `Checkout changed during capture; evidence is not reproducible`. [Native #1182](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48643998592) built its native/CMake images but correctly refused the unsuccessful canonical summary. The four coordination-only successors through `8ee68d5e7eb7a6a9cbf3c9cbda6577e5fc121031` do not correct that test input. CU056 independently prepared the same process-local repair at `2efd78e6c42301c529c6863d734d347e3b0ad4ee`; CU067 and CU069 also reported the shared inherited blocker.

A fresh temporary copy of every tracked file at Main `8ee68d5e` reproduced the issue with `PYTHONDONTWRITEBYTECODE` and `PYTHONPYCACHEPREFIX` removed from the child environment. Running the unchanged helper test returned zero and printed its PASS result, but created six Python caches under `tools/task0032/__pycache__`: `avr_peripherals`, `command_foreground`, `foreground_fixture`, `g1_helper_profile`, `peripheral_fixture`, and `thermal_layout` (CPython 3.12). The process-local `sys.dont_write_bytecode = True` before replay imports preserves every assertion. Repeating the same fresh-copy experiment with that two-line correction returned zero with identical stdout and **zero added files**. The clean-checkout gate remains the regression check; no ignore rule or capture exception is introduced.

Only the test entry point and prose records change. This fixes the demonstrated capture side effect, not firmware behavior or any open timing proof. The correction's exact hosted qualification remains required and is tracked in the active Task0032 checkpoint.

## Maintained multi-G1 continuation — 2026-12-10

The [finite multi-G1 witness](Task0032-g1-stream.md) now passes eight exact-image X/XE cases across all four boards, with actual host credit,96 commands per case, independent retained-coordinate/physical ledgers, wrapped generations and legal blocked-tail drain. It records the two reproduced observer failures,68 negative trace controls, full input/output identities, selective reference retention and the whole-window service-cost decision. This extends coverage without replacing the original single-G1 oracle. New-tool hosted qualification and all global obligations remain tracked in the active checkpoint.
