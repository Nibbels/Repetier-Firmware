# RF1000 Dual DGLASS-Mod / Digibike — historical retrofit context

This is a documentation-only preservation of the former `RF1000-Dual-DGLASS-Mod`
branch, not an enabled build profile, implementation task or instruction to
restore the old firmware. It records the particular hardware behavior that
would need to be understood if this retrofit is supported again. Historical
configuration values are evidence, not validated settings for a current printer.

## Source and scope

The historical DGLASS tip was
[2a62ebb2](https://github.com/Nibbels/Repetier-Firmware/commit/2a62ebb2246d101a3543df982479f9d34e892358)
(firmware 1.45.01). The inspected `community_development` tip was
[49a60a97](https://github.com/Nibbels/Repetier-Firmware/commit/49a60a97eefb5dbd5b5eeea4344f090979c2d070)
(1.45.03); common ancestor
[38818175](https://github.com/Nibbels/Repetier-Firmware/commit/38818175b22737f2e35c22376567cc6ba67a12d2).
The DGLASS side has 93 commits and the community side six since that ancestor.
Despite the long history of synchronization merges, the final DGLASS-side delta
is only two shortened README files and two configuration headers,
`Repetier/Configuration.h` and `Repetier/RF1000.h`. Comparing the actual
tip definitions after ignoring formatting confirms the settings below.
There was no separate DGLASS motion executor, extruder implementation or
bed-scan algorithm in that final branch delta. The six newer community commits
contain general watchdog, DMS/scan error handling and version changes; their
absence is not a DGLASS requirement.

## Essential distinction: two logical tools, one driver output

DGLASS was an RF1000 dual-hotend retrofit for Digibike. The board was still
selected with `MOTHERBOARD = DEVICE_TYPE_RF1000`, but `NUM_EXTRUDER = 2`.
Unlike an ordinary dual-extruder build, both logical tools used the **same
physical E0 motor-driver channel** (driver 4). They retained separate heater and
temperature-sensor channels.

| Historical signal / property | T0 (left/reference) | T1 (right) |
| --- | --- | --- |
| STEP | E0_STEP_PIN (26 / PA4) | E0_STEP_PIN (26 / PA4) |
| DIR | E0_DIR_PIN (28 / PA6) | E0_DIR_PIN (28 / PA6) |
| ENABLE | E0_ENABLE_PIN (24 / PA2) | E0_ENABLE_PIN (24 / PA2) |
| Inverse direction | false | true |
| Enable polarity | true (active high) | true (active high) |
| Heater | HEATER_0_PIN (HZ1 / X4) | HEATER_1_PIN (HZ2 / X8) |
| Temperature sensor input | TEMP_0_PIN | TEMP_1_PIN |
| Temperature sensor type | 8 | 8 |

The shared-driver mapping, not simply having two extruders, is the defining
electrical difference. For the same logical extrusion sign the commanded DIR
polarity is opposite between T0 and T1. The ordinary RF1000 T1 configuration
instead used E1 STEP/DIR/ENABLE (36/34/30); its T1 inversion was already true.
Thus the inversion is important to reproduce but was not itself a new change.
The source demonstrates one shared driver output, not the physical motor count,
gear/filament selection mechanism or complete mechanical wiring. Do not infer
those details from the name of the retrofit alone.

## Servo-based tool change

Both tool-selection scripts used servo channel 0 (RF1000 historical
`SERVO0_PIN = 35`, PC2). The values below are the original embedded script
contents, listed as historical data, not commands to run now.

| Selection | Servo pulse width (M340 P0 S...) | Dwell (G4 P...) | LCD status (M117...) |
| --- | ---: | ---: | --- |
| T0 | 830 microseconds | 1500 milliseconds | Extruder 1 T0 |
| T1 | 1113 microseconds | 1500 milliseconds | Extruder 2 T1 |

Both deselection scripts were empty. These values already occur in the
[first test version of 2017-07-29](https://github.com/Nibbels/Repetier-Firmware/commit/859b4c7fdcd7a5f894ee77afa61a9e86809a6870)
and remain at the final tip. `FEATURE_SERVO = 1` was shared with the community
firmware; DGLASS relied on that existing feature rather than introducing a
servo driver. The RF1000 implementation of M340 passed the requested pulse
width to `HAL::servoMicroseconds` and produced the signal through Timer3
COMPA. The dwell was a fixed delay, not a sensor-confirmed selection.

The shared historical command dispatcher drained moves before a T command.
`Extruder::selectExtruderById` ran the old deselection script only on a
changed tool, applied the XYZ offset difference on homed axes with opposite
sign to maintain nozzle position, changed the current tool and E calibration,
then ran the new selection script. Reselecting the same tool did not run
the selection script; this is also a reason not to assume that the historical
implementation established the mechanical servo position at power-up.

The historical sources do not establish the linkage geometry, which parts
the servo engages or lifts, its power supply, mechanical end stops, or a
position/settled feedback signal. The two pulse widths establish the intended
selection positions, not a verified servo travel range.

## Nozzle geometry, TipDown and scan reference

| Historical geometry | Ordinary RF1000 dual defaults | DGLASS defaults |
| --- | ---: | ---: |
| X print travel limit (dual build) | 180 mm | 200 mm |
| T0 XYZ offsets | 0 / 0 / 0 mm | 0 / 0 / 0 mm |
| T1 XYZ offsets | 33.9 / 0.1 / 0 mm | 27.5 / 0 / 0 mm |

DGLASS explicitly enabled `UI_SHOW_TIPDOWN_IN_ZCONFIGURATION = 1`
([2018-04-01 change](https://github.com/Nibbels/Repetier-Firmware/commit/01485812e37737b91b67e0b9049ab91a917a37b7)).
This exposed the shared dual-head TipDown adjustment, intended for a right
nozzle that can move farther down than the fixed left reference nozzle.
The configured T1 Z offset starts at zero; it is not evidence that the actual
two nozzle tips were level. The historical M3919 implementation accepted a
T1 Z offset in -2..0 mm, with a negative value representing a tip that
extends farther down; it adjusted the Z coordinate correction if T1 was
active and Z homed and persisted the value. The panel adjusted the same
field in 0.025 mm increments over that range. The old community README
illustrated a spring-mounted T1 that extends by 0.6 mm. That illustration
is not a measured DGLASS-specific offset. The historic code hard-selected
T1 for this adjustment; the T1 in the help example was not an arbitrary tool
selector.

The shared historical full bed scan selected T0 before probing (RF.cpp,
scanHeatBed case 10); the dual RF1000 profile also enabled extruder alignment.
These were existing shared features. The left nozzle is the reference:
the physical position of the inactive nozzle, the selected nozzle and
the calibrated relative height all matter for bed contact and collision
clearance. The DGLASS branch had no additional scan algorithm or independent
bed mesh for T1.

## Historical calibration and temperature profile

| Parameter | Community RF1000 default | Final DGLASS value |
| --- | --- | --- |
| E steps/mm, both tools | 8.75 × E microsteps | (300 / 91.17) × 8.75 × E microsteps |
| E microsteps | 32 | 32 (unchanged) |
| E steps/mm at 32 microsteps | 280 | approximately 921.36 |
| Thermistor type, both tools | 3 (Conrad V2 / EPCOS G550) | 8 (ATC Semitec 104-GT2 / E3D table) |
| Hotend profile selector | HOTEND_TYPE_V2 | HOTEND_TYPE_V2 (unchanged; PID defaults overridden) |
| Both hotends PID P / I / D | shared HT3 defaults | 11.5 / 0.45 / 100.0 |
| Both hotends PID integral drive min / max | shared HT3 defaults | 20 / 130 |
| Heated-bed maximum target | 180 °C | 130 °C |
| Global maximum defect-temperature threshold | 300 °C | 325 °C |
| Motor current maximum, X/Y/Z/E0/E1 | 150/150/126/126/126 | 150/150/126/70/70 |
| Motor current normal, X/Y/Z/E0/E1 | 110/110/105/110/110 | 110/110/105/53/53 |

The calibration expression uses the same factor for both logical tools;
it is approximately 3.29056 times the stock E scale. The numbers 300 and
91.17 are preserved as found; the exact measurement method or gearing
behind this factor is not established by the source. Motor current values
are historical driver codes, not measured amperes. Both E current slots
were reduced although E0 was the actual commanded STEP/DIR/ENABLE channel.
The two tool profiles retained the common 25 mm/s maximum E feed,
12 mm/s maximum start feed, 6000 mm/s² acceleration, zero default linear
Advance, zero heat-up retract length and 255 PID output maximum.
These common values are context, not DGLASS-specific performance targets.

In the first 2017 version both hotend integral drive minimums were 5;
they were changed to 20 in the
[more PID tolerance commit](https://github.com/Nibbels/Repetier-Firmware/commit/3758b3c0f4cb3a21e33b5716efaaa1a7e0725e5d).
The initial branch also changed the bed integral drive limits to 20/90
(min/max); the final tip has the shared 5/80 instead. Do not revive the
initial experimental bed tuning as a final requirement.

The legacy defect threshold of 325 °C is a sensor/fault threshold, not an
authorized hotend setpoint or proof of safe operation at that temperature.
The historical EEPROM could override configuration defaults (EEPROM_MODE 44
at both tips); this record cannot establish the values actually stored or
used on Digibike's printer. Recalibrate and validate any eventual new
hardware profile against the current safety model rather than importing
legacy limits, EEPROM data or PID values.

Other final settings: German LCD language (UI_LANGUAGE 1 instead of 0);
milling disabled (also disabled in the final community baseline; the
[2018 DGLASS commit](https://github.com/Nibbels/Repetier-Firmware/commit/f847f196795969b40bab931e07087c5344037627)
had explicitly disabled it earlier). The case fan was disabled: the RF1000
second heater uses the HZ2/X8 output, which the alternative case-fan feature
would share. The historical configuration explicitly rejected using both.
Two independently controlled heaters must not be conflated with two motor
driver owners.

## Context to retain if support is reconsidered

The hardware-specific behavior to preserve is two independently heated
logical tools, one exclusive extrusion driver with tool-dependent direction,
servo-selected mechanics with a settling interval, and relative nozzle XYZ
geometry including optional T1 TipDown. The original implementation used
configuration macros and existing tool-change/servo/offset mechanisms.
A future implementation must fit the then-current single motion/E owner,
heater safety and bed-mesh coordinate contracts. In particular, outstanding
E motion/Advance/ECMP debt must not cross a tool-selection or direction
boundary into the wrong filament; both heater identities and shared-driver
ownership must remain coherent. Mechanical selection and sufficient bed
clearance must be established before new tool motion or contact probing.
These are implications for a future design, not an active task or a proof
that the historical implementation met those conditions. No requirement
to restore the old Timer3 ISR, embedded G-code scripts, legacy EEPROM format,
old scan behavior or historical temperature limits follows from this record.

## Historical source references

The complete functional context above is retained in this file so that it
does not depend on continued availability of the old branch or its commit
objects. For optional provenance while those objects remain available:

- [Final DGLASS RF1000.h](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/RF1000.h);
  [Configuration.h](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/Configuration.h).
- [Final community RF1000.h](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF1000.h);
  [community TipDown documentation](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/README.de_DE.md#dual-hotend-tipdown-support-beta).
- [Tool selection](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/Extruder.cpp#L340-L412);
  [T dispatch](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/Commands.cpp#L536-L540);
  [M340 RF1000](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/Commands.cpp#L1591-L1602).
- [RF1000 driver and servo pins](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/pins.h#L78-L95);
  [servo timing](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/HAL.cpp#L542-L573);
  [M3919](https://github.com/Nibbels/Repetier-Firmware/blob/2a62ebb2246d101a3543df982479f9d34e892358/Repetier/RF.cpp#L9381-L9405).
- Related current architectural context: [board connectors](board-connectors.md),
  [motion timing](motion-timing.md), [Z-offset and scan documentation](z-offset/README.md).
