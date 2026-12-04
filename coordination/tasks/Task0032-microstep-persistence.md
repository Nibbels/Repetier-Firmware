# Task0032 — field-only microstep persistence (S3.130)

## Defect and smallest repair

Qualified predecessor `46db48fa8dfacd26385158a315ecdb6a93f34361`
passes [Canonical #1846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699787),
[Native/CMake/pair #282](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699930)
and [Supplemental #802](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699875).
The configured/derived jerk and five selected menu fields from S3.129 are qualified.
The separate microstep owner still captured complete live Geometry/E-motion blocks.

M233 intentionally accepts temporary Advance values in 0..250 ms, while stored
Advance accepts 0 or 20..250 ms. After an E resolution change, capturing the
whole live block either rejected a temporary value in (0,20), or made an
unrelated override in [20,250] durable. The rejection already latched a terminal
settings fault, revoked outputs and locked movement; it did not leave motion
unprotected. The [original source-bound four-board reproducer](https://github.com/Nibbels/Repetier-Firmware/blob/9436d1a14f8945ed1bfce6667856c09220a84606/task0032/2026-12-04/microstep-live-repro-s3-129/README.md)
records all 28 controls, including unchanged EEPROM bytes on rejection.

`EEPROM::storeMicrostepConfiguration` now patches only the changed resolution
fields in the committed blocks through the existing `persist`/Session owner:

- Changed XYZ: scaled steps/mm and driver mode; Z also its rescaled manual jog.
- Changed present E tool: scaled steps/mm and physical driver mode.
- Absent E1: physical driver mode only; its 28-byte zero payload stays unchanged.

Temporary Advance, feed, jerk, acceleration, offsets, axis lengths and unrelated
jog fields are neither captured nor rewritten. Live overrides remain live.
No EEPROM layout, range, ISR, physical microstep policy or UI admission changes.

## Transaction and resource contract

The sole caller still excludes reentrant panel actions, requires idle ownership,
drains AllOutputs, validates the complete affected pair, disables drives and
updates hardware/live calibration before persistence. Cartesian mesh invalidation
still precedes the internal commit. Existing Z layer, offset, park and jog updates
remain in that caller. EEPROM waits and diagnostics remain outside IRQ masks.

Only a nonempty subset of XY, the Z singleton or a nonempty subset of E0/E1 is
accepted. Mixed/unknown masks fail terminally before mesh/storage work. These
groups need at most four typed patches (Z needs three); the bounded array does
not silently admit arbitrary five-axis combinations. The independent review
enumerated every nonzero byte mask and checked this bound.

One Session validates complete affected committed blocks and the complete
proposal, records the affected-block intent, verifies writes/readback and
publishes clean metadata. A fault after hardware/live changes leaves movement
inhibited; an interrupted write is not rollback. The second-E-block fault control
retains both E blocks in the uncertain commit intent. A terminal event during
clean publication cannot reauthorize outputs.

This changes a cold configuration path. The four-entry proposal adds bounded
automatic storage; all four linked resource, stack, recovery, P0/IRQ and native
pair checks must pass on the exact new SHA. No hot-path performance claim is made.

## Regression evidence and exact-image gate

`tests/task0032-tool-motion.py` compiles actual UI, settings owner, Apply,
Session, Storage and validation with C++11/UBSan/float-cast-overflow checks.
The root-written repair passes **306 actual-source cases** across four profiles:
174 retained C1 cases plus 132 new microstep cases; 38 absent-tool cases are
explicitly marked, not counted as executed tests. Existing C1 assertions remain.

New cases cover independent temporary Advance values, active/inactive/absent
tools, either member unchanged, clamped no-change, multi-step increments,
durable no-op, unrelated-field byte preservation, XYZ/Z effects, rejected
ownership/calibration, corrupt/read/write faults, second-tool interrupted writes
and terminal publication. Device adapters assert completed drain, disabled drives,
owned Session, excluded panel actions and enabled interrupts on every storage
access. Hardware driver programming, XYZ refresh and external mesh transport are
explicit adapters, not claimed actual hardware executions.

The existing EEPROM write-path and mesh-calibration fixtures now accept typed
patches through the real patch-mask helper. Their prior scenario assertions are
preserved. Existing EEPROM storage/codec/default/roundtrip/fault tests and the
actual-source mesh-calibration replay also pass against the root repair.

The implementation commit `651183640c70504711ed20f7461d340f3c19f332`
passed exact [Canonical #1849](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242095722),
[Native/CMake/pair #285](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242095792)
and [Supplemental #805](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242095783).
The original Canonical ZIP is52756770 bytes, SHA256
`7e8e48543ef912b447003dccb21ed304932e9539405ed926c6610e13551e4a2e`.
All306 actual-source cases,38 explicitly absent cases,10 linked Direct cases
and4 cache/reset cases are accounted for; these totals are across four boards.
The native pair comparison resolves every application difference and binds
the exact Canonical artifact. Startup/recovery, P0 software and IRQ gates pass.

| Board | Raw Flash | Delta from S3.129 | Static SRAM | Local microstep UI frame, before → after | Recovery boundary free |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 244662B | +360B | 5779B | 49 → 78B | 9034B |
| RF2000 | 251116B | +420B | 5743B | 54 → 85B | 2580B |
| RF2000v2 | 251120B | +420B | 5861B | 54 → 85B | 2576B |
| RF2000-X44 | 246982B | +360B | 5758B | 49 → 78B | 6714B |

Static SRAM is unchanged. Both256-byte recovery margins remain intact;
padded application sizes add256 bytes to raw Flash. The local `persist`
frame remains11 bytes. The existing maximum foreground diagnostic and its
conditional P0 reserves855/817/699/808 bytes are unchanged, while the reviewed
global reserve remains null. Local frame measurements do not establish a
global stack bound. This is a necessary cold-path correctness repair, with
no hot-path speed claim.

Its documentation-only archival follow-up preserves every firmware and test
byte. Retained reports distinguish the original failure, host repair controls
and new AVR images. General E arrival/service/lag, foreground completion,
global stack and Task0032 C–H obligations remain open. `releaseProof=false`;
FLASH FORBIDDEN.
