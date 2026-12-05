# G-code implementation guide

The [parser](../Repetier/GCode.cpp) and [G/M/T dispatcher](../Repetier/GCodeCommands.cpp) define implemented forms in the checked source. Domain handlers implement command semantics. Per-board availability also depends on the active build profile and owner conditions. The [serial communication reference](communication.md) explains what is accepted on the wire and when protocol responses appear.

| Area | Source and behavior |
| --- | --- |
| Motion, homing and guarded probing | [GCodeMotion](../Repetier/GCodeMotion.cpp) · [Drive system](drive-system.md) · [Scans and probing](z-offset/scans-and-persistence.md) |
| Heater and thermal service | [GCodeThermal](../Repetier/GCodeThermal.cpp) · [Heater safety](heater-safety.md) |
| Machine controls and settings | [GCodeSystem](../Repetier/GCodeSystem.cpp) · [EEPROM and host fields](eeprom-zones.md#host-and-operator-entry-points) |
| Mesh handling (M3902 shift/transfer with Z and save with S) | [BedMeshCommands](../Repetier/BedMeshCommands.h) · [Mesh persistence](z-offset/scans-and-persistence.md) |
| M3912 start line | [Command and parameters](first-layer-control/automatic-start-line.md) · [State boundary](first-layer-control/m3912-state-boundary.md) |

Keep the syntax, units, mode and prerequisites with the command's behavior. Distinguish replies, state changes and work scheduled for execution. Retired entries such as M3913/M3914 belong in the [retirement evidence](https://github.com/Nibbels/Repetier-Firmware/blob/fb70946e88f69c29ac41ab31d935e3f6e3f46393/coordination/tasks/Task0032-filament-retirement.md). [Serial protocol replay](../tests/serial-protocol.py)
