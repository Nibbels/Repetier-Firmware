# Retired M3904 full bed mesh report

The owner retired the full grid dump on 2026-12-12 to recover Flash. On an
otherwise admitted host stream, a correctly framed M3904 request follows
ordinary unknown M-code handling and receives the regular protocol
acknowledgement. It produces no mesh output, requests no motion wait and
leaves the selected slot and machine inactivity timers untouched. Standard
framing, checksum, sequence and machine admission rules still apply. The
[current mesh commands](scans-and-persistence.md#what-changes-a-mesh-or-a-slot)
cover calibration, selection and persistence.

- Removal commit [8319c42cf54256410dc09adc7f3a5d2d8350d894](https://github.com/Nibbels/Repetier-Firmware/commit/8319c42cf54256410dc09adc7f3a5d2d8350d894).
- Last source before removal [042495282625c85ecaef00c78f7ff293976b4747](https://github.com/Nibbels/Repetier-Firmware/commit/042495282625c85ecaef00c78f7ff293976b4747).

## Former behavior

With S omitted, M3904 requested the active measured slot. S1 through S9
requested a measured slot for reading. If the requested slot matched the
available working mesh, the function reported the RAM grid. Otherwise it
streamed the saved format-10 profile through the header, payload CRC and
geometry checks before streaming its cells for output. It checked the
reference range, strictly increasing converted XY coordinates, the presence
of a zero-depth highest point and the lowest reconstructed Z. The working
mesh and selector remained in place, with no second mesh buffer.

The serial output wrote rows in increasing Y index and columns in increasing
X index, with semicolon-delimited values. The first cell was profile format
10. The rest of the first row held the measured X coordinates in millimetres.
Each following row started with its measured Y coordinate in millimetres.
The interior cells represented signed Z, calculated as the rounded reference
in motor steps minus the unsigned depth below the mesh's highest point.
P0 or omitted P printed those cells in steps. P1 printed them in millimetres.
The X and Y coordinates stayed in millimetres in both modes.

The `offset =` line reported the signed reference in rounded steps and its
millimetre equivalent. `Manual Z offset [um]:` reported the independent
stored manual field. `warpage =` reported the negative maximum depth in
steps and millimetres. Neither live SenseOffset nor nozzle clearance was part
of that output. `Last X index`, `Last Y index` and `Mesh slot` identified the
last measured index on both axes and the source slot.

The handler held the panel action exclusion through the wait and report.
It waited for queued moves, direct motion, pending Z correction and physical
E/Advance to settle. Pause could cancel the wait. The handler refused active
scans before and after the wait. The report serviced heaters and keepalive
during external EEPROM access and between rows of the RAM grid. Off and
unreadable profiles produced `Bed mesh unavailable`. A read failure or a
latched machine fault could also stop an in-progress dump. The predecessor
contains the
[command handler](https://github.com/Nibbels/Repetier-Firmware/blob/042495282625c85ecaef00c78f7ff293976b4747/Repetier/BedMeshCommands.h)
and [grid reporter](https://github.com/Nibbels/Repetier-Firmware/blob/042495282625c85ecaef00c78f7ff293976b4747/Repetier/BedMeshDiagnostics.h).

## Restoration on a test branch

When a restoration is approved, revert only the removal commit on a test
branch. Keep this documentation commit for the historical record. The
reverted production and test files should match the removal commit's parent
when tested directly against that parent. A clean revert of the published
removal in a temporary checkout reproduced the complete predecessor tree.
If a later baseline conflicts,
recover the former implementation from the parent and adapt it to the
current profile, parser and protection contracts. Requalify behavior,
both recovery margins, Flash and SRAM, and linked motion and service timing
before integration. Task0032 owns integration and updates the permanent
commit link if its integration method changes the removal SHA.

The [deferred four-line LCD idea](bedmesh-tilt-display-idea.md) records a
possible 4×4 or 4×6 display of bed tilt with minimum and maximum. It can be
revisited if an operator needs to assess tilt and memory becomes available.
