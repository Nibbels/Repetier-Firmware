# Beta scan: per-request gentle XY acceleration

## Selected behavior

The scan's queued XY positioning can pass an optional `uint16_t
xyAccelerationLimit` as the eighth argument to
`Printer::queueRelativeMMCoordinates`. The default is zero; all ordinary
callers retain that no-op default. The scan caller selects 500 mm/s² per moving
XY axis and its own 40 mm/s feed ceiling. These are beta operating choices,
not measured resonance-optimal settings.

The optional value flows through `PrintLine::prepareQueueMove` to the optional
sixth argument of `MotionPlanner::prepareCheckedMove`. A nonzero request rejects
Z/E or ordinary-host misuse. Within unpublished preparation, the file-local
`prepareAcceleration` combines each calibrated axis limit with its requested
scan cap before one shared primary-step projection and fixed-point scaling.
The previous separate `limitXYAcceleration` pass is removed. Global calibration,
ISR logic, stored parameters, prepared geometry and normal path speeds remain
unchanged. The cap applies to each axis, so a diagonal's path-vector acceleration
can exceed the per-axis number while each X/Y component respects it.

The first beta kept `prepareCheckedMove` unchanged and applied a second pass.
The resource correction shares its existing acceleration arithmetic instead;
default-zero preparation retains the original numeric result and skips scan
product/guard work. No direct-Z executor or ramp change is part of this patch.

## Conservative arithmetic

For each moving axis a with n_a steps and N primary steps, the ideal cap is

`primary_acceleration * n_a / N <= requested_mm_acceleration * steps_per_mm_a`.

The binary32 product on the right can round upward. The helper takes its
immediate lower binary32 neighbor before truncating to an integer axis-step
cap. That lower neighbor is below the exact product even if multiplication
rounded up. The smaller of the calibrated and scan axis limits enters the
existing exact uint64 projection and downward integer division. This equals
the former two-stage result: for positive N/n, projection of min(A,C) equals
min(floor(A*N/n),floor(C*N/n)), and the minimum over axes is unchanged. No
conservative replacement that slows unequal-calibration diagonals is used.

At a common exact product this deliberately gives up one axis step/s². For
160 steps/mm and the selected 500 mm/s², the axis cap is 79999 steps/s², or
499.99375 mm/s². That small conservative loss avoids an additional exact-float
product decoder and keeps the existing primary-step geometry contract.

Requests below ACCELERATION_MIN_XY (100) are rejected. A result with a zero or
unrepresentable fixed-point acceleration coefficient is rejected rather than
rounded upward. Validation and scaling use local variables; rejection leaves
both previously prepared acceleration fields unchanged. A product at least
2³¹ cannot constrain the checked existing primary acceleration (below
1024000000), so no out-of-range float-to-integer cast is attempted.

## Local diagnostic evidence

`tests/scan-motion-policy.py` extracts actual shared acceleration preparation,
uses the real `MotionNumericDomain.h`, and compares 4657 cases to the former
two-stage result and exact rational physical bounds. Cases cover unequal
persisted limits as well as axial/diagonal/unequal calibrations, unequal
step ratios through signed-32 endpoint sizes, representable lower limits,
large caps, and NaN/infinite/negative invalid calibration inputs. Twelve
additional controls use the real signed int32 delta type and reject negative,
INT32_MIN and inconsistent primary geometries.

- 4520 admitted cases, including 960 zero-default cases that exactly match
  uncapped preparation and its existing fixed-point coefficient.
- 137 rejections with both acceleration fields unchanged, including conservative minimum
  coefficient boundaries and explicit invalid requests.
- Every admitted nonzero result satisfies the independently evaluated exact
  rational per-axis acceleration inequality and does not exceed the old limit.
- The scaled timer coefficient matches the existing binary32 scaling contract.

The test passes locally with `-Wall -Wextra -Werror`. This is preparation
arithmetic coverage, not an actual trajectory/IRQ/AVR timing or hardware
qualification. Root owns canonical CI, four linked image/resource comparison
and integration.

The existing Pause replay also executes the actual queue entry and shared
planner on an unequal-calibration diagonal. It verifies the exact secondary
axis cap, refusal of Z/E/ordinary-host misuse before publication, and a following
default-zero move that retains the original calibration limits. All original
pause/extrusion/fault and motion assertions remain active. Actual flash savings
require a new linked image; source deduplication alone is not a size result.

Files modified: Printer.h/.cpp, Motion.h/.cpp, MotionPlanner.h/.cpp, and the new
dedicated test. The missing MotionNumericDomain.h was copied unchanged from
target7c into the partial local snapshot for the test (Git blob
9b84495076084ac670e8370179d8a8232f22e2b9); it is not a source modification.

The final Printer.cpp delta is checked against the scan branch predecessor
(f2c70a17), not only the target baseline: all pre-wait/post-wait extrusion
rejection guards during calibration and existing operator messages are
preserved. They must survive the optional-argument integration.

## Delayed-refill E-arrival proof on the scan branch

The Task0032 source proof at `46db48fa` bounds nominal E arrivals for a
declared, ordered chain of ordinary queued host moves. Before execution the
manifest specifies each record’s primary slot count N, absolute E count and
sign, and integer primary-rate ceiling V. The proof includes E-free records and permits arbitrary
publication delays. A terminal prefix ends the entire epoch. It grants no
permission to truncate a record and then resume with its successor.
[Original proof and premises](../../coordination/tasks/Task0032-refill-arrival.md).

At `21d33142`, four of the eleven source pins in
`tests/task0032-refill-arrival.py` change. Their transfer rests on the following
properties of the published records.

- `Printer.cpp` and `Motion.h` retain the ordinary `publishGCodeMove` call
  with endstop abortion disabled. The new trailing acceleration limit defaults
  to zero. The internal scan XY call supplies a nonzero limit, zero Z/E
  displacement and enables endstop abortion. It falls outside the declared
  ordinary host chain. The extrusion guards around the queue-space wait may
  reject a request before publication.
- `Motion.cpp` prepares the same integer deltas with the same extrusion
  quantizer. The new check rejects nonzero caps on ordinary host moves or on
  actual quantized Z/E motion, before any modal or queue publication. A
  successful ordinary move still commits its prepared E state, updates
  lookahead and publishes in ring order. An undeclared intervening scan move
  is outside the proof, even if it carries zero E.
- `MotionPlanner.cpp` computes the same V from the requested and per-axis
  intervals before calling the extracted acceleration helper. With the
  default-zero limit, each moving axis retains its calibrated limit and the
  same integer projection onto the primary axis. The helper writes only the
  two acceleration fields on success. It cannot change N, E, direction or V.
  The bound permits every ramp whose boundary rates stay within V. Each
  completed logical slot still takes at least ceil(16,000,000 / V) ticks.

The seven other pins retain exact byte identity, including the ring,
step executor, profile representation and extrusion quantizer. The manifest,
subwindow, terminal-prefix and counterexample controls and the eleven-file
digest gate remain in force. Timer service, real host admission and whole-image
replay retain their separate evidence requirements.

### Transfer for automatic mesh activation

Two source pins changed. In `Printer.cpp`, a scan admitted during a queue-space
wait can now reject an ordinary move before publication. The new print-start
hook runs only after successful publication and may arm pressure learning.
Direct-motion admission separately excludes foreign jogs during scans.
None of these paths edits the prepared primary slot count, E magnitude or
direction, rate ceiling, or ring order of an admitted ordinary host record.
In `StepExecutor.cpp` the two queue-task handlers for manual compensation
activation and deactivation were removed. Neither was an ordinary move.
The ordinary move executor and the nine other pinned files retain their
previous contents. The existing source-pinned controls run against these
revisions. Instruction timing and IRQ bounds still require the linked image.
