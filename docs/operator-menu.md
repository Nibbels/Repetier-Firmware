# Operator menu

This is the approved CU-069 menu contract. The stock RF1000 LCD has 16×4 cells;
RF2000, RF2000v2 and RF2000-X44 have 20×4 cells. The shorter RF1000 labels retain
the same actions. Hardware appearance and key feel remain part of the later
printer test; software qualification is tracked in [CU-069](../coordination/cleanup/CU-069.md).

## Main menu

| Order | Entry | Availability / behavior |
| --- | --- | --- |
| 1 | Stop Print | Active print, including pause; existing confirmation |
| 2 | Speed Multiply | Existing speed override |
| 3 | Fan Speed | Existing part-fan setting |
| 4 | Position | Idle or pause only; hidden during homing |
| 5–6 | Bed … Ext … | Idle only: apply the two stored preheat profiles directly |
| 7 | Cooldown | Idle only: set Bed and every fitted hotend target to zero |
| 8 | Extruder | Flow, temperatures and tool selection |
| 9 | Bed | Temp. Bed, Bed Off |
| 10 | Configuration | Settings below |
| 11 | Restart | Existing restart confirmation |

Preheat temperatures use three character cells, right-aligned and padded with
spaces, including zero. With the selector, each profile row occupies exactly
16 cells on RF1000 or 20 cells on RF2000, RF2000v2 and RF2000-X44. The wide
display adds the existing one-cell degree character and C after each value.
Only links have a right-edge submenu arrow; the two profile rows execute an
action and reserve no cell for a submenu arrow. The rows display the stored
preferences and do not hardcode the example temperatures used in the design. Applying a profile limits the Bed target to
its admitted maximum without overwriting the preference. Cooldown has no new
motor, fan or accessory-output effect.

Both profile actions and Cooldown are hidden during printing, including every
pause phase, and throughout homing. Individual temperature controls remain in
Extruder and Bed.
Homing also uses the existing full panel-action exclusion; it does not turn an
idle G28 into a print job or expose Stop Print without an actual print job.

## Position and Move

At idle, Position contains Home all, Move, Home X, Home Y, Home Z, Disable
Stepper and Output Object, in that order. In a pause, Position opens Move
directly. During an unpaused print or homing Position is hidden. Existing motion
admission still decides whether a key may actually start travel.

Move displays a direction pad at the left and aligned X/Y/Z/E values at the
right. E uses the fourth row without another key legend. Values are signed
executed travel since entry, in millimetres with two decimals; reentry sets
the displayed origins again. A number beyond the seven-cell field becomes
seven dashes. The E value observes manual filament travel, including the
emitted prefix of a move, rather than the host's logical E coordinate or its
requested distance. It excludes canceled pending pulses. A terminal stop or
resume closes that observation with the existing page lifecycle.

Left/right controls X, up/down controls Y, and the Bed keys control Z. E keys,
holding, release braking, limits, unreferenced-axis behavior and pause return
remain the established [panel-motion contract](firmware-worker-reference.md#first-layer-coordinate-frames-and-extrusion).
OK exits Move.

The normal selector is a filled triangle with its fifth pixel column empty.
It uses CGRAM slot 0 through a non-NUL text alias. Move temporarily installs
its arrows in slots 1/3/4/6; the normal glyph bank returns before another page,
including an emergency page, is rendered. M117's established slots 1–7 retain
their meanings outside Move. Glyph restoration advances one glyph per display
service call and does not add another step-interrupt counter.

## Extruder and Configuration

Extruder contains Flow Multiply, Temp. E0, optional Temp. E1, Extruder 0 off,
optional Extruder 1 off and Active Extruder. Move is reached through Position;
the redundant E-Tasten link in Extruder is removed. Bed controls have their
own main-menu group.

Configuration order is Calibration, DMS Force Sensor, Temperatures, Stepper,
Acceleration, Feedrate, Part Fan, Ports, Standby and Maintenance. RF1000 uses
the shorter DMS Sensor label. Wobblefix is the last Calibration item, after
the existing geometrical offsets on dual-tool machines. Ports retains the
board-specific output and reserved-hotend-cooler rules. On the RF2000 family,
X19 Light has two additional spaces before On/Off, aligning every port state
at LCD column 15. RF1000 keeps its compact, fully visible label.

The RF2000 family also exposes **X45 Case fan** after X44, displaying Auto or
Off in the same state column. On the stock RF2000/RF2000v2 the fifth Ports item
is reached by ordinary menu scrolling. Off immediately stops the case fan,
cancels a pending cooldown and inhibits normal temperature/autotune starts.
Auto explicitly starts it and restores the established automatic behavior.
The displayed value is the selected mode, not a reading of the fan output.
The choice is saved immediately and restored after a reboot; existing valid
settings and factory defaults select Auto. A thermal fault retains its forced
fan-on priority without overwriting the selected mode. RF1000 has no X45 entry.
X19/X42/X44 reserved as hotend coolers retain their existing protection.

Temperatures contains Extruder 0, optional Extruder 1, Bed and Preheat Profiles
(RF1000: Preheat Prof.). The entire group, including stored profile editing,
is available only at idle. It is hidden during printing, pause and homing.
Bed max. Temp. is last in the Bed PID submenu.

SenseOffset contains Level and Max only. The Task0043 candidate installs the
standard function with factory 7500 digits and 180 µm; the selected force domain
is 500..11000 with no zero/off choice. AutoStart and M3909 are retired. Learning
still requires the actual executed minimum-height, fresh-measurement and
settlement conditions. This runtime is installed in the task candidate and
awaits qualified Main integration. Code-derived previews must reflect the
source revision they display. [Current SenseOffset contract](first-layer-control/sense-offset.md)
· [Candidate and qualification](../coordination/tasks/Task0043.md)

Stepper remains available for the existing live motor-current controls.
E-Steps/mm and the shared XY/E microstep settings are idle-only. Acceleration
(including jerk and Advance), Feedrate and geometric tool offsets are also
idle-only. Their values and motion-setting owners are unchanged;
this menu rule avoids changing planning or compensation configuration during
a print, a pause or homing. The normal Speed/Flow Multiply controls and manual
Z Offset keep their existing live contracts.

Wobblefix remains available at idle and in a settled pause, for calibration on
different sections of one printed part. It is hidden during an unpaused print,
homing and pause transitions (parking, reheating, return or manual extrusion).
Changing a profile leaves already prepared moves and the physical pause-return
position intact. The next newly prepared XYZ move uses the new profile with the
normal motion checks; an E-only move retains the last applied offset. The change
therefore need not take effect exactly at Resume, and no blending between the
old and new correction is added.

When a state change hides a parent link, an already open descendant editor
returns to the nearest available parent. The key that encountered that state
change is consumed; it cannot edit or execute the replacement selection.
An independently opened message or recovery dialog keeps its precedence.

Standby contains the unchanged independent motor and heater idle settings.
Maintenance is idle-only and contains Restore Defaults followed by EEPROM
check. EEPROM check remains the existing recovery/status action, not a new
memory test.

## Bed maximum and DMS zero

Bed max. Temp. displays the maximum allowed target. Internally the established
Cutoff value and its 10 °C reserve remain: a displayed maximum of 110 °C has
the existing 120 °C cutoff. The editor range is 30–140 °C. OK commits under the
existing idle and heaters-off conditions; Back discards the staged edit.
Factory values and stored profile preferences are unchanged.

M140, M190, panel temperatures and preheat use the same admitted Bed target.
M190 waits for that accepted target, with the established fresh-sample and
wait-tolerance contract. The passive/33 °C policy and hotend limits are not
changed by this menu work.

Digit Homing has no switch. Successful complete XYZ homing performs the
existing DMS-zero measurement with its freshness and plausibility guards.
The old Digit-Homing preference byte is reserved and ignored. Digit CMP /
Digit-Z is retired and no longer appears in the DMS menu; its separate former
byte 0x09C9 is also reserved and ignored. This does not remove Digit Flow or
standard SenseOffset and its quick live P adjustment. The [retired feature record](z-offset/digit-cmp-flash-reserve.md) preserves the behavior and restoration contract.
The Speed status page no longer displays the constant single-step debug marker.
