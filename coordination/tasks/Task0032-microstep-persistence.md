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
unprotected. The original source-bound four-board reproducer records all 28
controls, including unchanged EEPROM bytes on rejection.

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

Normal Canonical, Native/CMake/pair and Supplemental qualify this exact commit
before further functional changes. Retained reports distinguish the original
failure, host repair controls and new AVR images. General E arrival/service/lag,
foreground completion, global stack and Task0032 C–H obligations remain open.
`releaseProof=false`; FLASH FORBIDDEN.
