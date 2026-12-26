# G-code implementation guide

The [parser](../Repetier/GCode.cpp) and [G/M/T dispatcher](../Repetier/GCodeCommands.cpp) define implemented forms in the checked source. Domain handlers implement command semantics. Per-board availability also depends on the active build profile and owner conditions. The [serial communication reference](communication.md) explains what is accepted on the wire and when protocol responses appear.

| Area | Source and behavior |
| --- | --- |
| Motion, homing and guarded probing | [GCodeMotion](../Repetier/GCodeMotion.cpp) · [Drive system](drive-system.md) · [Scans and probing](z-offset/scans-and-persistence.md) |
| Heater and thermal service | [GCodeThermal](../Repetier/GCodeThermal.cpp) · [Heater safety](heater-safety.md) |
| Machine controls and settings | [GCodeSystem](../Repetier/GCodeSystem.cpp) · [EEPROM and host fields](eeprom-zones.md#host-and-operator-entry-points) |
| Mesh handling (M3009 active slot, M3902 manual Z transfer and optional destination) | [BedMeshCommands](../Repetier/BedMeshCommands.h) · [Mesh persistence](z-offset/scans-and-persistence.md) · [Retired M3904 grid report](z-offset/m3904-retirement.md) |
| M3912 start line | [Command and parameters](first-layer-control/automatic-start-line.md) · [State boundary](first-layer-control/m3912-state-boundary.md) |

Keep the syntax, units, mode and prerequisites with the command's behavior. Distinguish replies, state changes and work scheduled for execution. Retired entries such as M3913/M3914 belong in the [retirement evidence](https://github.com/Nibbels/Repetier-Firmware/blob/fb70946e88f69c29ac41ab31d935e3f6e3f46393/coordination/tasks/Task0032-filament-retirement.md). [Serial protocol replay](../tests/serial-protocol.py)

## Retired X45 controls

M3120, M3121 and M3300 P3 have no X45 override. Select X45 through Configuration > Ports. The [RF2000 output commands](../Repetier/GCodeThermal.cpp) work as follows.

| Command | Effect |
|---|---|
| `M3300 P1 S0` / `S1` | Save Off / On for X42 if available. |
| `M3300 P2 S0` / `S1` | Save Off / On for X44 if available. This replaces Auto. |
| `M3301 S0` / `S1` | Set X39 (230V) Off / On for this session. Every boot starts Off. |
| `M355 S0` / `S1` | Switch X43 lighting Off / On. Omit S to toggle. On boards without RGB the command reports no light output. X19 is independent. |

For M3300 and M3301 any nonzero S selects On, including S2. Use the menu for Auto. M206 can update eligible [saved port fields](eeprom-zones.md#saved-port-modes) individually. [Connector map](board-connectors.md#switched-outputs)

## Release documentation — complete command reference (pending)

The former Community Mod wiki is no longer available. Complete a self-contained G-code reference in this repository after the current command and calibration contracts have settled, before release. This guide is an implementation map, not yet the complete operator reference.

- Inventory the final receiver, parser, G/M/T dispatch and domain handlers, including receiver-owned commands, conditional board/tool availability and supported forms. Cross-check the inventory against the maintained host/linked replays and the exact release-candidate source revision.
- Document accepted parameters, units, defaults, ranges and omitted-parameter semantics; prerequisites, coordinate/mode interactions, physical actions, replies and asynchronous completion; persistent versus transient changes, safety limits, refusal and cancellation behavior.
- Include RF-specific calibration, compensation, SenseOffset, start line and diagnostic commands, as well as ordinary printing and host protocol commands. Distinguish communication/status activity from machine activity and document emergency/reset behavior. Distinguish intentionally silent no-ops, unsupported or retired forms, and explicit rejections; do not turn historical examples into promises of current support.
- Keep historical migration notes separate from the active command list. Do not rely on an external wiki as the authoritative source or begin a new firmware cleanup pass for this documentation.

Keep this obligation pending until the actual final command contracts and examples have been checked. No hardware operation or release authorization follows from the reference.
