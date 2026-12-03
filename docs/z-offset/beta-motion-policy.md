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
