# Beta resource-sharing candidate

The first image failed its budget; the exact failure remains in
[beta-first-build-failure.md](beta-first-build-failure.md). This repair removes
duplicate computation rather than changing the physical acquisition, acceptance
thresholds, compiler flags or recovery margins. The next hosted link decides
whether it is sufficient. No AVR resource or speed gain is asserted yet.

## Selected changes

- One centered two-pass regression serves the affine competitor, loaded suffix
  and fixed-knot hinge. One direct-residual loop computes all losses. Common
  append, comparison, coordinate conversion and drift bodies have explicit
  call boundaries. The previous separate regression bodies are removed.
- The 24-point trace and the same finite candidate set, strict support,
  affine rejection and ambiguity checks remain. No subtraction of large raw
  floating second moments is introduced.
- Default averaging extrema are zero until `begin()` assigns their sentinels.
  Internal `FitStatus` now has `Incomplete=0`, `Ready=1`; public scan-abort/wire
  codes are unchanged. Historical diagnostic datasets retain their old map.
  A zero-initializable scan object can avoid a Flash initializer, while using
  the same SRAM; actual linked sections must confirm the saving.
- The optional scan XY limit enters the existing exact calibrated axis
  projection once. The second projection/scaling implementation is removed.
- Repeated unloading and free-plateau checks share one function body each.

## Verified local behavior

The numerical set now has 376 cases, including 51 added signed-16 endpoint
clusters, broad coordinate ranges and null competitors. Both the preceding
kernel and the selected shared kernel identify the same 364 curves and reject
the same 12 affine/null cases. Maximum difference from the independent Python A
oracle is 0.006211511532455916 step, SSE 0.002007421741902604 digit squared.
See [pressure ownership and cost bounds](beta-pressure-service.md).

Actual Probe 17+96 and Cadence 144 fixtures pass. The complete 46-case dynamic
record still publishes 697/1436 points, completes 15 runs and accepts no
force-free contact. All published motor-step marks, decisions, aborts, movement
counts, elapsed model times and pressure peaks are identical. Only diagnostic
float values differ: five unrounded roots by at most 0.000061036 step,
62 slopes by at most 7.63e-6 digit/step and 65 accepted-fit SSEs by at most
0.000465393 digit squared. The data comparison decodes each source's own
FitStatus values. No older record is silently reinterpreted.

Motion validation now comprises 4657 exact cases (4520 accepted including 960
zero-default controls;137 refusals without acceleration-field mutation).
Full queue/planner integration, the existing 16 scan-extrusion guards and the
516096+32256 typed-domain comparisons pass. See [motion policy](beta-motion-policy.md).

The 24-point source bound is 41 candidates, 2657 point visits and 167 float
divisions. Sharing reduces separate loop bodies, not every operation count.
Host frames 224/96/64B are not AVR frames. The actual fit/caller/IRQ stack and
foreground interval still require measurement; a synchronous fit may not spend
nearly the whole 200ms thermal/progress window.

## Retained diagnostic data

[Shared-regression data and comparison](../../research/scan-beta-shared-regression-results.zip)
contains the raw 46 rows, manifest, unchanged summary, all numeric deltas and
source/map-based resource inventories. This is local diagnostic evidence;
the next canonical job repeats the active tests.

- Header SHA256: `9acd35e9bb14aab1496eef1dc1b46fb811d9561140a8a820cd885bb8d1dd990b`.
- Observation SHA256: `4a83a23a296c3139b6f3daf1b362e85a93104e5feb6d0e3561ef10851d70f4d0`.
- Manifest SHA256: `475e562d8a2209b034fbcf3bf3e3e15f99623e94a0da863a4144bac9edafd7ef`.
- Summary SHA256: `b847495cfdd5f536ff82401653ed50b05308763871a837b3a3bf4abe3269a128`.

Bundle bytes: 31888; SHA256: `e8dc0ef586f5c44ddcd60bee7938b759452d7a38bb3875d431cb41d16dd03140`.

## First shared-core build and access repair

Candidate `8d2bfc8816421925fdf51ab6aea7e3e6da6673b9`, identical-tree tested
merge `ea3417e401d75c107b7917c728d14c647c907496`, passed every canonical host
test and checkout cleanliness in run 1842; Supplemental 798 also passed.
Canonical 1842 and Native 278 failed during C++ compilation of the acceleration
helper, before producing a new image size: its free-function placement lacked
the existing `MotionPlanner` friend access to private `PrintLine` fields.
The repair makes that helper a private static `MotionPlanner` member. It does
not expose motion internals or change the arithmetic.

The actual hosted 376-case arithmetic results and all 46 dynamic rows equal the
local source-bound results above; the row bytes have SHA256
`4a83a23a296c3139b6f3daf1b362e85a93104e5feb6d0e3561ef10851d70f4d0`.
The original failed artifacts are retained at
[archive 52e00353](https://github.com/Nibbels/Repetier-Firmware/tree/52e0035392998ed290f7bcee1616b3b374fd7414/zscan/2026-12-03/beta-8d2bfc88-failure).
This host result is not a successful AVR qualification or new Flash measurement.
