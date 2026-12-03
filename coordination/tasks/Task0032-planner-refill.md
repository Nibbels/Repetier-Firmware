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
