# RFx000 firmware module reference

Read [AGENTS.md](../AGENTS.md) first. This file contains the module-specific instructions relocated from AGENTS.md without removing any technical requirement. Read the relevant sections before editing or testing those modules; for cross-module work read all affected sections. Paths in code spans are repository-root-relative.

## First-layer, coordinate frames and extrusion

**Verified coordinate semantics.** `Printer::layers` owns the pending and confirmed model layers and both fade boundaries in nominal planned Z steps. The foreground compares them with the nominal position executing in `ZMotion`. The M3912 patch restores the incoming logical E coordinate. [Coordinate frames and extrusion timeline](../docs/first-layer-control/coordinate-frames-and-extrusion.md) · [M3912 patch](https://github.com/Nibbels/Repetier-Firmware/commit/5f848c9a5cd0347c6d45fd9d3f13afd7344cb775)

**Extrusion planning.** `Printer::extrusionPlanner` owns the last queued logical E and fractional base step. Use `Printer::setEPositionMM()` to synchronize the current and queued E reference while retaining the fractional step. [Extrusion planner](../Repetier/ExtrusionPlanner.h)

**Geometric extrusion compensation.** `Printer::extrusionCompensation` owns the ECMP ratio and fractional extra step. The foreground prepares the ratio and publishes it alongside the Z correction target under interrupt protection. The timer accounts for the E direction and normalizes the remainder between pulses when advance is off. [ECMP](../Repetier/ExtrusionCompensation.h)

**Move targets.** `Printer::moveTarget` owns the retained machine-space millimetres, their fractional carry and the work offset. The planner asks for these values before rounding to steps. [Coordinate targets](../Repetier/MoveTarget.h)

**Manual travel.** Host G0/G1 motion requires referenced X, Y and Z. “Manuell fahren” opens the same page at idle and in a settled pause. Left/right moves X. Up moves the bed backwards (Y−), down moves it forwards (Y+). The bed keys move Z. A tap requests 1 mm in XY or 0.1 mm in Z. Holding a key accelerates until release, an endstop or the travel cap. An unreferenced axis uses a slower, shorter move. Establish its reference through homing. Each visit displays motor displacement since entry. [Panel motion](../Repetier/PanelMotion.cpp) · [Input replay](../tests/panel-jog.py)

**Motion handoff.** The panel uses the Timer1 direct slot. At idle the motion owner transfers the executed jog distance to the nominal position before the next host move. During a pause it retains the direct displacement for the return to print. E keys deliver individual filament increments. Play waits for the physical E balance and jog braking, then uses the existing reheat and return sequence. Buffered commands retain their order. [Pause](../Repetier/PrintPause.cpp) · [Host dispatch](../Repetier/Commands.cpp)

**M3912 uses an isolated pressure-braked priming phase.** `Printer::startLine` owns the phase, generates its moves and restores the temporary state after draining the queue. High DMS force progressively constrains XY speed and reduces E flow, like the audible change when a chainsaw enters wood. Manual start code enables SenseOffset with `M3909` after priming. [State ledger and test plan](../docs/first-layer-control/m3912-state-boundary.md)

**Design essentials.** DMS measures strain-gauge force. Excess force may indicate inadequate nozzle clearance, a clog or material, temperature or speed differences. SenseOffset (`M3909`) adds bounded positive clearance on the first layer. Bed-profile compensation follows the scanned bed, then fades its XY variation across later layers with geometric E-material compensation (ECMP). `M3912` primes at nominal Z=0.35 mm and suspends layer learning and SenseOffset for the duration of the line. The learned `fadeStartSteps()` boundary controls both the start of profile fade and eligibility for SenseOffset.

**Bed compensation.** `BedCompensation` calculates the bed-profile correction and ECMP ratio from executing nominal Z, planned layer bounds and a mesh reader. `recalculateZCompensation()` adds the effective offset and active Digit-Z, then publishes the Z target and ECMP ratio together under interrupt protection. [Calculation and test cases](../docs/first-layer-control/z-compensation-and-ecmp.md)

**Digit compensation.** `Printer::digitCompensation` owns the DMS filter, the Digit-Z switch, the Digit Flow profile and its live factors. Keep sampling and regulation in the foreground. Timer1 reads the atomically published `intervalScale()` for queued XY moves. M220 and M221 still control the user speed and flow overrides. Run `python3 tests/pause-sense-offset.py` for the DMS sample and M3912 replays. [DMS controls](../docs/development-roadmap.md#job-boundaries-and-dms)

**Strain gauge.** `Printer::strainGauge` owns single-shot ADS1100 acquisition, the last eight raw samples and the Digit Homing reference. The foreground advances hardware TWI without waiting. Consumers copy the latest sample, and probe increments require a conversion started after Z settled. [DMS acquisition and scan timing](../docs/z-offset/scans-and-persistence.md#shared-dms-acquisition) · [ADC and bus replay](../tests/twi-transfer.py)

**SenseOffset.** `Printer::senseOffsetControl` owns the active limits, AutoStart and the pressure learning window. `ZOffset` owns the applied clearance. The foreground proposes an increment from one snapshot of the limits and checks that snapshot and the print phase when applying it. The step queue can activate stored limits during the calculation. [SenseOffset settings and replay](../docs/first-layer-control/sense-offset.md)

**DMS pressure protection.** `Printer::pressureProtection` owns the limits and sampling windows. The foreground requests pause and stop actions and publishes the E inhibit with the output owner. [Pressure checks](../docs/development-roadmap.md#job-boundaries-and-dms)

**Print start.** The standard USB start sequence runs `G28` before enabling bed compensation. Z homing restores the fade bounds and clears layer tracking, ECMP and live SenseOffset with its sample history. `M3079` runs the output move and disables the motors and bed compensation at the end of a print. [USB print start](../docs/first-layer-control/README.md#usb-print-start) · [Test scenarios](../docs/first-layer-control/test-scenarios.md)

## Motion planning, execution and travel

**Motion planning.** `MotionPlanner` prepares the step profile and owns the junction calculations. The planner updates queue slots in place and releases them with complete profiles. For a direct move, `Printer::offsetRelativeStepsCoordinates()` reserves the slot under interrupt protection, then the foreground plans and publishes the move. Replay early jog release and queue wrap with `python3 tests/pause-sense-offset.py`. [Planner and executor boundary](../docs/motion-timing.md#planner-and-executor-boundary)

**Motion buffer.** `MoveQueue` owns the 24 prepared slots. Foreground diagnostics can ask for the remaining XYZ and E paths and estimated running time. Keep the estimator outside the step interrupt. Review new pacing policies separately against the queue replay and the configured acceleration limits. [Buffer diagnostics](../docs/motion-timing.md#querying-buffered-motion)

**Axis calibration.** `Printer` owns steps/mm, travel, feedrate, acceleration and jerk. M201/M202 validate the whole command before publishing the selected print or travel limits and refreshing derived values once. Panel and EEPROM calibration changes stage raw values for `updateDerivedParameter()`. Tool selection applies its E calibration together. [Calibration and travel limits](../Repetier/Printer.cpp)

**Step execution.** `StepExecutor` owns both step clocks, cached primary-axis counts, pulse packing, direction and the feedrate snapshot for the panel. Timer1 selects the move and the executor runs its prepared profile. Keep hardware operations in the executor and check the AVR pulse traces when changing a hot path. [Executor](../Repetier/StepExecutor.cpp)

**Z motion.** `Printer::zMotion` owns the execution counters and travel rules. Use its operations for queued, direct, scan and compensation steps. A clipped nominal step or a step balanced by compensation can advance the path without an emitted pulse. Run `python3 tests/z-motion.py` when editing these paths. [Execution model](../docs/development-roadmap.md#z-step-execution)

**XY travel limits.** `Printer::xyMotion` owns executed nominal steps, motor position, direct displacement and skipped queue steps. Queued motion pays back skipped steps on the way back, including when the switch has opened. A direct retreat preserves the queued position. [XY limits and replay](../docs/maintenance-tasks.md#xy-travel-limits)

**Extrusion output.** `Printer::extrusionOutput` owns the Advance timer mode, pending E balance, pressure lead and motor inhibits. Settle the old motion before changing tool or Advance settings. On dual-tool machines, tool selection and manual offset adjustment check the executed XY displacement. A clipped T0/T1 offset leaves the selected tool active, invalidates the affected homing reference and locks ordinary movement until every affected axis has been homed successfully. A refused manual edit with zero travel preserves the old geometry. Check the shared inhibit before admitting new E or lead work. A pressure trip or abort clears the old balance under interrupt protection. Run `python3 tests/pause-sense-offset.py` for the handoff cases. [STEP ownership](../docs/motion-timing.md#step-and-direction-ownership)

**Pause and stop.** `Printer::pause` owns the pause phase and return position. Manual E uses direct steps and preserves the print's logical E and fractional carry. Once a manual jog moves filament, Play keeps that prepared position. `Printer::printJob` owns print admission, the menu's busy state and timed abort cleanup. Run `python3 tests/pause-sense-offset.py` when changing these transitions. [Pause and stop transitions](../docs/development-roadmap.md#pause-and-stop-transitions)

**Idle and shutdown.** `Printer::idleStatus` owns the pending Ready transition shared by the foreground and Timer1. `Printer::inactivity` owns the last activity time and the two persisted `M84` and `M85` thresholds. Use elapsed clock arithmetic through rollover and take the inactivity sample after preceding foreground services. [Lifecycle tests](../tests/pause-sense-offset.py) · [Timeout replay](../tests/machine-inactivity.cpp)

## HAL, calibration and persistence

**HAL events and ADC.** HAL owns pending periodic ticks and coherent temperature ADC publications. Each temperature controller records the ADC publication used for its °C value. Heater waits and calibration require a sample at most 100 ms old. The display, host temperature report and heatsink cooler allow up to 150 ms for ADC rotation and the next control pass. A failed conversion or sensor reconfiguration invalidates the value immediately. Positive heater grants require a one-use `HAL::HeaterSample` reservation. Timer3 owns heater leases, Timer5 owns expiring thermal-progress permission, and the reset-only watchdog is fed only on the completed regular/autotune handshake. [Safety requirements and candidate](heater-safety.md)

**PWM and switched outputs.** HAL owns heater and fan duty requests and part fan settings. X24 has one carrier byte (0=PDM, 1/2/3/7=PWM divider) and one raw min/max range. M106 S=1 maps to min, S=255 maps to max, M107/S0 maps to off. A zero-to-positive demand alone starts a 391-serviced-tick full-ON pulse (100.096 ms nominal); editing speed or settings while running does not renew it. The next serviced COMPB tick after zero demand drives X24 low regardless of phase. Carrier changes reset phase and divider state coherently; steady PWM compares the current duty with the phase on each divided tick. The configured maximum is a steady-state setting, not a transient electrical limit. PDM and PWM both interpret raw 255 as continuous HIGH. Configuration is local-panel only; no host edits. Physical fan start and current/voltage response remain unqualified. The RGB state machine was retired. X43 remains a physical connector reference on RF2000 family boards. [PWM](../Repetier/HAL.cpp) · [Board outputs](board-connectors.md#switched-outputs)

**Calibration scans.** The full bed mesh and single-point Z-offset scans share a point probe and a foreground pressure sampling service. The operator sets temperatures before the full mesh scan and starts it from the panel. `ScanSession` owns aborts and retries. `ScanProbe` owns the pressure bands and the preceding Z position. Keep contact, overload and hardware travel rules independent. Use the [scan handover](../docs/z-offset/scans-and-persistence.md) for the guarded-motion design and the [mesh replay](../tests/heat-bed-scan.py) and [Z-offset replay](../tests/z-offset-scan.py) for motion, retry, cancel and sensor faults.

**Scan parameters.** `ScanSettings.cpp` owns the active probe and grid settings. The panel changes the starting lift through the scan interface. [Scan settings](../Repetier/ScanSettings.h)

**Bed mesh.** `BedMesh.cpp` owns the working mesh, extents, active slot and reset-safe offset transfer. Use the mesh queries from the planner and panel. Both scan owners commit a successful change before reporting success. The flat fallback has no measured points. Run `python3 tests/bed-mesh.py` for persistence and grid boundary replays. [Mesh storage](../docs/z-offset/scans-and-persistence.md)

## Panel, print accounting and serial input

**Panel.** `UIDisplay::refreshPage()` requests a redraw. The foreground calls `serviceDisplay()` to format one row at a time and send up to four characters per visit. When the menu changes during a row transfer, the next characters come from the new page. A thermal fault switches to its dedicated panel. Runtime LCD reset returns to the foreground between timed phases. Key dispatch runs independently of pending redraws. `UiFormatting.cpp` reads published temperature and strain-gauge values, `UiSettings.cpp` handles edits and `UiActions.cpp` executes commands. The menu tables in `UiMenu.h` are instantiated once in the LCD translation unit.

**Print usage.** Legacy print-time/filament counters were retired in Task0034; the exact removal provenance is recorded in [Task0035](../coordination/tasks/Task0035.md).

### USB serial input: ownership, framing and recovery

See [USB serial communication](communication.md) for wire framing, command admission, acknowledgments, retransmission, terminal stop and the current service proof. The code entry points are [UsbSerial](../Repetier/UsbSerial.cpp), [GCodeInput](../Repetier/GCodeInput.cpp), and the [serial protocol replay](../tests/serial-protocol.py).
