# Heater control, watchdog and PWM shutdown

## Requirements

Heating requires fresh, plausible sensor data and a foreground loop that completes temperature regulation and fault checks within a bounded time. A paused print or a stationary hotend can intentionally heat while those services run. A stall in firmware progress must terminate heater power within a measured, bounded time. Reset and boot must enter with the heater outputs off.

| Fault | Required response |
| --- | --- |
| Open, shorted, disconnected or stale temperature input | Inhibit power when the input becomes invalid. Detect open and short circuits from the expected electrical input range for each fitted sensor and interface. A low result from a broken wire must never increase requested heater power. |
| Plausible temperature with a detached sensor or failed heater | Check the measured temperature rise against elapsed time and applied power during heating. Check deviation during temperature hold and heating after the request goes to zero. Set and validate the limits for each hotend and bed profile. |
| Confirmed thermal fault | Clear the heater request and the active output, latch the fault and stop the print. Keep the fault latched through pause, configuration changes and autotune until the recovery condition is met. |
| Delayed interrupt, stalled foreground or a stuck power switch | Bound the duration of a high pulse. Strip power on loss of valid control progress. Use an independent over-temperature limit that can break heater power even if the normal switch fails closed. |

## Active and passive temperature targets

The RFx000 minimum active target is 33 C; it is an operating policy, not a measured ambient temperature. Below it a nonzero requested setpoint is reported but the normal heating output is off. Admission, PID, relative decouple checks and watchdog heating-session evidence use the same predicate. Passive requests immediately revoke the output, PID history/integral and a running tune on that channel. Absolute measured cutoff and sensor validity checks run independently of the requested target. Do not infer electrical power from commanded PWM.

For an active target, a fresh valid sample within 19 C of the target enters Hold. When the measured temperature is more than 19 C below target, a positive PID output starts Full rise monitoring unless Hold is already active. Zero duty cannot start Full, and transient zero duty alone does not reset a running observation. Hold retains its original symmetric 20 C drift limit. The 1 C entry hysteresis is independent of the 1 C rise test. The strict initial interval of more than 12 s and existing fault confirmation still apply. Neither phase establishes wait readiness. [Boundary regression and scope](../coordination/cleanup/CU-057-entry.md).

Repeating the same effective active target preserves its existing Full/NoRise or Hold observation. Only a genuinely changed active target restarts that observation; repeated host or panel requests cannot postpone thermal-progress checks. Admission, cooler refresh and pause notifications still run, and passive/forced-off requests still clear the target state and revoke output. [Repair and actual-source regression](../coordination/tasks/Task0032-thermal-repeat-target.md).

M109 and M190 share the single-heater wait with pause resume. Active target completion uses a fresh reading within inclusive 2 C (4 C on pause resume); M116 requires all active targets within the same 2 C band on one service pass. A target below 33 C cannot require warming. Explicit G-code passive cooling still waits for a fresh reading at or below 33 C; in an environment above this floor the bed wait may remain pending. A target change to a passive request during a wait, normal print stop, thermal/transport inhibit or cancelled pause unwinds the wait, rather than claiming the original target was reached. The historical five-minute hotend G-code timeout is not a thermal safety cutoff. No new automatic timeout for bed or pause. Bed panel and stored preheat choices start at 33 C, bounded by the commissioned bed ceiling.

A failed M109/M190 wait or rejected positive target request now causes a latched operational `HeatWait` abort unless an existing Stop or safety owner has already taken control. M116 also aborts if an observed active participant disappears before the common ready pass; active retargets and newly active heaters join that pass. This does not add a timeout or detect a complete off/on transition hidden inside one service pass. Pause retains its own resume-result handling. The common foreground terminal cut revokes heater and E admission, cancels pause/direct/queued motion and retains motor holding torque. `HEAT WAIT FAILED` / `CHECK HEATING` identifies this operational failure without fabricating a sensor or thermal cause. The existing host cancellation messages precede diagnosis; motion and heating remain blocked independently of the host's reaction until hardware restart. No normal stop-drain reopening, software-reset exception, old-job restoration or power-loss print recovery is provided; startup begins without homed positions. See [Communication](communication.md) and the [CU057 contract and qualification](../coordination/cleanup/CU-057.md).

## Hotend target and measured cutoff

Each fitted hotend profile supplies one absolute measured-temperature cutoff.
`HotendTemperatureLimit` derives the allowed target by subtracting a fixed 5 C
reserve without unsigned underflow. Stock profiles retain a 275 C cutoff and
allow a 270 C maximum target through host, panel and initial autotune admission.
`M360` reports that allowed per-tool target as `MaxTemp`, preserving the field
names and formatting. The reserve preserves the former panel ceiling; it is
not a measured overshoot guarantee or hardware qualification.

Shared A/B preheat preferences use the minimum derived maximum of the actually
fitted tools, computed before live controllers or EEPROM initialization. For
245/275 C profiles the individual maxima are 240/270 C and the shared maximum
is 240 C. Configuration rejects fitted cutoffs outside the current sensor
plausibility domain, an unusable selectable target domain, or incompatible
factory hotend preferences. A CRC-valid but semantically invalid stored
preference uses the existing block recovery and output admission procedure;
there is no special migration or silent stored-value clamp.

Absolute measured faults still use the strict measured `> cutoff` predicate,
including while idle or tuning. Sensor validity, relay hysteresis, dynamic
autotune cutoff, final PID cutoff, heater leases and watchdog remain independent.
The Z-screw expansion reference continues to use the absolute cutoff.

## Manual M112 reset

An accepted M112 uses the same deliberate restart as the panel reset. With interrupts disabled, the firmware cancels the heater leases and drives all heater outputs low. It stops the step timers, clears STEP, disables the axis and extruder drivers, and turns off the controlled accessories and part/board fans. Configured hotend heatsink fans are driven high during the wait for reset. The controller stops feeding the watchdog. The printer power supply stays on.

The subsequent boot starts with heaters off. Accessories with a saved startup setting can return to that setting during initialization. A pre-existing terminal fault retains its latched response and Z holding torque. Serial command admission and transport recovery are described in [Communication](communication.md).

## Integrated Task0034 P0 baseline and active #117 candidate

The following mechanisms are mandatory in the maintained firmware; there is no selectable legacy heater or interrupt-only watchdog path. Task0034 is integrated in [#102](https://github.com/Nibbels/Repetier-Firmware/pull/102) (normal merge `d1b19b5893d934051acaf11470e8ced30d320a50`); the combined Task0032/0039 [#117](https://github.com/Nibbels/Repetier-Firmware/pull/117) must retain these mechanisms and requalify its changed images. Neither is hardware deployment authorization.

- Timer0 COMPB publishes coherent ADC samples and applies heater PWM. Each positive duty request must consume a distinct, recent ADC reservation through `HAL::HeaterSample`. Ordinary diagnostic reads do not confer heat authorization. Zero demand revokes the active output immediately. A rail publication cancels a stale reservation.
- Heater waits and Z calibration accept converted temperatures for at most 100 ms from the ADC batch timestamp. The LCD, serial temperature reports and automatic hotend coolers use the same conversion for up to 150 ms. One nominal 100.096 ms control period, the 32.768 ms four-channel ADC rotation and one 16 ms input-service interval fit this budget. A failed conversion or a sensor reconfiguration invalidates the reading immediately.
- Timer3 runs at /256 (16 µs per tick, nominal 16 MHz). Each powered heater has a 12500-tick lease (nominal 200 ms) and a 4-tick renewal guard. A sticky compare witness prevents stale renewal. Expiry clears every heater and latches the lease fault; the next complete foreground thermal pass records the emergency. The compare handler needs interrupt service: its local instruction bound is not a bound on global admission latency.
- Timer5 provides a separate sticky 12500-tick progress permission. Regular thermal service and fresh grants for all powered channels must complete before renewing it and feeding the reset-only AVR watchdog. Autotune supplies its own completed decision but cannot replace a regular thermal pass. A scan tick or serial/foreground visit alone cannot feed it. The external supervisor is driven only while the Timer5 permission remains live; the internal reset-only WDT is configured to nominal 1 s. Neither nominal interval certifies fitted reset or gate behavior.
- The recovery-linked application contains the verified startup guard and fixed recovery entry at byte address 0x20000. The exact deployed bootloader, reset bias, WDI routing and power stage must still be physically qualified. No application watchdog can independently open a failed-closed power switch.

See [Task0034](../coordination/tasks/Task0034.md) for exact image identities, host replay evidence and unresolved global interrupt/stack/response gates. The canonical build verifies all four recovery images. Green CI does not establish a hardware fail-off guarantee.

## Image-specific response evidence

The integrated P0 software gate was computed on [canonical #1327](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46185453819), exact tested merge `ad56ada4251411d0af5eeadd418c93470cf05605`, head `92d9ad31a36e9f4ca8afa4b08205f6b338f0ad2f`, artifact 15279053243. See [Task0034 final evidence and assumptions](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0034.md#L1395-L1425).

| Board | Timer3 compare equality to all heater GPIO low (cycles) |
|---|---:|
| RF1000 | 22509 |
| RF2000 | 23329 |
| RF2000v2 | 23329 |
| RF2000-X44 | 22740 |

These are historical computed bounds on those images under intact clock, register/IRQ ownership and admission premises, not GPIO measurements or a physical power-stage cutoff. Last successful lease snapshot plus 12500 × 256 clocks and this response bounds expiry without further grant. A final grant just before loss of Timer5 progress permission may leave another lease live: conservative progress-loss bound is 400 ms plus compare response at nominal 16 MHz, not ~1.46 ms. External supervisor and reset-only WDT remain separate backups with their own physical assumptions.

For [#117 evidence](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857491) the exact merge is `bd5f749dccc6f6dd963bd83bc7bf7c07e74fb2dc`. The A73 diagnostic explicitly reports `releaseProof: false`. Do not reuse the P0 numerical bound as a current #117 global proof. The combined owner must qualify the four actual images, including Timer1/physical E, Timer0 COMPA/COMPB/OVF, USART0 RX/TX, foreground, heater leases and watchdog, blocked intervals and stack. Strict Timer0 wrap-to-ack < 16384 cycles is a clock correctness gate (see [native platform](native-avr.md)). [Task0036](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0036.md) remains mandatory later global closure; fix actual defects now, not at that later audit.

The old full-duty PWM, generic heartbeat and interrupt-only WDT descriptions are historical design motivation only: [pre-Task0034 baseline](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/heater-safety.md#historical-pre-task0034-baseline). Do not restore them.

## Board-level reset and output constraints (still open)

- The RF1000 and RF2000 board drawings show a TPS3820-50 on the reset circuit. TI lists a nominal 0.2 s watchdog interval for that part while WDI is driven. The published RF2000 drawing labels WDI PC0, and the RF2000-family firmware selects PA7. Verify the fitted board revision, WDI routing, reset path and heater gate levels through reset and boot before using that supervisor in a timing guarantee. [Board drawings](board-connectors.md#board-references) · [Pin definitions](../Repetier/Pins.h) · [TI TPS3820 datasheet](https://www.ti.com/lit/ds/symlink/tps3820.pdf)

Keep calibration and scan waits yielding to periodic services. Do not copy the historical per-16-pulse lift/retreat implementation into the unified drive architecture. The current [motion timing](motion-timing.md) and [scan mechanism](z-offset/scans-and-persistence.md#shared-dms-acquisition) own those details; the previous deadline and pulse-group description is [archived here](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/heater-safety.md#board-level-reset-and-output-constraints-still-open). EEPROM, homing, calibration and other foreground services remain in the joint latency qualification.

## Independent hardware falling-edge options (not selected or qualified)

An AVR timer can clear its OC output on compare while interrupts are masked, provided the timer clock runs and the heater's physical output is wired to that OC pin. A free-running hardware PWM can also keep applying the last duty during a foreground crash. A possible hardware design would give each pulse a hardware end and require fresh authorization to start another pulse. The current Timer3 software lease is not such an independent hardware cutoff. Evaluate compare-output clear with software rearm and an independent, expiring heater enable. Confirm reset bias and power-off behavior on the fitted output stage. [ATmega2560 datasheet, sections 2.3, 16.6, 17 and 20.6](https://www.microchip.com/bin/mchp/product-ds.ATmega2560.pdf)

| Heater control | MCU pin in firmware | Compare-output candidate |
| --- | --- | --- |
| Hotend 0 | PB4 | OC2A |
| Hotend 1, where fitted | PH6 | OC2B on the same timer |
| RF1000 bed | PH5 | OC4C |
| RF2000 and RF2000v2 bed | PE2 | No OC output on PE2. An interrupt-independent falling edge here would require different wiring or an external gate. |

Verify Timer2 mode and channel sharing, Timer4 assignments and board routing before allocating a compare output. Keep the timing budget for step generation, ADC, UART and fans in the comparison. For a closed switch fault, evaluate a separate sensing and power-interruption path sized for the heater. [RF pin assignments](../Repetier/Pins.h) · [Example of independent heater limit protection](https://www.watlow.com/-/media/documents/user-manuals/watlow-flange-and-circulation-heater-installation-and-maintenance-manual.ashx)

## Verification and scan refactoring

Keep scan steps bounded and preserve their yields to periodic services. Record the longest gap between heater updates, the longest interval with interrupts masked and the longest high pulse under scan, storage, serial and stepper load. State dispatch, the time spent inside each action and foreground progress all matter for the watchdog.

Use disconnected heaters or an instrumented test load for fault injection. Replay broken-wire, short, stale sample, no-rise, overshoot, hold drift and autotune faults. Trace PWM and the safety enable for masked interrupts during a high pulse, a stalled foreground with interrupts still running, watchdog reset and boot. Verify the shutdown time at the power stage for each board and heater configuration.

## Interrupt-mask and recovery ownership

Follow the [binding interrupt-mask policy](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/AGENTS.md#3-engineering-and-resource-policy): use masks only for proven atomicity/exclusive access, preserve SREG and shorten publication, never block on I/O or interrupt-driven work under a mask. Quantify the continuous linked blackout including nested/transitive regions and selective vector masks. HAL owns ADC publication, leases and watchdog; temperature controller owns completed thermal decisions; native platform owns startup/timebase and the recovery link. The [EEPROM settings owner](eeprom-zones.md) and motion/transport faults must preserve the heater revoke and terminal lock, not invent independent heat authorization. [HAL](../Repetier/HAL.cpp) · [TemperatureControl](../Repetier/TemperatureControl.cpp) · [heater lease replay](../tests/heater-lease-integrated.py) · [thermal emergency cutoff](../tests/thermal-emergency-cutoff.py) · [boot recovery replay](../tools/task0034/boot-recovery-replay.cjs).

Physical testing described above remains separately owner-authorized and open. No hardware action is implied by the software record.
