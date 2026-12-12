# M3912: pressure-responsive automatic priming/start line

This guide includes the standard SenseOffset context integrated through [PR#259](https://github.com/Nibbels/Repetier-Firmware/pull/259). Its [current closeout and exact qualification state](../../coordination/tasks/Task0043.md) remain authoritative. See the [M3912 state ledger and historical verification results](m3912-state-boundary.md) for predecessor source `0de751f` and [motion evidence](../motion-timing.md#performance-measurements-and-acceptance). Optional automatic force-reference acquisition and P selection are not installed; they belong to deferred [Task0045](../../coordination/tasks/Task0045.md) and are not a requirement for completing the standard controller.

**Coordinate reference and verified limitations:** [G-code Z, physical Z compensation and E logical timeline](coordinate-frames-and-extrusion.md). Normal speed override and DMS speed control are separate.

## Intent

**Mechanical interpretation:** high DMS force produces an audible, simulated **braking effect**—like a chainsaw entering wood—because firmware progressively lowers the XY stepping speed and, as necessary, E flow. This is not an indication that the stepper motors are out of power. The intent is to relieve nozzle load **without learning a new Z-offset from priming force**.

The priming line fills and clears the nozzle before the first model layer. `M3912` temporarily activates Digit Flow Compensation so high measured force causes **slower movement and less extrusion**.

Generated priming runs at nominal Z=0.35 mm with scanned-bed compensation. The runtime phase flag identifies its moves. The former 0.352 mm exclusion was chosen to distinguish priming from common first-layer heights. Any otherwise eligible model layer can now be learned at that height.

## G-code and generated moves

Example `M3912 I2 E20 F18`. Implementation requires idle/printing job, no active scan, commissioned/calibrated heaters, homed axes and enabled bed Z compensation, and rechecks job/scan after the queue/Z wait.

| Option | Meaning | Default / bounds |
| --- | --- | --- |
| `I` | Count of back-and-forth lines | 2; clamps 1..5 |
| `E` | Scaled priming extrusion quantity (not raw absolute E) | 20; clamps 10..30 |
| `F` | Nominal priming line feedrate | 15 mm/s; clamps 5..50 |
| `S`, `P` | DMS lower and upper response thresholds | 1500 / 4500 digits; overrides require both, sorted absolute values, lower >=500 and upper >=lower |
| `Y` | Starting Y location | Default 23 mm + tool ID; supplied Y bounded to 0..half Y travel |

Before priming, the command waits for queue and Z compensation; saves current flow profile and E state; temporarily sets Digit Flow strengths to **−70% extrusion** and **−83% speed**, using the above DMS thresholds. The admitted steady DMS-only minimum throughput is 0.30×0.17=5.1% of unregulated nominal extrusion rate, not a physical minimum during braking or inhibit. [Factor ordering and coupling](coordinate-frames-and-extrusion.md#dms-speed-is-orthogonal-to-user-speed-override).

It then generates alternating lines and advances E. Each line is broken up with a `0.0025` fractional increment (approximately **400 queue segments per line**, not '100' as the old code comment states). This allows new segments to incorporate updated pressure-dependent extrusion multipliers. Speed target reduction is applied at runtime to queued XY-primary energy/period planning in the step executor, not only to newly enqueued segments. The play key and command-block path can interrupt the priming sequence.

The authoritative [state ledger](m3912-state-boundary.md#cacherestore-ledger) distinguishes a settled queue/Z wait (normal or play-key skip, restores logical E and remainders) from cancellation (no snapshot restore over the terminal state). It also records always-restored settings, neutral factors and layer markers.

## How pressure changes flow vs speed

**Material.** `DigitCompensation` updates its extrusion factor from the filtered DMS force and the profile limits. `PrintLine::prepareQueueMove()` multiplies newly planned E increments by that factor. With the current −70% intensity, maximal response aims at **30% of nominal extrusion**.

**Speed.** `DigitCompensation` moves its feedrate factor toward the pressure-dependent target by 0.01 per update. It publishes the reciprocal as a fixed-point scale for **queued XY-primary** rate targets. With the current −83% intensity, maximal response aims at **17% of nominal speed**; the energy ramp and actual service still govern achieved speed. [Filter and factors](../../Repetier/DigitCompensation.h)

The adaptations depend on DMS processing and queue timing; they are not guarantees of a precise physical flow or pressure.

On the current Task0043 branch, ordinary Digit Flow retains its `currentZ > g_min` eligibility, while SenseOffset uses the independent [executed model-height minimum](sense-offset.md#executed-model-height-minimum). During generated priming the flag enables Digit Flow eligibility and excludes the line from model-height learning and SenseOffset correction regardless of `g_min`. Without Z homing, previous `g_min/g_max` values can still affect the scanned-bed fade during priming.

## Distinctions to preserve
- Priming line: **pressure → reduce speed / reduce E**.
- True first model layer: **pressure above limit → bounded increase of clearance via SenseOffset**.
- Heat-bed mesh applies in both cases; adaptive first-layer height must refer to the **model**, not the priming line.
- Normal emergency pause/stop thresholds are additional independent protections.

## Manual start lines

Task0043 retires M3909, its queued enable task and AutoStart. A manual prime has no separate activation/off sequence and is ordinary deposition for the model-height minimum. The intended `M3912` workflow identifies its own generated prime and excludes it; no manual-purge inference is installed.

An otherwise eligible manual line below the model establishes a lower minimum, so the subsequent higher model layer cannot learn new SenseOffset; this is outside the intended workflow. A line at the same minimum retains its learned live clearance into the model. If the model starts below an eligible higher manual line, actual activation at that lower height resets only transient SenseOffset before fresh learning. Selected P and deliberately transferred manual clearance remain unchanged. These are the [selected height/lifetime rules](sense-offset.md#executed-model-height-minimum), independent of bed-profile fade.

## Source
- [M3912 generation, overrides, save/restore](../../Repetier/StartLine.cpp)
- [DMS → E/feed factors](../../Repetier/PressureFeatures.cpp)
- [E factor at planner time](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/motion.cpp#L149-L168)
- [Feed target at ISR energy arm](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/StepExecutor.cpp#L638-L669)
- [Phase flag and first-layer detection](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/Repetier/motion.cpp#L190-L210)
- [Original changelog explanation](../../changelog.txt#L1005-L1013)

The former −75%/−90% profile (25%/10% targets) and its measurement interpretation are [historical](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/first-layer-control/automatic-start-line.md#how-pressure-changes-flow-vs-speed); do not use them as current defaults. M3913/M3914 are unrelated retired automatic filament programs; see [first-layer entry](README.md#usb-print-start).
