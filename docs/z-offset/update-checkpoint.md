# Z-scan update — current checkpoint (2026-12-04)

## Authority and current state

The owner assigns this worker to zScan, the bed-mesh scan and shared
pressure/contact calculations. Another chat owns common UI/general Flash
optimization. Continue all zScan development on `update/zscan` through
[PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128). Keep durable
qualification evidence on `archive/ci-evidence`. The former contact-witness
branch ended at `01b8d3dfd5e4e21441d94cf185db391910b16769`, included in
the history of `update/zscan`. All seven former contact-witness workflow heads
and the three research milestones are reachable from the worker branch. The
research notes and their evidence links remain in this tree.
Task0032/0039 remains the sole production integrator on `ai-firmware-review`.
No target merge, printer execution or flashing is performed here.

### Automatic mesh persistence and the scan reference

Full bed scans clear the RAM grid before their first home. One-point scans read
the selected measured grid as calibration data. Both suspend Z compensation at
admission, drain prior motor output and use the same switch-contact-to-first-lift
sequence. A wrong reference, residual correction or lost contact aborts the
approach. At homing the slow second switch contact establishes motor and
nominal Z zero. Only the scan may apply the counted clearance lift. Ordinary
homing makes the selected mesh or flat fallback effective after all axes are
referenced. Losing a reference suspends compensation. M3000/M3001 and their
deferred timer tasks have been removed.

A complete scan commits its changes before announcing success. The menu save
action, RAM dirty marker and pending manual-transfer UI have been removed.
M3902 accepts Z0 with an optional destination and commits the grid, zero
manual Z and active selector. M3904 replaces M3013 and reports without
switching slots. M3009 S-1 selects Off. Off preserves all nine slots.
The existing EEPROM geometry invalidation, verified write, scan/idle and
switch checks serve separate purposes and remain in force.

[Operator commands, retention and restart behavior](scans-and-persistence.md#what-changes-a-mesh-or-a-slot)

### Mesh persistence qualification

On the same target (`765e372b`), automatic persistence and scan homing
added 230 B of raw Flash on RF1000, 496 B each on RF2000 and RF2000v2,
and 536 B on X44. Global SRAM fell by 3 B on every board. The comparison
uses the preceding fixed-Z16 build and the original mesh persistence build.
[Fixed-Z16 build](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47320370896) ·
[First mesh persistence build](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47335394364).

The integration target advanced to `236a7e21` with a change to the
extruder direction timer. GitHub built the combined firmware at
`02ab384904e7bbc86d67e1477d61b490d5f9f0cc`, firmware tree
`5ac07d3088ec3d67b787ca93cb700720a5b5ad98`. The table includes the
effect of that target change. The gap is measured after placing 256 B
of internal recovery padding.

| Board | Raw Flash (B) | Global SRAM (B) | Gap to bootloader (B) |
| --- | ---: | ---: | ---: |
| RF1000 | 246624 | 6050 | 7072 |
| RF2000 | 253278 | 6018 | 418 |
| RF2000v2 | 253282 | 6136 | 414 |
| RF2000-X44 | 249152 | 6033 | 4544 |

The host tests inject lost switch contact, mismatching Z counters and
residual compensation before the first lift. EEPROM tests interrupt each
programmed byte and interrupt recovery again after restart. The 73 fit
cases replayed on each of the four hosted ELFs matched their expected
results. The largest observed slice used 100,224 cycles (6.264 ms at
16 MHz) and the largest numerical stack used 124 B including entry return.
The original two failing workflow conclusions include downstream checks of
linked instructions and the timer-register inventory. The four firmware
images built. The supplemental workflow passed.
[Canonical #1869](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47338773501) ·
[Native #305](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47338773316) ·
[Supplemental #825](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47338773359).

### Fixed Z microsteps and four-board recovery layout

[PR #132](https://github.com/Nibbels/Repetier-Firmware/pull/132) was ported
onto the temperature-neutral full-bed scan in worker commit
`e95a625a31f877a4cfff42867124443b9fb42235`. Z uses 16 microsteps on every board.
XY and E offer 16, 32 and 64. Turning the encoder beyond a supported limit
when both channels already match leaves the motors, homing and active mesh
alone. Z steps/mm calibration and manual jog remain independent. A new full
scan writes format 9 to its slot. Firmware requires that new scan before it can
use a mesh saved in an earlier external format.

These figures compare the same integration target (`765e372b`) before and
after the microstep change. All four boards now meet both 256-byte reserves.

| Board | Raw Flash before (B) | Raw Flash after (B) | Saved (B) | Globals after (B) | Internal padding (B) | Free to bootloader (B) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 247246 | 246310 | 936 | 6053 | 256 | 7386 |
| RF2000 | 253708 | 252756 | 952 | 6021 | 256 | 940 |
| RF2000v2 | 253710 | 252760 | 950 | 6139 | 256 | 936 |
| RF2000-X44 | 249470 | 248532 | 938 | 6036 | 256 | 5164 |

[Canonical #1866](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47320370896),
[Native/CMake/pair #302](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47320370857)
and [Supplemental #822](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47320370901)
passed on PR merge `bfde4412bb892c420d785769e1c38e0b42ae451f`
(source `38ae06c42c3ce38c836c72f95ceeae8005607651`, target `765e372b`).
The canonical run includes 116 host reports and all downstream linked
motion/transport and IRQ ledger checks. The firmware subtree matches the
[first combined run](https://github.com/Nibbels/Repetier-Firmware/tree/361c6b91f85a3372f3467f1134f6f9621cbc6add/zscan/2026-12-04/microsteps-zscan-e95a625a).
Only the timing-analysis tools changed between runs. On X44, a missing
compiler line annotation had hidden a register store from the diagnostic.
The corrected check requires the unique linked store to the cadence symbol,
the constant and register that reach it, and the absence of a bypass.

The ELF and flashable HEX for each board are byte-identical across the two
combined runs. Replaying 73 contact-fit cases on each final hosted ELF
(292 total) reproduced every expected status and numerical result.
At 16 MHz the longest observed uninterrupted fit step took 100,224 cycles
(6.264 ms). The largest full search used 1,934,116 cycles. The largest
observed numerical stack was 124 B including the entry return. The
reconstructed fit call graphs required 3 B for begin and at most 127 B
for advance. The measurements are finite cases and exclude interrupt
nesting and the full foreground service response. The
[qualification record](evidence/microsteps-zscan-ci.json) and
[original artifacts and replay bundles](https://github.com/Nibbels/Repetier-Firmware/tree/399f895a47415b2b0ba4255f51bf0e99e2eb3901/zscan/2026-12-04/microsteps-zscan-38ae06c4)
pin the run identities, binaries, linked evidence and bounds.

### Single full-bed scan under operator-selected conditions

The Z menu now offers one full-bed action, **Scan Bed Mesh**. Set bed and nozzle
temperatures and allow the printer to settle before starting. The scan never
sets or waits for a heater target. It performs one grid acquisition, retains
the final force check and saves the grid in the active slot. On a dual-tool
printer select the T0 reference nozzle first. The scan does not switch tools.
The former Standard/PLA/ABS selection and the material-specific final nozzle
measurement have been retired. Normal completion and cancellation preserve
the current heater setpoints, including edits made during the scan.

GitHub tested source `aa261f66` on target `765e372b` at PR merge `5431955f`.
[Canonical #1864](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47315360093)
and [Native #300](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47315360177)
independently reproduced the controlled four-board raw Flash and SRAM measurements before the fixed-Z change. At that stage RF2000 and RF2000v2 required additional Flash for the
two mandatory 256-byte recovery reserves and whole-partition placement.

| Board | Raw Flash before (B) | Raw Flash after (B) | Saved (B) | Globals after (B) | Recovery result |
| --- | ---: | ---: | ---: | ---: | --- |
| RF1000 | 250156 | 247246 | 2910 | 6054 | 260 B internal, 6446 B to boot |
| RF2000 | 256584 | 253708 | 2876 | 6022 | at least 268 B over budget |
| RF2000v2 | 256586 | 253710 | 2876 | 6140 | at least 270 B over budget |
| RF2000-X44 | 252378 | 249470 | 2908 | 6037 | 256 B internal, 4226 B to boot |

Public scan replays cover cold and heated starts, independent tool setpoints,
operator edits during acquisition, cancellation, pressure faults and failed
persistence. The grid retains the measured values in all three successful
temperature scenarios. A terminal heater fault still owns its independent
emergency shutdown. Canonical retained 116 host reports without host failures.
Both build workflows failed only the two recovery layouts shown above.
Subsequent whole-image checks were skipped.
[Supplemental #820](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47315360108)
passed its two selected jobs. The [exact run and artifact record](evidence/neutral-hbs-ci.json)
and [immutable archive](https://github.com/Nibbels/Repetier-Firmware/tree/e18c69db17d55a4db06534fbb0eacca30b4c2ad9/zscan/2026-12-04/neutral-hbs-aa261f66)
pin the source, test output, maps and fitting images. See the
[operator instructions](scans-and-persistence.md#running-the-full-bed-scan).

### Earlier combined candidate

The combined candidate was `21d331423a92ba1138f5a78c5c8dad93dafda684`.
It incorporates target `58d3cee774b2fbb86f8279124ae70f1d27a68e18` and
[UI PR #131](https://github.com/Nibbels/Repetier-Firmware/pull/131) through
merge `baeb9fdd`. The [UI report](../ui-flash-cleanup-20261204.md) lists
the changed labels, physical row buffers and operator controls.

The owner approved retirement of M3902's R/E edit modes (`ddd2242d`) and
M3941 (`21d33142`). R or E rejects the complete M3902 request before any
Z shift, manual offset transfer or S save. The two exclusive mesh editing
functions and the dedicated temperature reporter were removed. M105 reports
the optional X35 temperature at one decimal place on the RF2000 family.
M360 and M3013 remain available. This owner decision supersedes the earlier
Task0040 R/E retention guidance for this candidate.

**RF1000 and X44 fit the recovery layout. RF2000 and RF2000v2 still exceed
the Flash budget.** The following staged native measurements use identical
compiler inputs and target revision. Savings are raw linked bytes against
the preceding column's build. The starting build is zScan on target `58d3cee7`.

| Board | Starting Flash B | UI saved B | M3902 R/E saved B | M3941 saved B | Final Flash B | Final globals B | Recovery layout |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| RF1000 | 254278 | 3428 | 706 | 0 | 250144 | 6056 | 256 B internal, 3552 B to boot |
| RF2000 | 260734 | 3316 | 730 | 116 | 256572 | 6024 | needs at least 3132 B |
| RF2000v2 | 260738 | 3318 | 730 | 116 | 256574 | 6142 | needs at least 3134 B |
| RF2000-X44 | 256602 | 3406 | 728 | 102 | 252366 | 6039 | 256 B internal, 1330 B to boot |

Both internal and boot reserves require at least 256 B. The lower bounds
for the two oversized boards precede placement of whole linker partitions.
The UI change saves 38 B of global SRAM on RF1000 and 34 B on each other
board. The [controlled resource comparison](evidence/beta-ui-retirements-comparison.json)
pins the build inputs, production trees, raw sizes and resulting margins.
The earlier [scan-only CI record](evidence/beta-f8487a0-ci.json) used target
`46db48fa` and gives the historical four-board baseline.

## Follow-up on the current integration target

The next PR merge `c820f2138b564dd638f7ee93a41441128ca66ad3` combines
worker head `8b66634f025ccbed24d06c5cc232ced3f728a360` with target
`765e372b7e4d699956ec37718c4291a026a23518`. The target's HAL update
preserves the extruder timer's remaining delay across an imminent compare.
That target adds 12 raw Flash bytes on all four boards compared with the
previous table. The worker's source-proof change touches only its test and
documentation. The controlled UI and G-code figures above use a fixed target.

| Board | PR-merge raw Flash B | Global SRAM B | Recovery layout |
| --- | ---: | ---: | --- |
| RF1000 | 250156 | 6056 | Pass |
| RF2000 | 256584 | 6024 | At least 3144 B over budget |
| RF2000v2 | 256586 | 6142 | At least 3146 B over budget |
| RF2000-X44 | 252378 | 6039 | Pass |

[Canonical #1861](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47304709856)
passes the host checks, including the source transfer, all numerical
refill controls and the unchanged 46 scan observations.
[Native #297](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47304709881)
matches all four sizes. Both fail only the RF2000 and RF2000v2 recovery
layouts. The two fitting boards retain their 256 B internal reserves and
respectively 3540 and 1318 B boot margins.
[Supplemental #817](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47304709835)
passes its selected jobs. The [exact run and artifact record](evidence/beta-ui-proof-ci.json)
identifies the tested merge. The [matching archive](https://github.com/Nibbels/Repetier-Firmware/tree/3e4e25a73e911af4d96ead46c72856d8084ca1e5/zscan/2026-12-04/beta-ui-8b66634f)
retains the successful refill report, maps and fitting-board images. Later
linked and CMake/pair checks were skipped.

## Hosted checks on the combined firmware at 21d33142

Both hosted compilers match the sizes in the table on PR merge
`08b196fc5eada4ebaf6272c591fcb26ae8c8a075` (source `21d33142`).
[Canonical #1859](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303139274)
passes the UI, mesh, probe, HBS and ZOS host tests. Its delayed-refill
source check rejects four changed motion-file fingerprints before its
numerical controls start. Two board layout checks fail.
[Native #295](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303139195)
has the same two board failures.
[Supplemental #815](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47303139228)
succeeds under its existing job conditions. Later canonical linked audits
and native CMake/pair checks were skipped. The 46 dynamic observation rows
retain their previous hash. The [CI record](evidence/beta-ui-retirements-ci.json)
and [archived outputs, maps and original artifact hashes](https://github.com/Nibbels/Repetier-Firmware/tree/869d3b560aaf1b132232ea069443b1c047cd822b/zscan/2026-12-04/beta-ui-21d33142)
bind these results to this merge.

The subsequent [source transfer review](beta-motion-policy.md#delayed-refill-e-arrival-proof-on-the-scan-branch)
covers the four motion files for the previously declared ordinary host
moves. With those four pins updated, all eleven source checks, 160 manifests,
20,480 windows, 20,480 terminal-prefix windows and three counterexamples
pass locally. The acceleration test also passes 4,657 cases, including 960
checks against the uncapped ordinary path. This test change does not alter
firmware, expand the proof to scan moves or qualify the final images.

## Completed scan work and exact arithmetic evidence

HBS and ZOS share one point probe: unloaded drift
admission, fresh local zero, one compression/unloading trace, a continuous
plateau/line fit, and physical clearance before publication. The old fine
reapproach and seven-point/weighted correction are removed, including their
exclusive helpers and controls. ADS1100 stays at 8 SPS/PGA1; scan XY requests
remain capped at 40 mm/s and 500 mm/s² per axis.

The selected [exact integer arithmetic change](beta-integer-math.md) touches
only `PressureMeasurement.h` and the successful-window branch of
`ScanProbe.cpp`. ProbeTrace and Drift retain bounded integer sums until
their float use; the stable-window mean is calculated once. No approximation,
persistent cache or changed force/contact criterion is introduced.

Controlled before/after native probes on the prior integrated scan source
save **216 Flash bytes on each of four boards**, with unchanged global SRAM.
RF2000v2 attribution is fit -98 B, Drift evaluation -84 B and duplicate mean
division removal -34 B. The newer target independently adds 538/540 raw Flash
bytes and four global SRAM bytes; keep that separate from the scan saving.

All 376 numerical rows and 46 dynamic observation rows remain byte-identical.
All 73 fresh actual-ELF Fit results and cooperative phase/index/status traces
also match. The observed RF2000v2 maximum total numerical demand decreases
23.734%, largest slice 18.100% (7.648375 to 6.264 ms), and numerical stack
126 to 124 B. These are finite diagnostic observations, not an all-input WCET,
whole-foreground stack proof or final-image real-time qualification.

The supplemental actual-header Drift comparison passes 2524314 direct
evaluations and 526034 public records, with 2086664 bit-identical regression
traces, full signed ranges, wrapping, chronology faults and slope-threshold
controls. Normal pressure, probe/landing, HBS/traverse, ZOS/reuse and cadence
tests pass. Current dynamic cases retain 696/1436 accepted requested points,
15/46 complete selected runs, zero force-free acceptances and maximum
accepted geometric error 1.171875 micrometres. These selected synthetic
cases establish no population reliability or hardware accuracy claim.

The [compact evidence record](evidence/beta-integer-math-local.json), linked
replay/Drift archives and
[original controlled ELF pair](https://github.com/Nibbels/Repetier-Firmware/tree/40db9af0954640131b2fe9fb9d39bdb6127e417f/zscan/2026-12-04/beta-integer-7fdea0ae)
retain code/image/tool identities and reproduction inputs. The old one-image
conditional fit bound is not relabeled as a bound for the new ELF.

## Earlier hosted round and qualified predecessor

The preceding candidate `fc5517e0cb3985889b7158346133e6713cd7b1a2` was tested
as merge `9dab26e8c8531e38b1acac39a26a30e1947760b1` on target `18f79ad8`.
Canonical #1845 and Native #281 fail all four recovery-image budgets;
Supplemental #801 and all canonical host tests pass. No compiler integration
or source-cleanliness failure remained. Subsequent linked/CMake/pair gates
were skipped, not passed. Its [CI record](evidence/beta-fc5517e0-ci.json) and
[original artifacts](https://github.com/Nibbels/Repetier-Firmware/tree/0173577f148db0408ff5b0a01e668b959e7e4258/zscan/2026-12-04/beta-fc5517e0)
remain historical evidence, not tests of the new arithmetic candidate.

Qualified rollback remains `bc7f925f306b07f089607f56139d8043d3101ff7`,
target `f4e2f5566666cbe6bb83874c8d60dc592aaea031`, tested merge
`c6989e52535cd021bd58a8f471a959b9b924f0d9`: Canonical #1830,
Native/CMake/Pair #266 and Supplemental #786 passed.
[Exact bindings](evidence/scan-integration-bc7f925f.json) are retained.
The [pre-beta checkpoint](https://github.com/Nibbels/Repetier-Firmware/blob/f2c70a173cc5186cf20e2c9fce387f1e788d15aa/docs/z-offset/update-checkpoint.md)
and [retirement map](beta-retired-paths.md) preserve previous source and coverage.

## Remaining integration obligations

1. All four recovery layouts now fit at fixed Z16. The [G-code assessment](gcode-retirement-candidates.md) contains historical measurements against larger predecessor builds.
2. Keep the conditional whole-program stack, interrupt nesting and foreground thermal/service budgets separate from the finite four-image fit replays. Physical qualification requires separate authorization.
3. Integration of the zScan candidate into `ai-firmware-review` belongs to Task0032/0039. PR #128 remains a draft.

The [pre-print command assessment](point-command-assessment.md) compares
seven private reductions of M3900/M3901 on four boards. A full-strength
host start with one optional XY pair, existing M206 defaults and no new
menu saves 782/494/494/438 B. It retains the requested anchor in RAM for
later scans. The current branch still ships the existing M3900/M3901
interface. The report also localizes the earlier M3901-only regression to
machine-command dispatch.

Current mechanism/evidence links:
[implementation](beta-scan-implementation.md),
[resource diagnosis](beta-resource-closure.md),
[cooperative fit service](beta-fit-service.md),
[pressure service](beta-pressure-service.md),
[caller/dynamic comparison](beta-cooperative-callers.md),
[first-layer objective](first-layer-accuracy-budget.md).
Preserve refusal cases, spatial shape versus common-offset distinctions, and
the separation between software diagnostic evidence and physical calibration.
