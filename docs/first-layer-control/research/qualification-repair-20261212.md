# Task0043: bounded qualification repair, 12 December 2026

## Scope and acceptance boundary

**Later continuation:** [Slow-E source review and original #2820 acceptance](slow-e-qualification-20261212.md)
records the remaining source-pin repair after this composition. Current
candidate status belongs to [Task0043](../../../coordination/tasks/Task0043.md).

The installed standard SenseOffset runtime originally had two proof failures in
[Canonical #2815](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48891299445).
The bounded proof repair changes maintained tools/tests and documentation; it
does not change firmware behavior or remove Digit CMP. The subsequent Main
composition described below also imports the already integrated cleanup and
thermal changes into this task branch. The original hosted run remains failed.
Local replays of its exact images diagnose and validate the specific proof
repairs; a fresh complete three-workflow qualification must test the current
PR composition. [Current task](../../../coordination/tasks/Task0043.md).

| Original identity | Exact value |
| --- | --- |
| Runtime source head | `1e2388c5d84c6b9524d6d6d27b2fe2c64904a855` |
| Published documentation successor before repair | `3c7fa773f04bb6e1a48b42979940b3fe383da5d1` |
| Tested PR merge | `15f08f5da181864da6f5ea64f5ff6c83b3bdef12` |
| Actual Main parent | `de05cafd8ebd027636b58f34dd9d47d58209cdf0` |
| Firmware subtree | `56ed565c6975903f911e6dd72ad226958990baca` |
| Canonical run / artifact | `48891299445` / `16580483272` |
| Downloaded outer ZIP | 39,655,415 bytes; SHA-256 `79c9f1197f0f19f4b5b70a3f9f3f02de5397a38158e63b3d3df1bd5eb248a97f` |
| CI-internal A73/IRQ input ZIP, not included in that download | SHA-256 `52b932fd3dfe54f0a8ae4e3fb640b4be8409c6e10a65030f71dd239c9155b19e` |

The downloaded archive passes all member CRCs and contains the four original
ELFs/HEX images, corresponding source and resource summaries. Each ELF hash was
checked against the original summary. No substitute locally compiled image is
used for the diagnoses below. Native/CMake/Pair #1251 and Supplemental #1771
passed on the original candidate; neither makes the failed Canonical run green.

## E-arrival source review

The exact whole-class pin in `advance_service.py` predates the read-only
`ExtrusionOutput::nominalBalanceLocked()` snapshot added in
[`6b859027`](https://github.com/Nibbels/Repetier-Firmware/commit/6b85902725e21c0185b0d622fba4c5090d71dfd9).
Removing exactly its two comment lines and one getter line for comparison
reproduces the previously qualified class byte for byte. The two productive
calls are in `PressureFeatures.cpp` under `InterruptProtectedBlock`. The getter
reads the signed pending-minus-lead balance; it does not change E state,
timer ownership, direction delay, rearm or pulse chronology.

The repair replaces the reviewed whole-class SHA-256
`60f7f0bc0994f592ca772ae48361cbfbee7ad8a7e321273aa440a170ea0294a1`
with
`8f52820c9e9e527eb1ad53f8810b56dffce95331eea5b443fad30cf7273f8eb5`.
It keeps all six exact source spans, the exact terminator and the complete
eight-assignment timer-register inventory. It neither strips the getter from
future reviews nor accepts multiple alternative implementations.

Seven new independent mutations must fail at their own source/owner guard:
getter writes E state, reset loses cooldown, direction delay changes, pulse
loses the full cooldown, masked start loses its W1C flag clear, and new raw or
alias compare-register writers appear outside the reviewed spans. Existing
queue and ACK mutation checks remain. The E-clock owner replay separately
passes 1,310,720 start cases, 15,360 direction-reset cases and 3,276 services.

### Complete original-image diagnostic

Original reports are not rewritten to bypass their archive identities. The
unchanged A73 and IRQ generators were rerun with their normal complete flags
and NetworkX 3.4.2 on the verified outer ZIP. A deep comparison confirms that
every original finding, image hash and bound is identical; only the honestly
regenerated archive identity differs. The repaired arrival gate and both
downstream gates then run normally against those reports and the same ZIP.

| Complete diagnostic | Result on all four original images |
| --- | --- |
| Linked A73 | PASS; original findings unchanged |
| IRQ/mask/CPU, including constant PWM, Timer1 owner budget and PWM sample state | PASS; original findings unchanged |
| E-arrival/Advance service | PASS; 4,161,536 phase cases and 37,800 arithmetic cases |
| E-demand window | PASS; 243,634 arithmetic cases |
| E-service admission | PASS; 346,511 arithmetic and 309,331 compressed chain-envelope cases |

The rearm/disarm upper bounds remain 3,892 / 4,469 / 4,469 / 4,049 CPU cycles
for RF1000 / RF2000 / RF2000v2 / RF2000-X44. All are below the unchanged
16,320-cycle next-equality boundary. These finite proof results do not replace
new-image qualification or the remaining global Task0032/0036 obligations.

## Actual UART ingress during live mesh storage

The original RF2000 failure is reproducible with its exact ELF: all 200 input
bytes are received and retired without loss, but the fixed 85-ms host schedule
offers no ingress during the storage interval. The external host has 63 bytes
of credit, with at most six 10-byte frames charged. Its credit can return only
after a matching complete physical ACK and the existing 640-cycle receive
delay. At storage start, all already funded frames have finished and the
remaining commands await an ACK after storage. This is absent test coverage,
not evidence that the firmware loses incoming bytes.

In that original RF2000 trace, storage spans CPU cycles 1,591,432..1,830,778.
Fifteen commands were funded before storage; the last offered byte completed
at 1,590,376, just 1,056 cycles before storage began. Sixty bytes remain
charged. The next ACK completes on the wire at 1,914,752; its host receipt is
at 1,915,392, and the next observation funds command 16 at 1,915,393.

The original schedule remains in the matrix. Only its final missing-ingress
assertion may yield an explicitly negative coverage control, and only after
all storage, motion, peripheral, DMS, temperature, RX/TX, ACK and TWI oracles
have run. The credit ledger must independently prove the exhausted six-frame
window, completion of every funded frame before storage, pending unoffered
frames, no credit event during storage, and the real later ACK funding the next
frame. The result uses `actualMeshIngressCoverageControl` with
`positiveIngressCoverage=false`; it is never an `actualMeshLiveService` row.
Any other failure remains fatal. Direct callers remain strict by default.

### Required additional positive case

Starting all traffic at 100 ms was rejected: the unchanged independent RX/TX
duplex oracle failed on all four original ELFs. That probe is not qualification.

The selected common host policy preserves the first six original frames at
85..90 ms and imposes a fixed external transmission pause: frame 7 and later
may not start before 100 ms. Already queued future bytes remain charged, and
only real matching ACKs return credit. The policy is declared before replay,
identical for all boards, and never reads storage progress to choose a phase.
The twenty original frames, their order, 200 bytes, 250,000-baud wire timing,
63-byte credit and 1-ms minimum frame-start spacing remain unchanged. The
127-byte case and overcredit negative controls remain required as before.

This added case must show actual RX completion strictly inside the observed
storage interval as well as the existing independent RX/TX duplex witness.
Missing, boundary-only or forged RX observations cannot satisfy the positive
gate. Focused host tests also check the unchanged six-frame prefix, the fixed
tail boundary, charged future bytes, ordering and complete ACK-driven credit
return. Invalid or premature ACKs remain rejected.

### Four-image result

The declared three-case matrix passes on all four original #2815 images,
including applicable early/late peripheral ordering variants: 14 total rows.
The fixed additional positive case produces the following finite observations.

| Board | Storage interval, CPU cycles | Service, ms | RX bytes during storage | RX completions overlapping TX frames |
| --- | --- | ---: | ---: | ---: |
| RF1000 | 1,568,396..1,794,910 | 14.157125 | 60 | 8 |
| RF2000 | 1,566,494..1,823,508 | 16.063375 | 60 | 16 |
| RF2000v2 | 1,571,066..1,830,351 | 16.2053125 | 60 | 12 |
| RF2000-X44 | 1,576,326..1,818,006 | 15.105 | 60 | 13 |

Each positive case offers, reads and retires all 200 bytes, completes all
20 real ACKs, and has zero DOR events and firmware loss flags. Both the charged
byte peak and observed ring upper bound are 60 within the 63-byte limit. These
service times are finite replay observations, not general WCET or hardware
bounds. The pure-100-ms rejected probe is excluded from accepted results.

After the matrix, the unused configurable host-start parameter was removed;
the actual start remains fixed at 85 ms. The negative control was narrowed to
exactly twenty frames without a tail pause. All 14 stored rows and focused
host negative controls pass those final predicates. No executable firmware
input changed in this final API cleanup.

## Composition with current Main

While this repair was being checked, Main advanced to
`5ce2dcd4bb47d3b40bd28add8c94e05725445b3d`: CU070 PR260/261, U1/U6 transport
retirement, the CU062 output diagnostic and the already qualified equal-target
thermal fix. GitHub then reported PR259 as genuinely conflicted. Its previously
displayed synthetic merge `938c3106` was stale and is not the new tested merge.

The existing Task0043 branch takes in that exact Main; no Main ref is written
by this worker. Twenty-one textual conflicts are resolved by composing the
current responsibilities, including the test/tool extraction surfaces:

| Surface | Required combined behavior |
| --- | --- |
| Communication | Keep both retired `tWarning` and `tSenseOffsetDisabled` removed; retain Main's format-state retirement. |
| Live EEPROM settings | Keep Main's narrow whole-block serializer. Preserve Task0043 positive P validation in the full decoder, reserved AutoStart position, Digit-Z restore, X45 and final load-selection publication. Tests observe nonserialized loaded fields through Main's test-only reverse projection. |
| Completion | Keep only the meaningful `runCompletion(bool selectionBoundary)` parameter. Idle-panel presentation passes false; regular accepted completion passes true. Preserve accepted Stop's separate selection owner, complete admission/wait predicates and Main's removal of the formerly constant error argument. |
| Arrival/stack tools | Bind to the actual combined source and current call signatures. Keep executed-minimum hooks, unchanged timer owners, exact source guards, negative controls and all linked-cost obligations. |
| Transport / thermal | Keep Main's 18-byte receive-session definition, retired transport state and `if (changed) stopDecouple()` behavior. Preserve Task0043's observation revocation, thermal freshness and guarded commit. |

Independent review of the actual combined production files found no P1/P2
issue. SenseOffset control/minimum/settings, DMS, ExtrusionOutput, StepExecutor,
ZOffset/ZMotion and PrintPause remain byte-identical to the preceding Task0043
repair checkpoint. `PressureFeatures.cpp` only takes Main's reduced emergency
entry signature. Task0044 lookahead code is not imported from its separate
branch. This is source-composition review, not a new-image timing claim.

The eight directly affected SenseOffset replays pass, including all ten
compiled first-model negative mutations, 288 full settings loads, 103 failure
controls, 21,002 panel transitions, accepted/rejected Stop and idle-panel
distinctions. The full EEPROM suite passes with the combined X45, narrowed
serializer and positive-selection contracts. The complete candidate's fresh
hosted workflows and original-image/resource acceptance remain the next gate.

### Published composition and full-host follow-up

Proof repair `a9d75930dea1d8204e3655ca20387acafe61b4db` is tree-identical
to local preparation checkpoint `ace21d8bfe4af4698fa099c0bf9947269a41c727`
referenced by the composition reviews. The combined published head is
`8ed41f7060cbcb9258a27bd90de10841892dc6df`; its actual GitHub PR merge is
`56a1c4bc490ce398fa8fedf341bd58d1301e4069`, with parents Main5ce2 and head8ed.
That merge, head8ed and local `c1c2c2b9bb6e482c3759c45b0455e2b5972fc1a5`
have the same complete tree `386a40ce3e6e145f9ade0224b451c01e861f6bed`.
All three hosted workflows started: Canonical #2818 / `48918072151`, Native
#1254 / `48918072085`, Supplemental #1774 / `48918072120`. Canonical and
Native subsequently finished FAILURE; Supplemental succeeded. The original
job logs confirm exactly the three host-fixture failures below. All four
canonical AVR and native/CMake builds succeeded. Native's pair comparison
correctly refused a canonical summary with nonempty failures; this was not
a demonstrated binary mismatch. CU031 passed in the unchanged GitHub setup.

The complete local standard host runner traversed all 244 Python runners and
the two standalone C++ tests. It exposed three test failures from two remaining
Main API bindings: Fresh-runtime and ADC-commit still declared the retired
`doEmergencyStop(StopReason)` stub, while minimum-runtime still searched for
`insertWaitMovesIfNeeded`. The bounded follow-up removes the unused fixture
enum/argument and binds the same publication-order assertion to the actual
`publishWarmup()` call. No production source changes. The stop assertion,
NoMotion/rejection ordering and every compiled negative control remain.

All three affected runners pass after that correction: thirteen Fresh-runtime
negative mutations, 144 actual ADC/commit cuts, 576 driver/context cases and
six minimum-runtime mutations remain effective. Independent review found no
issue in the two-line fixture adaptation. A replacement complete CI round is
required; the earlier composition round is not silently relabelled green.

One other local host failure is environmental: CU031's LeakSanitizer aborts
because this execution environment uses ptrace. The unchanged CU031 oracle
passes a separate diagnostic with ASan/UBSan and leak detection disabled. This
does not constitute a local LeakSanitizer pass. No repository test, CI sanitizer
flag or acceptance requirement is changed; the full hosted sanitizer remains
mandatory. All remaining local host runners pass. No blanket local host PASS
is claimed for the original standard invocation.

The two-file fixture repair is published as
`b69bcba33cb524f69c721ab2758c28ad37696118`, full head tree
`a90505afe838bc2cb26de6591849765bb2bea75b`. The replacement required round is
[Canonical #2819](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48919296671),
[Native/CMake/Pair #1255](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48919296512)
and [Supplemental #1775](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48919296521).
At that historical checkpoint the first two were running and Supplemental was
successful. The subsequent documentation push superseded and cancelled
#2819/#1255 and triggered the complete #2820/#1256/#1776 round. On this
code-bearing PR the cumulative PR path filter also matches a documentation-only
push; keep interim live CI status in the PR body to avoid repeated restarts.
Current GitHub merge `0b8baf3132e5fd1a06f9f67b82353299a19d4ade` has parents
Main `7a97318226fc9f43a3331197f302a30305acb349` and headb69. Its tree is
`f0606eda9c6c14634a9b0afbbef7a25c14f9b50f`. Only four Main coordination
documents differ from headb69; all actual build/test/tool/workflow inputs
are identical. The superseding round's exact tested merge and original-artifact
verification are recorded in the later Slow-E continuation above. No cancelled
round is claimed as a successful qualification.

## Measured resources after Main cleanup, Digit CMP retained

One unchanged standard native four-board build was run on the exact shared
tree above with firmware subtree
`ea069b0f383e44286778c8fe8b70e463a2264099`. AVR GCC 7.3.0, all 28 executable
toolchain hashes and the bootloader pin match the preceding standard build.
The build date uses the actual PR-merge epoch. Every normal recovery, startup,
vector and renewal verifier passes; both gaps below were checked against the
actual map and application HEX end. This is local resource diagnosis; exact
hosted Canonical/Native pair and linked-cost acceptance remain separate.

| Board | Flash, bytes | Change from56ed | Global SRAM, bytes | SRAM change | Lower recovery gap | Upper bootloader gap | Growth after both required margins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 244692 | -1322 | 4410 | 0 | 256 | 9260 | 9004 |
| RF2000 | 251922 | -1260 | 4551 | -2 | 256 | 2030 | 1774 |
| RF2000v2 | 251882 | -1260 | 4571 | -2 | 256 | 2070 | 1814 |
| RF2000-X44 | 246974 | -1258 | 4419 | 0 | 256 | 6978 | 6722 |

Growth is `0x3e000 - Flash_total - 256` for the required upper reserve. The
lower 256-byte recovery gap is already included in Flash_total and must not
be subtracted twice. The same calculation reproduces the previous
7682/514/554/5464-byte figures. Both margins stay intact. These are measured
combined-image gains, not a sum of independent CU070 and Task0043 estimates.
The standard native summary SHA-256 is
`db791959ce45c1ac60dd0a78d60c8329d052b15bf1577c226dbd02a53f0326ba`;
the previous56ed native summary is
`3811a8848883531455248d3dbd32914433e215f791fc5815929da12c1c5baeea`.

The original #2818/#1254 job-log summaries independently report exactly these
same four Flash/SRAM totals for their canonical AVR, native and CMake builds.
Their overall red status from the fixture failures is preserved. No original
artifact/pair acceptance is inferred from reading those resource summaries.

Digit CMP remains present. The separate older removal experiment's potential
saving is not added to these already measured gains or claimed as reclaimed
space. The test-only follow-up above leaves the firmware subtree unchanged.

## Evidence handling

This note and the maintained regression source are the Git deliverable. Bulk
diagnostic JSON, original ZIPs, images and logs remain outside Git. Their source
identities and normal pipeline reconstruction are explicit above. Select only
the required accepted-reference or unresolved-failure originals for external
retention under the existing policy; do not archive every intermediate probe.

Digit CMP remains installed under the owner's separate
[Flash-reserve decision](../../z-offset/digit-cmp-flash-reserve.md).
The separate factory-Off change is tracked in the current Task0043 checkpoint;
the measurements in this note precede that default change. There is no Main
integration, hardware experiment, flashing or release authorization from this
proof repair.
