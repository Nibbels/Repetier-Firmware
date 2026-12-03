# Beta scan: per-request gentle XY acceleration

## Selected behavior

The scan's queued XY positioning can pass an optional `uint16_t
xyAccelerationLimit` as the eighth argument to
`Printer::queueRelativeMMCoordinates`. The default is zero; all ordinary
callers retain that no-op default. The scan caller selects 500 mm/s² per moving
XY axis and its own 40 mm/s feed ceiling. These are beta operating choices,
not measured resonance-optimal settings.

The optional value flows to `PrintLine::prepareQueueMove`. A nonzero request
rejects Z/E or ordinary-host misuse. It is applied only after successful
`MotionPlanner::prepareCheckedMove` and before any modal, planner or queue
publication. `MotionPlanner::limitXYAcceleration` updates only the unpublished
slot's `accelerationPrim` and corresponding `fAcceleration`. Global calibration,
ISR logic, stored parameters, prepared geometry and normal path speeds remain
unchanged. The cap applies to each axis, so a diagonal's path-vector acceleration
can exceed the per-axis number while each X/Y component respects it.

Both `prepareCheckedMove` and `PrintLine::runScanMove` were independently compared
against live target 7c4f5c6064f1130f30f4ba297d42db8ba93c0558 after the edit: their
complete function definitions are byte-identical. No direct-Z executor or ramp
change is part of this patch.

## Conservative arithmetic

For each moving axis a with n_a steps and N primary steps, the ideal cap is

`primary_acceleration * n_a / N <= requested_mm_acceleration * steps_per_mm_a`.

The binary32 product on the right can round upward. The helper takes its
immediate lower binary32 neighbor before truncating to an integer axis-step
cap. That lower neighbor is below the exact product even if multiplication
rounded up. It then uses exact uint64 products and integer division to map the
axis allowance to primary acceleration. The final result is the minimum of
the previously prepared limit and the new axis allowances; it never raises
an existing lower limit.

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

`tests/scan-motion-policy.py` extracts the actual limiter into a small fixture,
uses the real `MotionNumericDomain.h`, and compares 4531 cases to exact rational
physical axis bounds. Cases cover axial/diagonal/unequal calibrations, unequal
step ratios through signed-32 endpoint sizes, representable lower limits,
large caps, and NaN/infinite/negative invalid calibration inputs. Twelve
additional controls use the real signed int32 delta type and reject negative,
INT32_MIN and inconsistent primary geometries.

- 4400 admitted cases, including 900 zero-default cases with both fields exactly
  unchanged.
- 131 rejections with both fields unchanged, including conservative minimum
  coefficient boundaries and explicit invalid requests.
- Every admitted nonzero result satisfies the independently evaluated exact
  rational per-axis acceleration inequality and does not exceed the old limit.
- The scaled timer coefficient matches the existing binary32 scaling contract.

The test passes locally with `-Wall -Wextra -Werror`. This is preparation
arithmetic coverage, not an actual trajectory/IRQ/AVR timing or hardware
qualification. Root owns canonical CI, four linked image/resource comparison
and integration.

Files modified: Printer.h/.cpp, Motion.h/.cpp, MotionPlanner.h/.cpp, and the new
dedicated test. The missing MotionNumericDomain.h was copied unchanged from
target7c into the partial local snapshot for the test (Git blob
9b84495076084ac670e8370179d8a8232f22e2b9); it is not a source modification.

The final Printer.cpp delta is checked against the scan branch predecessor
(f2c70a17), not only the target baseline: all pre-wait/post-wait extrusion
rejection guards during calibration and existing operator messages are
preserved. They must survive the optional-argument integration.
