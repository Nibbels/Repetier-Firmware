# One-point pre-print scan command and anchor storage

Assessment of alternatives for the zScan worker at `07f1fd75`, using its
PR merge `fa16858936bee6f87c9af638804fdd41a7cf8d8a` on target
`765e372b7e4d699956ec37718c4291a026a23518`. The measured source tree
under Repetier is `11718c9d89a3db96457a11d95b988a43bc0fc0ce`.
The implementation on the worker is described in the [current command
reference](scans-and-persistence.md#z-offset-scan-commands-m3900-and-m3901).

## Operator requirements and existing interfaces

The full heat-bed mesh scan starts exclusively from the panel. The measured
comparison used the former Standard, PLA and ABS actions. The current
[full bed scan](scans-and-persistence.md#running-the-full-bed-scan) has a single start. The one-point offset scan has
both a panel start and a blocking host start. The panel currently offers
no X or Y anchor editor. The manual Z offset and scan lift shown on the
panel have distinct purposes.
[Panel actions](../../Repetier/UiActions.cpp#L335-L374) ·
[Menu definitions](../../Repetier/UiMenu.h#L368-L391).

The firmware already reports both persistent anchors through M205 and accepts
them through M206 as separate type-0 bytes in the internal EEPROM. X is at
2563 (0x0A03), Y at 2564 (0x0A04). The factory values are 5 and 5.
A host edit must pass type, address, block validation and idle admission. For
these fields the temperature targets and heater duties must all be zero.
This makes M206 suitable for the default location between jobs. An already
heated pre-print sequence needs a RAM override if it is to choose a different
location without changing the defaults.
[Field list](../../Repetier/EepromZoneHostFields.h#L65-L67) ·
[Host admission](../../Repetier/EepromZoneRuntime.cpp#L247-L277).

A pre-print scan can run after heating and before the first ordinary queued
G0/G1 or start line. A published travel or E-only move can already mark the
job Printing. Waiting for an empty move queue alone does not set the job
back to Idle. The delayed idle transition, the pause and script guards,
and the outer foreground command ordering matter. Routine scan failure
does not interlock the remainder of the host file. A requirement to print
only after a successful scan would be a separate behavior change.
[Move publication](../../Repetier/Printer.cpp#L296-L305) ·
[Idle transition](../../Repetier/RF.cpp#L166-L179) ·
[Host command loop](../../Repetier/Commands.cpp#L43-L60).

## Why the previous M3901-only deletion grew

In the controlled earlier RF2000v2 link the shared machine-command
dispatcher grew from 11,410 to 11,522 bytes. No other function changed
size in the variant retaining all message prefixes. Shortening the four
prefixes then recovered exactly 24 bytes, for a net increase of 88.
The dispatcher starts at byte address 0x117C6 in the control and the
fixed-message variant and ends below 0x20000 in both. The trampoline
section holds 904 bytes at the same addresses in both maps. The same
unaffected function crosses 0x20000 in both raw images. The measured
increase comes from code generated inside the dispatcher. Its instruction
count rises from 4,857 to 4,864. The new dispatcher has 49 additional
four-byte JMPs, while the count of other four-byte instructions is the same.
Seven extra instruction words and 49 extra second words exactly account for
112 bytes. The switch decision tree already differs at 0x11806. Both raw probes
omit the final recovery padding.
[Original patches and maps](https://github.com/Nibbels/Repetier-Firmware/tree/7948be0fedf2a7b1fa9057c242ac13bbb9dd4354/zscan/2026-12-04/beta-ui-21d33142/m3901-assessment).

## Measurements for the reduced command

The private alternatives all retain the physical probe, drift and clearance
checks, independent panel cancellation and common mesh shift. The offset
scan takes its full correction from the saved active mesh. They remove
M3901, the S factor, the clock-based selection of an anchor when X0/Y0
is supplied, the configuration readback and automatic point persistence
from M3900. Time-derived spreading around measured supports remains. Invalid
decoded options, including former R/P/S, cannot silently start a scan.
The host start waits for completion and declines an already active scan.
The menu can still cancel its running scan. With no usable stored mesh,
the variants stop before homing or moving to a probe point.

The variants with a runtime point keep the persistent defaults separate
from the working pair. They validate supplied whole grid indices before
changing either axis. The active mesh determines the usable interior and
the bounded measurement neighborhood. A runtime request never writes an
anchor to EEPROM. Both a subsequent bare M3900 and a panel start reuse the
working pair. Startup or an explicit full settings restore loads the defaults.
A changed persistent X or Y takes effect on that axis. A same-value M206
echo skips publication and an unrelated edit to scan lift preserves both
working indices. The tables describe private trial builds.

All entries below are bytes saved against a fresh, unchanged native full
link on the same board. A negative saving is growth. On RF2000v2 the
unchanged image uses 256586 Flash bytes and 6142 bytes of static SRAM.

| Host syntax | Persistent anchor editor | RF1000 | RF2000 | RF2000v2 | RF2000-X44 |
| --- | --- | ---: | ---: | ---: | ---: |
| Start only | M206 | 1046 | 754 | 754 | 798 |
| Start, optionally a complete XY pair | M206 | 782 | 494 | 494 | 438 |
| Start, optionally X and/or Y individually | M206 | 622 | 468 | 468 | 412 |
| Start only | Menu only | 774 | 516 | 516 | 536 |
| Start only | Menu and M206 | 716 | 458 | 458 | 478 |
| Start, optionally X and/or Y individually | Menu only | 346 | 230 | 230 | 72 |
| Start, optionally X and/or Y individually | Menu and M206 | 264 | 144 | 144 | −10 |

Menu-only persistence removes just the two anchor entries from the M205
report and M206 write whitelist. The two byte fields retain their EEPROM
addresses, defaults, validation and boot loading. Dedicated menu controls
display and change each stored index. The tested controls admit a changed
value only when idle with heaters off. The runtime host option works after
preheating. The three start-only alternatives save four global SRAM bytes
on every board. All four alternatives with runtime coordinates retain the
baseline global SRAM usage.

For the stated pre-print use, prefer a bare start or one complete XY pair,
with the existing M206 fields for persistent defaults. The pair saves
26 more Flash bytes than independent X/Y on RF2000, RF2000v2 and X44, and
160 more on RF1000. It rejects a lone axis before motion. A dedicated menu
with bare host start and the two M206 anchor fields removed is only 22 B
smaller on RF2000v2 and lacks per-job coordinate selection. Removing the
runtime option entirely saves a further 260 B on RF2000v2 when M206 is kept.

The complete-pair alternative uses 256092 B on RF2000v2. RF2000 and
RF2000v2 still require at least 2650 and 2652 B respectively. RF1000 and
X44 pass the checked recovery layout, including both reserves. Physical
printer acceptance and full candidate CI would follow implementation.

## Replays

Four-board host runs exercise the M206 whitelist, changed-field admission,
same-value echoes, saved readback, bulk saves and full restores. The two
menu configurations with public M206 fields also exercise the real menu
editing code. Additional checks confirm that menu-exclusive configurations
reject both anchor addresses for all host wire types while admitting the
adjacent scan lift. The single-point scanner and real decoded command flags
were replayed with instrumented motion and sensor inputs. The paired syntax
was checked on sequential scans and panel starts, partial or invalid input,
retired parameters, busy/active states, interrupted output drains and
missing or unusable mesh data. The physical point and uniform mesh result
are checked during successful replay. Once the mesh reload succeeds, a
later probe or geometry abort retains the newly selected working pair.

[Reproduction archive](https://github.com/Nibbels/Repetier-Firmware/tree/5939b512c319eb85133a57acc5c668e27b626bcf/zscan/2026-12-04/point-command-fa168589)
contains exact private patches, source-tree identities, native build
commands, map and ELF evidence, and host tests. It includes the additional
RF2000v2 control that only marked the legacy command handler noinline
and grew by 100 bytes. No private firmware variant was selected for the
worker branch by this investigation.
