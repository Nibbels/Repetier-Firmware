# SenseOffset / SensiblePressure

> **Standard SenseOffset, 2026-12-12.** The controller passed the exact candidate qualification recorded in [PR #259](https://github.com/Nibbels/Repetier-Firmware/pull/259) and was integrated at Main `4f169e38`. The [Task0043 checkpoint](../../coordination/tasks/Task0043.md) distinguishes its Main-push checks and the subsequently requested closeout/removal work. M3909, its queued enable task and AutoStart are retired. Historical #117 command and sampling descriptions are not the current operating procedure.

## Why it exists

Wessix proposed, and Nibbels coded, a safeguard for printing very close to the heated bed. If a nozzle-to-bed gap is too small, material must flow radially through a thin opening. This can create substantially more resistance than the nozzle outlet alone. For a 0.4 mm nozzle, the nominal circular outlet is `pi*r^2 ~= 0.126 mm^2` (`r=0.2 mm`). A crude annular side-area comparison `2*pi*r*dz` gives `~0.025 mm^2` at `dz=0.02 mm` and `~0.126 mm^2` at `dz=0.10 mm`. **This is geometrical intuition, not a hydrodynamic law**; real viscous/non-Newtonian resistance depends on gap geometry, flow and temperature. The strain gauges measure force, not direct fluid pressure.

SenseOffset responds to **excessive DMS digits** by increasing nozzle clearance incrementally and never reducing it again just because measured force fell. High readings may also be caused by a clog or temperature/material/feed problems; thus changes must be limited.

The former Digit-Z reversible force-to-Z estimate is retired. SenseOffset retains learned first/minimum-layer clearance, for example as the printer warms and the gap drifts; falling force alone does not withdraw it. [Retired Digit-CMP behavior and dynamic-response concerns](../z-offset/digit-cmp-flash-reserve.md)

## Settings and lifetime

`Printer::senseOffsetControl` owns one saved P/S pair, one volatile selected P and the observation history. `Printer::zOffset` owns the resulting live clearance. P is a positive force threshold in **digits**, legal from **500 to 11000**, with factory default **7500**. S is the shared maximum live clearance in **µm**, legal from **1 to 300**, with factory default **180**. There is no separate volatile cap, zero/off setting, AutoStart mode or M3909 activation operation. [Settings domain](../../Repetier/SenseOffsetSettings.h) · [Controller](../../Repetier/SenseOffsetControl.h)

Under **Configuration → DMS-Features → SenseOffset**, the settings menu calls P **Level** (digits) and S **Max** (um). The saved S domain is1..300 µm; the existing LCD editor moves in10-µm steps and clamps to10..300 µm. For existing host consumers the EEPROM report labels remain `SenseOffset cap [Digits]` for the force threshold P and `SenseOffset peak offset [um]` for the clearance cap S. These two uses of “cap” describe different quantities; the digit value is not a measured gap. The quick status-page number after `@` or `^` is the live P, while settings and the EEPROM report describe the saved default. [Menu labels](../../Repetier/UiLang.h) · [Unchanged host labels](../../Repetier/Communication.cpp)

SenseOffset supplements calibration rather than diagnosing its cause. Before choosing P/S, use the normal bed-reference/mesh procedure and check nozzle condition, actual extrusion, temperature, material, speed and the first layer. A high force reading can also indicate a feed or hotend problem; increasing P or the clearance cap is not evidence that the underlying condition has been corrected. A low force reading also does not prove sufficient material delivery or a correct gap. Historical “+20%” advice is not a selected rule, and factory7500/180 are defaults, not universal material or safety limits. [Calibration and retained measurement limits](../z-offset/scans-and-persistence.md)

Live panel P edits are volatile and do not write EEPROM. Explicit persistent settings hold the saved P/S pair; normal learning does not save either P or learned clearance. Accepted Stop, regular print completion and a fully successful settings load begin a new selection from the saved P. G28, pause/resume, ordinary idle gaps and temporary loss of compensation preserve selected P. Physical reference, live-clearance and observation resets remain separate from this selection lifetime. Optional M3912 force-reference acquisition and automatic P selection belong to deferred [Task0045](../../coordination/tasks/Task0045.md). They are not installed and are not needed to complete Task0043. [Current contract and historical decisions](adaptive-sense-offset-settings.md) · [Selection owner](../../Repetier/Printer.cpp)

**Quick correction during print start:** on the second normal status page, `Adjustment` (`ui_page_mod`), Right increases the live P and Left decreases it. Each press uses 100 digits when the current P is below2000 and250 digits from2000 upward, clamped to500..11000. One press makes one change; these two actions do not auto-repeat. The third display row shows the live P, not merely its saved default. This changes the current selection without entering the settings menu or writing EEPROM; the edit also revokes old measurement authority. Lowering P can make subsequent qualified learning respond sooner, while raising P does not undo clearance already learned. [Status-page dispatch](../../Repetier/Ui.cpp) · [Panel actions](../../Repetier/UiActions.cpp) · [Step and range](../../Repetier/SenseOffsetControl.h) · [Actual 16×4/20×4 key and display replay](../../tests/task0043-panel-live.py)

Reducing the cap limits future positive increments; it does **not** withdraw already applied clearance or move the nozzle closer. Likewise, a lower force reading does not reduce the live correction. A lower eligible printed height or loss of compensation has its own explicit transient-reset behavior.

## Input, gating and response

The foreground processes actual `StrainGauge` conversion events. SenseOffset has **no fixed 50 ms sample cadence** and cannot count repeated reads of the same cached conversion as new force evidence. Trigger confirmation, unique conversion identity, freshness and uninterrupted context must all hold. The separate Digit Flow and pressure-protection sampling policies are unchanged. [ADC service](../../Repetier/StrainGauge.cpp) · [Application](../../Repetier/PressureFeatures.cpp)

- Learning requires ordinary queued printing at the executed-height minimum, referenced axes, enabled bed compensation, a ready active hotend and continuing positive deposition evidence. Prime, pause, direct motion, blocked output, overtravel, terminal/fault state and invalid or stale thermal/ADC data prevent it.
- The first numerical decision needs **10 accepted fresh conversions**. If the context and applied clearance remain unchanged, the retained half-window permits another decision after **5 additional conversions**. Every completed decision retires its deposition evidence; a subsequent increase needs new executed positive nominal E-step evidence, accounting for outstanding nominal extrusion, even when the preceding decision requested zero. These counts do not specify a fixed wall-clock response time or measured filament flow.
- The gain uses the **absolute** average corrected reading. Above P, a warranted correction requests at least **1 µm**; larger deviations can increase the request, while the existing gain tapers as clearance approaches the cap. A completed decision can also request zero.
- An actual change in applied SenseOffset or a context/settings interruption clears the entire numerical history. The next decision therefore starts with ten fresh conversions. Interrupted or rejected evidence cannot be revived merely because the same context or setting value returns.
- After a logical offset change, learning waits for actual coupled bed-compensation target publication, physical Z settlement and a conversion that starts strictly later. Ordinary mesh tracking does not repeatedly rearm this one-time offset-change gate.
- `ZOffset` converts calibrated reference, manual adjustment and live SenseOffset to `effectiveSteps()`. The final increment publication retains the observation, freshness, terminal, heater-lease and moving-queue guards. [Offset owner](../../Repetier/ZOffset.h) · [Offset ledger](../z-offset/offset-ledger.md)

This remains a bounded, positive-only clearance controller. Neither its cap nor a high-force reading diagnoses whether the underlying cause was clearance, a clog, temperature, material or feed.

## Executed model-height minimum

SenseOffset uses `Printer::senseOffsetMinimum`, independently of the bed-profile fade boundary. Eligible heights satisfy **0 < nominal machine Z < calibrated 1 mm**, after work-offset transformation and integer step quantization. Only actual activation of an eligible ordinary flat positive XY/E move establishes or lowers the minimum; planning a future lower segment cannot reset the current path's clearance. Travel, E-only motion, retracts and generated `M3912` prime do not establish it. [Minimum owner](../../Repetier/SenseOffsetMinimum.h) · [Step execution](../../Repetier/StepExecutor.cpp)

Equal-height deposition can learn when all other gates hold. Higher deposition pauses learning and retains both the minimum and live clearance. A later lower eligible segment lowers the minimum and requests a foreground reset of **transient SenseOffset only**. Manual adjustment, calibrated reference, mesh and selected P remain unchanged. The reset and new Z target must settle before fresh learning; a pending old increment cannot restore the retired clearance. Returning from a Z-hop to the same minimum may resume with fresh evidence.

Bed-profile fade / ECMP and ordinary Digit Flow retain their existing `Printer::layers.fadeStartSteps()` policy. That boundary no longer gates SenseOffset. Generated `M3912` priming excludes itself from SenseOffset and permits its force brake independently. Manually scripted priming remains ordinary model deposition; its [height and clearance consequences](automatic-start-line.md#manual-start-lines) are intentional, without a purge detector.

## Pause and resume

An accepted pause immediately revokes the observation and suspends learning through retract, park, jog, reheat and return. The foreground resets the whole numerical history even if pause and resume occurred between DMS service visits. The live offset and selected P are retained while bed compensation remains active. The Mod Menu can still adjust the offset manually. [Pause and stop arbitration](../motion-timing.md#planner-and-executor-boundary) · [PrintPause](../../Repetier/PrintPause.cpp)

The bed profile and fade use the frozen print position. Parked manual extrusion no longer adds a reversible force-dependent Z term because Digit-Z is retired. Existing SenseOffset clearance remains; independent pressure-triggered protection retains its own behavior. After return, SenseOffset needs ten fresh eligible conversions and new deposition evidence before it can add clearance. [Pressure handler](../../Repetier/PressureFeatures.cpp)

The maintained [pause/sense regression](../../tests/pause-sense-offset.py) exercises these owners; its current qualification status is recorded in the [Task0043 checkpoint](../../coordination/tasks/Task0043.md). The shared pressure handler also inhibits the common physical E writer on a completed out-of-range stop average; a subsequent valid in-range average releases that reason. Pause, stop and SenseOffset control remain independent mechanisms. [Pressure path](../../Repetier/PressureFeatures.cpp)

## Intentional manual persistence of learned clearance

The intentional **5 µm** live transfer into the EEPROM-backed manual adjustment remains unchanged, with approximately unchanged total clearance. It is specified once in [Mod Menu DOWN→UP procedure and edge cases](../z-offset/history-and-workflows.md). A later transient SenseOffset reset does not remove clearance already deliberately transferred into the manual adjustment.

## Relevant source
- [Controller and runtime state](../../Repetier/SenseOffsetControl.h)
- [Shared strain-gauge sampling](../../Repetier/StrainGauge.cpp)
- [Configuration defaults](../../Repetier/Configuration.h)
- [Original intention in changelog](../../changelog.txt#L1775-L1784)
