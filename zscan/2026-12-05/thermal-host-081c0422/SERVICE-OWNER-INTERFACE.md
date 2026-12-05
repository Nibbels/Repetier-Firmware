# Scan-owner dispatch and remaining thermal service interface

Source review on exact integration #1984 (157251bf1d01988f58a43f5f9a2b301d6e75ff38) and new main 0afc391aa42777429463150e60e5a7ded05bd1a3 after PR #141. All following inspected source/doc Git blobs identical between the two revisions:

| Path | Git blob |
|---|---|
| Repetier/Commands.cpp | 0a725adbc796f2c430e3a8d2cd6b615917ecf0fb |
| Repetier/GCodeCommands.cpp | fdafe5550f1e4e512b780938ac6fa9fabef00be8 |
| Repetier/GCodeInput.cpp | fa776037d6c777bd3db3b7b543d377e28914236d |
| Repetier/GCodeSystem.cpp | c5cbf557907e4a914bf2a4942b785df12df5b10b |
| Repetier/GCodeMotion.cpp | 7fb6891621fe25beb0e4f3e49f03d87800bb980b |
| Repetier/GCodeThermal.cpp | 32a7888f56734f4567d603058e6d1bdb56c7dd11 |
| Repetier/RF.cpp | ef1462265d447fcfc3ff0b50c0d87ae045e57fc4 |
| Repetier/ScanProbe.cpp | 1adf85c2f84b3f3c656ed5749b64cb209bd05d6c |
| docs/z-offset/scans-and-persistence.md | 1b9052c2b59791810ebc5543708b998e7378c04e |

This is a source contract audit, not a transfer of #1984 linked numerical costs to #1995. PR #141 changes PrintPause.cpp only in production. Its green tested merge 5c9d48d89af799a39272c43c2d41e9264841cce5 has the exact same whole Git tree 608ab5778e3e6cd1a4de9f06f40b2a28461fba58 as main, but the actual push-image gate and linked rebind remain required.

## Observed and structural distinctions

In healthy commandLoop, readFromSerial precedes emergency preview. For active host-started ZOS, hostCommandPending forces an early return through periodic services before ordinary dispatch or pop. In this branch no ordinary receive consumer executes between the first and the periodic preview (serviceTransportFailure services TX only on its healthy return). The second snapshot has the same tail/partial frame, and the head can advance only through ISR publications. First eligible preview records its end head. If there are no new publications, the second is suppressed by the same-head check. If at least one arrives, a second full preview is possible. If the first snapshot has 127 bytes, a further publication without consumption would overflow the healthy ring, so a second expensive preview in this branch requires first size <=126. This does not provide a useful small universal cost for the pair; reinspection of previously scanned bytes may still occur. Preserve both worst-preview costs unless a proved independent interval or snapshot constraint removes one. No general claim about recursive periodic waits or parser recovery.

Panel-started HBS/ZOS takes the ordinary dispatch branch. No blanket scan admission filter in executeGCode. Individual handlers own their rules: G0/G1 and G28/M3028 are refused by actual scan movement/homing gates; G92/M84/M3006 have coordinate-ownership checks. M360 runs Printer::showConfiguration, M205 uses its existing field-wise thermal service, M117 has row rendering service. G4, M109/M116/M190 and several motion waits use the periodic pump; their total command length is not a no-service interval and must not be added as one. M104/M140, tuning/configuration and other setting/report handlers remain in ordinary dispatch subject to their own admission (do not assume scan-wide rejection or guaranteed stable positive demand); M3904 rechecks scan guard. This is a conservative inventory of relevant roots, not a complete per-handler transitive WCET or claim that all branches execute during a scan.

The documented semantics are deliberately asymmetric: host-started ZOS keeps ordinary queued commands in order until the scan ends, including a queued subsequent M3900. During a panel-started scan M3900/M3901 are refused without changing settings. Both preserve valid M112 preview and panel cancellation. Replacing the host-only dispatch fence by a universal queue deferral changes observable behavior: a formerly refused panel-scan M3900/M3901 may later execute. Do not silently adopt that simplification, and do not defer any heater-off/terminal control by assuming M112 is the only relevant safety path. No new behavior selection here.

## Concrete production-owner acceptance

The independently verified [#1984 attribution](SERVICE-ENTRY-1984.md) shows that the worst finite service delay is dominated by the full synchronous M360, not by the numerical fit: 683906 of 821682 elapsed clocks (83.23%). This is not a deadline violation. Preserve current protocol/ownership as the default. For Task0032's shared integration, prefer testing a narrowly owned thermal-only checkpoint at complete M360 report lines; separately close the outer interval that includes fit, readFrame/ordinary parser, up to two preview calls, and all periodic/caller tails. Existing source and exact bounds: [M360-CHECKPOINT.md](M360-CHECKPOINT.md), [HOST-REBIND-1984.md](HOST-REBIND-1984.md), [THERMAL-COMPOSE.md](THERMAL-COMPOSE.md), [REBIND-1984.md](REBIND-1984.md). Need an actual accepted-entry guarantee, not a hypothetical reduction obtained by subtracting dispatch span from old measured total.

Accept a production partition only after its owner has proved call-site ordering and reentrancy, emergency/transport/terminal priority and exact queue/ACK behavior, absence of extra grant owners, actual no-tick and taken-tick costs including carry/remaining thermal tail, full ordinary parser/admission and other TX volume, and reservation/consume/progress inequalities from actual originating tick. A mere service check does not reset a deadline. Verify existing M3900/M3901 panel rejection and host ordered deferral, cancellation, M112, immediate protection behavior, exact healthy M360 output and interruption at a complete line if terminal; retain full-ring and thermal positive/partial/off/wrap witnesses, all four actual ELF and required CI/stack gates. No deadline changes or hardware experiments. Any broader scan dispatch policy is a user-visible decision for the owner, not an archive worker patch. No additional Z-scan numerical algorithm work identified by this evidence.

Remaining shared proof is the actual outer service interval plus general motion/transport/stack qualification; Task0032 is sole production writer. No production modification. releaseProof=false.
