# RFx000 firmware development roadmap

The target is **firmware designed for the RFx000 boards**. Keep Repetier-compatible USB printing while giving motion, print lifecycle, calibration and board drivers their own state and interfaces. The work covers RF1000, RF2000, RF2000v2 and the documented retrofits. The [maintenance list](maintenance-tasks.md) records individual fixes and verification results.

| Development block | Outcome |
| --- | --- |
| [Coordinate systems and motion compensation](#1-coordinate-systems-and-motion-compensation) | One accountable path for nominal geometry, direct motion, compensation and motor position. |
| [Print lifecycle and DMS controls](#2-print-lifecycle-and-dms-controls) | Explicit job and phase transitions, with consistent pressure control and reset behavior. |
| [Calibration and persistence](#3-calibration-and-persistence) | A traceable path from measured contact to the active and saved calibration. |
| [Motion smoothness and performance](#4-motion-smoothness-and-performance) | Smooth, accurate motion at useful print speeds, with time for UART, planning, temperature and DMS. |
| [Firmware structure and hardware variants](#5-firmware-structure-and-hardware-variants) | **Active.** RFx000 board drivers and machine services with a Repetier-compatible serial interface. |

Use the architecture below throughout the blocks. Calibration can progress independently once the live and saved offset semantics are clear. Evaluate timing changes after the coordinate behavior has a repeatable baseline. Review the scope of optional features before restructuring the paths that serve them.

## Shared goals and design choices

Two people can agree on a “better queue” while picturing different designs and results. One expects enough buffered moves to prevent pauses. The other expects the printer to start braking several moves before a tight turn. Both can see a full queue and still disagree about whether the work is finished.

Start with a representative example, such as a toolpath or a sample print. Describe what the operator should observe, how the design is expected to produce it and which properties of the example matter. A request to improve one property gives it priority for that step. The other goals still apply.

Revisit the example when choosing an algorithm, handing work over or finding that a better measurement leaves the original problem unresolved. **What could still go wrong on the printer if every current test passed?** A poor result may call for a fix to the code, a different algorithm or a change in what we optimize. As understanding improves, the goal itself can evolve. A short note in the existing task explaining what changed and why is enough.

If one answer could rule out several designs, ask early. Explain the behavior and its consequences in everyday terms so the decision makes sense even to someone who has never seen the task ID.

### Refactoring-Algebra

People and coding agents can both lose track of dependencies across modules. A maintainer should be able to check a change without holding the whole firmware in mind. First describe the behavior at the boundaries and the few facts a reader needs to connect them. Simplifying one path often reveals why a neighboring workaround exists. Among solutions that meet the [engineering requirements](../AGENTS.md#3-engineering-and-resource-policy) with comparable results, prefer the one whose correctness the next person can explain and check locally.

The [cleanup procedure](../.agents/skills/semantic-cleanup/SKILL.md#refactoring-algebra) distinguishes three cases.

- **Equivalent simplification.** For integer rates in the same units and type, `min(min(rate, limit), limit)` reduces to `min(rate, limit)` when both checks use the same fixed value and have no side effects. Reading a live limit twice across an interrupt needs a separate argument.
- **Necessary state.** Start with zero carry and request 3/8 of a motor step twice. The first accepted move schedules no base step. [ExtrusionPlanner](../Repetier/ExtrusionPlanner.h) carries the fraction forward, so the second schedules one step. Rounding each request independently would lose both fractions. Comparing only the first move would miss the difference.
- **Changed requirement.** The [old minimum jerk calculation](https://github.com/Nibbels/Repetier-Firmware/commit/634ef72b839cedd9a568d62b067ae33d468077a1) used square roots to raise low XY and Z settings for the old acceleration scheme. With distance-based acceleration, [jerk limits the velocity jump](../Repetier/Printer.cpp) and the [planner checks that limit at junctions](../Repetier/MotionPlanner.cpp). Retiring the floor changed behavior for low settings. The [history of the change](https://github.com/Nibbels/Repetier-Firmware/pull/147) preserves the rationale without keeping a second implementation.

## Architecture to test against the code

`MotionPlanner` prepares step profiles and updates lookahead. `MoveQueue` owns the buffered slots and `StepExecutor` owns the clocks, direction and step output. Timer1 chooses between Z compensation, direct motion and queued motion. `RF.cpp` coordinates the RF foreground services. `HeatBedScan` and `ZOffsetScan` own their scan phases and share the point probe. `BedMesh` owns the working grid and slot selection. `ExternalEeprom` carries the raw chip transfers. [Planner](../Repetier/MotionPlanner.cpp) · [Executor](../Repetier/StepExecutor.cpp) · [RF machine functions](../Repetier/RF.cpp)

### One owner for motion

`MoveTarget` owns the commanded XYZ/E coordinates in millimetres, the retained rounding remainder and the XYZ work offset. G-code resolves units and coordinate mode before planning. Machine-coordinate moves submit millimetres directly. [Commanded coordinates](../Repetier/MoveTarget.h)

`CartesianPlanner` owns the last queued XYZ step endpoints. A new rounded target produces an integer delta, and a steps/mm change expresses the saved endpoint in the new calibration. Z layer tracking reads the planned Z endpoint. [XYZ step planning](../Repetier/CartesianPlanner.h)

`Printer::zOffset` owns the saved manual offset, the live SenseOffset and their combined step count. EEPROM reloads preserve the live contribution, and calibration changes recompute steps from micrometers. `Printer::zMotion` owns executed Z positions, the homing state, travel limits and pulse accounting. The planner, DMS and bed calculations submit step requests to it. [Offset owner](../Repetier/ZOffset.h) · [Z motion owner](../Repetier/ZMotion.h)

`Printer::layers` owns the pending layer candidate, both confirmed layer heights and the two fade boundaries. The planner reports a move after determining its nominal step endpoint. Homing, priming and EEPROM motion finalization reset tracking at the configured Z resolution. [Layer state](../Repetier/PrintLayers.h)

`ExtrusionPlanner` owns the last queued logical E and the fractional base step carried across segments. The planner provides the requested E coordinate and flow and obtains an integer E step delta. `G92 E` synchronizes the commanded and queued logical references. The ECMP and advance paths add physical steps during execution. [E quantization](../Repetier/ExtrusionPlanner.h) · [Extrusion timeline](first-layer-control/coordinate-frames-and-extrusion.md)

`BedCompensation` calculates the bed correction and ECMP ratio from planned layer geometry, executing nominal Z and the scanned bed. It queries the local mesh depth when the profile or a fade boundary needs it. The foreground adds manual and live Z offsets before publishing the Z target and ECMP ratio together. The former force-following Digit-Z term is retired. [Calculation](../Repetier/BedCompensation.h) · [Publication](../Repetier/BedMesh.cpp)

Route movement and motion state changes through named operations such as queueing a move, jogging, homing, probing, parking, resuming and applying new calibration. G-code and the panel request the same operations where applicable. Give planning, pulse execution, compensation calculation and the print phases their own state owners behind that interface. Sensor sampling and storage supply inputs, and the UI reads snapshots.

Use that same view for firmware diagnostics and host replays. For a suspect move, show the active motion source, nominal target and progress, direct displacement, requested and applied correction, motor step count, and any endstop or inhibition reason. Track which operation changed the state. Sample at the points where this explains a transition, with pulse-level tracing reserved for test builds. This gives future fixes a single place to assert and observe motion behavior.

| Responsibility | State and handoff |
| --- | --- |
| Command and operator input | Interpret G-code units, work origin and coordinate modes. The USB host and the panel submit the applicable machine actions. Keep command parsing, display updates and storage access outside step execution. |
| Nominal motion planning | Own commanded endpoints, queued endpoints and the logical E timeline. Round XYZ to integer step endpoints and carry the established fractional state. Pass a defined segment to the executor and track its nominal progress separately from the motor position. |
| Compensation calculation | Produce targets in declared units from the nominal path, bed mesh, tool and offset state, and DMS inputs. Identify which stage applies bed fade, geometric E compensation (ECMP), Digit Flow and SenseOffset; the former Digit-Z term is retired. Publish a consistent target to step execution. |
| Physical motion execution | Account for motor steps actually emitted, corrections actually applied and planned steps suppressed by an endstop. Make arbitration among queued, direct, scan and compensation moves explicit. Keep the interrupt path bounded and define how foreground work reads or replaces shared state. |
| Print phases and calibration | Own transitions for homing, priming, printing, pause, resume and stop. Define which values reset, survive or are recalculated at each transition. Own calibration changes from measurement through activation and persistent save. |

Test whether `PrintLine` can become a queue entry with execution handled separately. Use a common motion execution interface for scan, homing, jog and print where their rules agree. Express the different rules at that interface, including probing past the Z-min trigger and compensating during paused printing. Use small functions and existing representations where they already express the behavior. [Coordinate frames and extrusion](first-layer-control/coordinate-frames-and-extrusion.md) · [Offset units and operations](z-offset/offset-ledger.md)

### Z step execution

`PrintLine` supplies the Z step request and its path type. `ZMotion` decides whether to emit a pulse, consume a step without a pulse or stop the segment's Z axis. Each emitted pulse updates the motor position through the same operation, including scan and homing diagnostic pulses.

| Motion source | Accounting and limits |
| --- | --- |
| Queued moves | Each due step advances nominal Z. Suppressed steps at Z-max accrue overtravel on the queued path. Returning from the limit consumes that overtravel before further nominal steps emit pulses. A queue move configured to stop at an endstop can terminate its Z axis. |
| Direct moves | Advance the jog or pause displacement only for steps accepted by execution. A clipped move ends at the accepted displacement. A held-button jog stops at Z-min contact. Homed single-step jogs can use the configured Z-min overtravel. |
| Z compensation | Keep the requested and applied correction separately. Positive pulses respect the configured maximum and the Z-max switch where fitted. Negative pulses respect the Z-min switch before homing and the overtravel limit after homing. A reachable opposing correction and a queued or direct step can advance together without a pulse. A correction held at a limit leaves the retreat step available. |
| Scan motion | Record displacement from the scan reference. Compensation pulses wait during a scan move. The approach stops at the homed Z-min overtravel limit and retreat is available at that position. |

Travel calibration updates the maximum, the Z-min overtravel and the quarter-millimetre wait threshold together. Loading the stored Z calibration preserves the physical overtravel distance. The wait calculation in the timer uses integer steps. [Execution rules](../Repetier/ZMotion.cpp) · [Z motion replay](../tests/z-motion.py)

### Cost on the ATmega2560

A small Z-pulse compilation probe used the repository's AVR-GCC 7.3.0 with `-mmcu=atmega2560 -Os -flto`. It checked the target, motor position and endstop before updating the pulse and two counters. Three standalone volatile 32-bit values and the same three values as private members of a static object produced byte-identical 226-byte Timer1 handlers. Each probe used 528 bytes of `.text` and 12 bytes of `.bss`. A deliberately out-of-line method generated a call and increased the handler's register pushes from 12 to 16. This establishes that the small encapsulated path can compile at the same cost. Complete firmware timing remains to be measured.

Use short, statically bound methods on the interrupt path, including the separate advance timer. Keep coordinate conversion and DMS filtering in the foreground. Transfer only the values needed for the next action, with brief interrupt protection for multi-byte state shared with the foreground. Compare linked AVR assembly, stack use, SRAM and pulse timing on the migrated path. Make the first migration earn its place by reducing the places that can change a value and by exposing the resulting motion state to a replay or trace.

The Z migration compiles with 3 more bytes of global SRAM per model. Compared with `97d0aee`, flash decreases by 12 bytes on RF1000, 34 bytes on RF2000 and RF2000v2, and 86 bytes on the RF2000 X44 retrofit. The linked Timer1 handlers contain no float-to-integer conversion for the Z compensation wait.

On the RF2000 build, an instruction trace of an idle tick with 400 steps of pending correction takes 504 CPU cycles, down from 600. The movement part of a one-step queued X tick takes 441 cycles, up from 435. A queued Z step with an opposing correction takes 372 cycles, up from 344. These traces use fixed inputs and exclude nested interrupts. Measure pulse spacing and timing headroom on the printer.

## 1. Coordinate systems and motion compensation

- **Define the coordinate path.** Trace G-code origin and units through nominal integer endpoints, executed nominal steps, direct or scan offsets, requested and applied compensation, and actual motor steps. Record where tool offsets and endstop-suppressed travel enter. For E, track logical position and base, ECMP and advance pulses. Use the trace to identify duplicate conversions, overlapping writers and places where one frame is read as another.
- **Use the Z motion owner as the baseline for the remaining refactor.** Pause transitions and the saved return position now belong to `Printer::pause`. Give bed and DMS calculations explicit inputs in nominal coordinates and outputs in correction steps. The step executor owns the execution counters. [Z step execution](#z-step-execution) · [Pause and stop transitions](#pause-and-stop-transitions)
- **Handle the pause boundary.** Every accepted pause invalidates the SenseOffset window. Park, jog, reheat and return retain the existing SenseOffset clearance, and print motion resumes with a fresh learning window. No Digit-Z force term is added. The host replay checks the return at equal DMS force after manual extrusion. [Pause verification](maintenance-tasks.md#pause-and-resume)
- **Verify movement end to end.** Replay many small absolute and relative moves, tool changes, homing and coordinate resets, clipped motion, and pause/jog/resume. Check integer endpoint and pulse counts, frame changes at each transition, and recovery at both Z limits. On the printer, check scan retreat, bounded compensation and return to the print path. Use the [coordinate replay findings](first-layer-control/coordinate-frames-and-extrusion.md) and [Z travel tests](maintenance-tasks.md#z-travel-and-scanning) as the baseline.

## 2. Print lifecycle and DMS controls

### Pause and stop transitions

`Printer::pause` owns the pause phase, the configured park offsets, the saved return position, the direct extrusion to recover and the standby deadline. Panel input, queued G-code and DMS submit requests. Timer1 reads one byte to decide whether the print queue can advance. A pause still lets the direct moves and live Z compensation run. The pause handler sets the active phase before entering waits that can service the same handler again. [Pause implementation](../Repetier/PrintPause.cpp)

| Event | Transition |
| --- | --- |
| First panel Pause | Freeze the queue, save the direct XYZ position, and retract E. The second Pause lifts Z and parks XY. |
| Queued M3070 or DMS pause | Accept the request in place or with a park according to its source. A queued pause command returns when a pause freezes the queue. |
| Automatic or requested standby | Reduce the hotend target and motor current while keeping the saved return position. The third panel Pause requests immediate standby after parking. |
| Manual E during pause | The physical extruder buttons move the motor directly. The print's logical E and fractional step carry survive. Once the manual steps finish, Play keeps the prepared filament position. A fully inhibited jog leaves the automatic pause retract to recover. |
| Automatic filament programs | Retired by owner decision on 2026-12-01; no `M3913`/`M3914` handler or local automatic load/unload action. Manual extrusion and preheating remain. |
| Play | Restore heat first if needed. After a reheat the next Play starts the return. Complete XY before Z, then recover E. A clipped return leaves the print paused for another attempt. |
| Stop | Cancel the pause and end any active pause jog. The stop sequence drains input and waits for motion to finish, turns off the heaters and releases the command block after the output delay. |

`Printer::printJob` owns print admission and the abort phase. Stop discards any pending commands already in the serial queue while continuing to acknowledge the input. The pause and stop timers use elapsed time across clock rollover. [Stop implementation](../Repetier/PrintJob.cpp) · [Lifecycle replay](../tests/pause-sense-offset.py)

The AVR builds use 4 fewer bytes of global SRAM and 76–136 fewer bytes of flash than `48e0c99`. The Timer1 pause check uses the same instructions. Instruction traces for queued X and Z, direct Z and idle compensation match the previous cycle counts on all three model builds. Physical pulse timing still needs verification.

`Commands::waitForMotion` services the firmware while waiting. Homing moves, priming and heater commands wait for the queue and following Z correction. Tool and Advance changes and output moves also settle direct motion and drain Advance. Panel actions that need full motion ownership cancel on pause. Serial handoffs can wait for Play. The wait returns failure on an emergency or print stop so a cancelled heater wait or homing move cannot commit its next action. [Motion wait](../Repetier/Commands.cpp) · [Lifecycle replay](../tests/pause-sense-offset.py)

### Job boundaries and DMS

`StrainGauge` owns single-shot acquisition, an eight-sample history and the Digit Homing reference in RAM. The periodic DMS checks consume the latest valid reading. SenseOffset and the emergency pressure checks keep their own schedules. Scan averages count distinct conversions and the point probe accepts a conversion started after settling. The filter publishes the timer interval scale atomically on change. The planner reads the extrusion factor for new E segments, and Timer1 reads the scale for queued XY-primary segments. [DMS acquisition](z-offset/scans-and-persistence.md#shared-dms-acquisition) · [Filter and Digit Flow](../Repetier/DigitCompensation.h)

`SenseOffsetControl` owns the 50 ms sampling deadline, pressure window, active limits and AutoStart. The foreground checks the pause and priming state and the executing nominal Z before giving it a sample. The controller proposes an increment in micrometers. The foreground converts it to steps and verifies the phase and limits under interrupt protection before updating `ZOffset`. [Learning and limits](../Repetier/SenseOffsetControl.h)

`PressureProtection` evaluates the slower emergency-pause window (ten samples, more than 100 ms between samples) and the faster Z-stop and extrusion-inhibit window (three samples, more than 10 ms between samples). A single sensor sample supplies all checks due at the same poll. The foreground can request a park or stop. It publishes the E inhibit in `ExtrusionOutput` and discards pending E and pressure lead when the fast window trips. Queued, direct and diagnostic extrusion use that gate. [Pressure limits and windows](../Repetier/PressureProtection.h) · [E handoffs](motion-timing.md#step-and-direction-ownership)

`StartLine` owns the M3912 phase from queue drain and admission through the temporary Digit Flow profile, generated moves and E state restoration. The planner and pressure controls query the phase through `active()`. [Priming operation](../Repetier/StartLine.cpp) · [State ledger](first-layer-control/m3912-state-boundary.md)

- **Recognize a serial job at motion admission.** The standard start G-code runs `G28` before enabling compensation or priming. The first USB move that publishes real steps or an accepted `M3912` begins the printing state. Warmup slots, homing and scripted output moves leave it alone. The Ready transition waits for an unpaused, empty motion path. [USB print start](first-layer-control/README.md#usb-print-start)
- **Make pressure control follow phase.** Give start-line braking, first-layer SenseOffset and emergency pressure actions clear inputs and effects. Elastic Digit-Z is retired. Define when each takes effect in the queue and on the machine. Keep `M3912`'s force-sensitive XY and E brake independently observable from M220/M221, and test its cleanup on completion, skip and cancellation. Check first-layer recognition with and without a Z move after priming, including 0.35 and 0.352 mm. [Priming and DMS behavior](first-layer-control/m3912-state-boundary.md)
- **Retain the Digit-Z retirement record.** The shared filter keeps its rounding remainder for Digit Flow. Any later selected restoration of force-following Z must address actual deflection, delay and changing speed/width/flow conditions; it is not an open mandatory implementation step. [Feature, exact removal and restoration](z-offset/digit-cmp-flash-reserve.md)

## 3. Calibration and persistence

- **Trace measurement to activation.** Follow full-bed scans and point Z-offset scans through contact detection, the working RAM mesh, the active sector and reload. Keep the current operator workflows as compatibility cases, including explicit mesh saves and transferring roughly 5 µm from SenseOffset to the saved offset with each Mod Menu DOWN/UP pair. [Scans and mesh storage](z-offset/scans-and-persistence.md) · [Mod Menu transfer](z-offset/history-and-workflows.md)
- **Save the offset after the active mesh.** Keep the original stored pair until the operator saves the working mesh. Verify the external mesh save before persisting the new offset and preserve the existing EEPROM formats. [Transfer sequence and interrupted saves](z-offset/scans-and-persistence.md#critical-transfer-operation-m3902-z0)
- **Preserve the current settings contract.** Internal EEPROM uses validated settings zones and typed defaults. Check layout, field widths and the defined recovery behavior when adding a setting. [EEPROM settings and source map](eeprom-zones.md)

## 4. Motion smoothness and performance

**Motion goal.** Print straight and curved paths smoothly, accurately and reliably on the stock 16 MHz ATmega2560. Higher sustainable speed matters alongside consistent extrusion, surface finish and predictable stopping. Preserve pulse and position accounting, mechanical limits and bounded service times for G-code, heaters, DMS and the watchdog. The [timing analysis and implementation plan](motion-timing.md) records the current CPU load, interrupt handoffs, candidate designs and acceptance tests.

Marlin, Repetier and Klipper illustrate a set of expectations for motion planning. When a reference handles a path better, identify which properties make it a useful example. Does our latest gain in speed preserve those properties? Compare the same geometry, requested feed and equivalent mechanical limits. Explain differences in available lookahead, host support and controller resources before drawing conclusions. The [Task0044 comparison plan](../coordination/tasks/Task0044.md#queue-and-sram-selection) defines the existing evidence requirements.

**Example for review.** Compare a straight move with the same line split into short collinear moves. Then add a tight corner that requires braking over several of those moves. With enough path already available to the planner, does it avoid unnecessary speed changes on the straight and slow down early enough for the corner? Compare speed against distance as well as total time. A faster run can still hide repeated braking at segment boundaries. A replay can expose that behavior. Surface finish needs separate physical evidence.

- **Measure the complete pipeline.** Compare long moves with dense short segments. Track serial throughput, lookahead, buffered motion time, interrupt load and worst-case service gaps. Replay Z compensation, Digit Flow and Pressure Advance on both workloads.
- **Finish the motion handoffs first.** Timer1 starts queued and direct moves with step profiles prepared in the foreground. Define exclusive STEP/DIR ownership and pending E and lead rules at tool and mode changes. Then try on-demand wake of the independent Advance interrupt. [Planner boundary](motion-timing.md#planner-and-executor-boundary)
- **Tune the measured bottleneck.** Measure how short-segment pacing and junction speed affect continuity under variable USB delivery. Review print, travel and retract joins separately with Advance on and off. Compare packing by delivered steps, pulse timing and foreground headroom, with Z-CMP waits measured independently. Treat scheduler consolidation as an experiment once the separate timers have a measured baseline. [Planner behavior](motion-timing.md#lookahead-short-moves-and-extrusion-transitions) · [Open implementation tasks](maintenance-tasks.md#motion-smoothness-and-performance)

## 5. Firmware structure and hardware variants

Keep the [heater safety and watchdog requirements](heater-safety.md) when splitting foreground services and scan actions. Use the existing periodic service points until each replacement action has a bounded execution time.

- **Design for the installed boards.** Use the RF hardware map and factory profiles to decide which paths belong in firmware. Preserve working calibration, EEPROM data and retrofit wiring while moving their owners. Retire inherited branches once the RF entry points and dependencies have been checked.
- **Split responsibilities where the workflows cross.** As each block settles its state and callers, bring G-code and panel actions through the same machine operations where they request the same behavior. Review periodic and nested waits for explicit completion conditions and a single owner of each transition. Expose small interfaces that eliminate direct cross-module writes.
- **Review actual hardware differences.** Compare board pins, driver and timer behavior, endstop topology and calibration data. Keep model differences at the hardware or configuration boundary where they express real capabilities. Use the same exercise for heater, watchdog and peripheral hooks when those boundaries are touched. [Board selection](../Repetier/Configuration.h#L45) · [Pin mappings](../Repetier/Pins.h)
- **Make refactoring verifiable.** Move in small slices with a stated state owner, call path and expected behavior. Keep structural changes and intentional behavior changes in separate commits where practical. Bring representative host replays into the repository as the shared interfaces take shape. Run the relevant replays and AVR builds for RF1000, RF2000 and RF2000v2, track flash and SRAM, and record physical verification separately for motion, sensors and persistence. [Existing printer scenarios](first-layer-control/test-scenarios.md)

### Serial printing compatibility

USB over UART0 is the host interface. UsbSerial owns the RF board UART and its byte rings. GCodeInput owns framing, numbering, acknowledgements and the two-command queue. Preserve configured baud, startup and capability reporting, line numbering and checksums, ASCII and Repetier binary input, response order and command backpressure. Keep RF G-code command meanings while their handlers move into machine services. The host transcript replay exercises numbered lines, repeated and missing lines, queue pressure, text commands, idle and partial-line timeouts, binary v1/v2 and acknowledgement during a print stop. Run `python3 tests/serial-protocol.py` when changing reception or admission. Connection startup and a complete print with a real host remain hardware checks. [Receiver](../Repetier/GCodeInput.cpp) · [Transcript replay](../tests/serial-protocol.cpp)

Serial commands and embedded scripts enter the same G-code dispatcher. Its G and M switches list the named operations for motion, thermal control, calibration, pressure, configuration and diagnostics. Calibration operations that use the working mesh stay with its owner. The receiver handles `M110` and `M112` at reception time and uses the same command definitions for the display text payloads. Use the dispatch switches and these receiver entries when auditing commands for removal. [Command dispatch](../Repetier/GCodeCommands.cpp) · [Receiver command definitions](../Repetier/GCodeCommands.h)

### Feature retirement

The RFx000 port started from Repetier firmware designed for many printers and boards. It inherited configuration markers and alternate paths from that general-purpose code. Some of those options lack an implementation or a connected device in the current RFx000 builds. Check the RFx000 callers, factory profiles and retrofit wiring before treating an inherited option as a supported variant.

Inventory optional features and combinations before reorganizing their callers. For each, record actual usage, hardware and G-code dependencies, and the cost of keeping the alternate path. Decide whether to retain it, fold overlapping behavior into one path, or retire it. Prioritize features that add branches across several subsystems. Review the resulting number of supported configurations and the branches removed from shared code.

**SD support is retired.** One USB receiver handles incoming commands and replies through UART0. The full removal diff and the previous implementation are recorded for a future investigation. [SD support removal](maintenance-tasks.md#sd-support-removal)

**Milling mode is retired.** RF1000, RF2000 and RF2000v2 now have one print path through homing, motion, calibration and the menus. Legacy milling commands follow the ordinary unknown-command path. Internal EEPROM settings and external heat-bed mesh sectors use their existing addresses and format versions. The previously stored operating-mode byte and the former workpiece mesh slots are reserved. [Last revision containing milling code](https://github.com/Nibbels/Repetier-Firmware/tree/7e2e08b7f6da7677007dfddd06f8fc5adeb7d709) · [Internal EEPROM](../Repetier/Eeprom.h) · [Mesh storage](../Repetier/Configuration.h)

**Ten optional print and development features are retired.** Ditto printing (`M280`), position memory (`M401`/`M402`), standalone parking (`M3080`/`M3103`), the three secondary axis-driver switches, service reminders, caliper input (`M3999`), viscosity testing (`M3939`), and the INT3 test counter (`M3989`) were disabled in all three stock configurations. Pause parking and return use their own coordinates, configurable with `M3105`. The sample end code calls `M3079` to present the printed part. Each tool has its own extrusion controls on dual-extruder models. Print statistics report cumulative time and filament usage. EEPROM addresses 169–176 and 1934–1936 are reserved for the retired settings. [Last revision containing the optional code](https://github.com/Nibbels/Repetier-Firmware/tree/39211536066802d07e716bb0f885471a268d057a)

**The RF1000 uses a software Z maximum.** The physical switch provides Z-min and the configured height limits travel toward Z-max. The factory setting is 195 mm. An existing EEPROM value takes precedence, including 200 mm from an earlier firmware. `M205` reports the height at address 153 and `M119` reports the software Z maximum as `soft_z_max:`. The retired mode byte at address 1016 is reserved. RF2000 and RF2000v2 use their separate Z-min and Z-max inputs with factory heights of 200 mm and 185 mm. [RF1000 configuration](../Repetier/RF1000.h) · [Z limit checks](../Repetier/Printer.h)

**The print builds share one compensation and DMS configuration.** Bed scanning and Z compensation, Digit Flow, SenseOffset, DMS pause and stop, host DMS reporting and M3912 priming remain shared across RF1000, RF2000, RF2000v2 and X44. Digit CMP / Digit-Z is retired. Runtime settings and EEPROM addresses still control their behavior. The firmware accepts linear moves with `G0` and `G1`. Slicer output must use linear segments for curves since `G2` and `G3` were retired with the arc planner. Servo output and `M340` are retired.

**Lighting follows the board pins.** All models offer the switched X19 output. RF2000 and RF2000v2 also have an independent RGB output with white as the factory mode. The RGB settings use the RGB pin mapping and keep their existing EEPROM values. [Board pin mappings](../Repetier/Pins.h)

**Acoustic signals are retired.** The menu, audible temperature alerts and tone commands M120 and M300 were removed. The board-type check halts setup on a mismatch and reports the problem on the serial port. Digit Homing and the movement lock after reset or motor disable are compiled for all three models. Successful complete XYZ homing always attempts the existing validated DMS zero measurement; its former menu switch and stored Off preference are retired. EEPROM address 1000 and the former Digit-Homing byte at 0x09C8 are reserved.

**Core controls are built into all three models.** The Stepper menu offers 16, 32 and 64 microsteps for the XY and E pairs. Z always uses 16 microsteps. Boot restores the saved XY and E driver modes and the calibrated steps/mm for each axis. Turning the encoder at a limit preserves homing when both channels already have the selected mode. Board-type verification, local LCD and button actions, and part-cooling fan control compile for each model. Board selection enables the 230 V output, 24 V FET outputs and case fan on RF2000 and RF2000v2. The case fan uses FET3 on X45 in both stock configurations. Guided nozzle alignment (`M3309`) and the DRV8711 status command (`M3987`) are retired. On dual-extruder machines, the bed scan now runs through to the mesh save without a button press for alignment. The PLA and ABS scans still measure the thermal change in nozzle height.

**Temperature correction follows the model's calibration.** RF1000 uses zero offsets. RF2000 and RF2000v2 use −2, −4, −6, −8, −10 and −10 °C at sensor readings of 60, 80, 100, 120, 140 and 160 °C, with interpolation. The heater regulates against the corrected reading. The common conversion preserves the previous calibration of the bed, hotend and spare sensors. [Temperature conversion](../Repetier/TemperatureSensors.cpp)

**Homing diagnostics and WobbleFix are built in.** The homing repeatability command `M3028` works on all models. WobbleFix uses the existing menu and EEPROM settings, with the factory amplitudes at zero. The integer checks skip the trigonometry and XY offset arithmetic at zero. The planner applies configured corrections while rounding XY step endpoints. [Planner](../Repetier/Printer.cpp#L285) · [Wobble replay](maintenance-tasks.md#wobble-correction)

**G-code checksum validation stays in the protocol.** ASCII checksums, binary Fletcher-16 and the serial check on the switch back to ASCII use their existing parser paths. The former compile-time switch set an unused bit. The three model builds now have zero `FEATURE_*` switches. [G-code parser](../Repetier/GCodeInput.cpp)

**The shared build uses the stock motion and display settings.** Pressure Advance is built in and its per-tool factory coefficient is zero. The current junction and short-segment calculations and the 25 ms motor enable wait are built in. The panel keeps the selected info page and returns to it after 120 seconds of menu inactivity. Bed-scan state tracing and periodic RAM probes are retired. `M3200 P1` still samples RAM on demand. The room-temperature threshold is 33 °C.

**USB over UART0 is the print input on all three models.** Normal acknowledgements include the line number. `M111` controls the debug level and command echo. The boot level is 6 (info and errors), the idle serial signal is `wait`, and long operations send `busy:` messages at a 2 s interval. The transmit ring reserves 64 bytes, with 63 available for outgoing data. The G-code queue holds two parsed commands. The planner buffers 24 moves on all models. [Serial driver](../Repetier/UsbSerial.cpp) · [Command queue](../Repetier/GCodeInput.cpp) · [Move cache](../Repetier/Motion.h)

**The experimental TipDown hotend is retired.** Tool changes apply the X and Y offsets. The former `M3919` adjustment and menu are removed, and offsets 95–98 in each internal EEPROM extruder block are reserved. The printer-wide manual Z offset continues to use its own EEPROM address. [Tool selection](../Repetier/Extruder.cpp) · [EEPROM addresses](../Repetier/Eeprom.h)

**M109 sets or waits for the hotend temperature.** Retraction during heat-up belongs in slicer output or start G-code. Offsets 50–53 in each internal EEPROM extruder block are reserved for the old retract settings. The hotend profiles define the mandatory setpoint limit and normal heater cutoff, 275 °C for V1, V2 and V3. The built-in sensor IDs retain their values. Retired custom sensor IDs 5–7, 50–52 and 97–99 are treated as sensor faults if present in older EEPROM data. [Hotend profiles](../Repetier/Configuration.h) · [Temperature control](../Repetier/Extruder.cpp) · [EEPROM addresses](../Repetier/Eeprom.h)

**All RF builds include the heated bed, physical min endstops, character LCD and DRV8711 driver.** The RF2000 boards also wire a physical Z-max endstop. The main motion timer uses the stock STEP sequence with zero added delay. The separate Pressure Advance timer uses a 2 µs STEP-high pulse. All boards use the stock heater and cooler PWM. The English LCD menu and encoder settings are compiled in. [Board pins](../Repetier/Pins.h) · [Extruder timer](../Repetier/HAL.cpp)

**RF2000 and RF2000v2 share a board map and configuration.** Their factory travel limits, Z switch parameters, extruder calibration, hotends, bed PID, scan motion and part fan settings remain model-specific. Each board supports one or two extruders. The shared firmware targets ATmega2560 and homes requested axes toward their min switches in XYZ order. Named board connectors and their retrofit roles are listed in the [board reference](board-connectors.md).

**Temperature inputs and hotend defaults have one implementation.** The ADC samples T0, T1 when installed, then the heated bed. The RF2000 family adds X35 as the last channel. The hotend profiles define temperature limits and supply PID defaults for startup and factory restore. Each tool can select its profile and sensor independently. Tool changes update the LCD directly, and the host's `M117` remains available. [Hotend profiles and overrides](../Repetier/Configuration.h) · [Temperature control](../Repetier/Extruder.cpp)

**Scan and pause defaults are shared where the models agree.** The bed scan uses one set of grid and probe defaults, with X margins selected by tool count and the coarse Z retract selected by model. The Z-offset scan uses one fine probe per attempt and retains its existing retry path. Boot and factory restore both compute the XYZ pause offsets with the corresponding axes' steps per mm. The active tool supplies the E retract and `M3105` still sets pause offsets. [Scan defaults](../Repetier/ScanSettings.cpp) · [Pause setup](../Repetier/PrintPause.cpp)

**The fitted peripherals use their existing wiring.** The heated bed and part fan are present in every build. The RF2000 family's mains output starts off. X45 retains its EEPROM setting and starts under case-fan control. [Board reference](board-connectors.md)
