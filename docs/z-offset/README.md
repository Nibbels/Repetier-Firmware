# Z-offset and compensation subsystem — engineering map

[Current mesh commands and storage](scans-and-persistence.md#what-changes-a-mesh-or-a-slot) covers scan-owned homing, automatic saves, Off, flat fallback and the M3902 transfer.

**Retired feature — Digit CMP / Digit-Z:** [complete feature record, removal commit and restoration contract](digit-cmp-flash-reserve.md). The 12 December retirement removes its reversible force-dependent Z term and switch; shared filtering/Digit Flow, standard SenseOffset, geometric compensation and protection remain.

**Pending storage-coordinated cleanup (2026-12-07):** [Measured-only BedMesh / boundary-cell removal handover](bedmesh-edge-cleanup-handover.md) — planning input for the normalized EEPROM profiles in #176 and Task0032; not integrated firmware behavior.

**Integrated scan design (final qualification open):** [Beta implementation and qualification](beta-scan-implementation.md), [live checkpoint](update-checkpoint.md), and [retirement/evidence map](beta-retired-paths.md). The historical engineering map below remains the subsystem context; it does not qualify the beta.

**Contact geometry and fit (2026-12-05):** [Mathematics, series compliance, force/pressure assumptions and uncertainty](contact-curve-mathematics.md) · [A–F research comparison and decision](contact-fit-evaluation-2026-12-05.md). The selected all-point hinge remains unchanged. These are synthetic mathematical studies, not new hardware observations or linked firmware acceptance.

> **Historical engineering source checkpoint (2026-12-01).** Reviewed against PR #117 source `0de751f` and integration owner rules `2e89bbc`. See [motion timing and exact-image evidence](../motion-timing.md) and [first-layer handover](../first-layer-control/README.md). No firmware change, new test run or printer experiment was made for this documentation patch. RF1000, RF2000, RF2000v2 and X44 are the build scope.

## What the mechanics do

The print gap depends on nominal Z, the scanned heat-bed shape, the saved manual Z offset and SenseOffset. The former Digit-Z force term is retired. The machine also drifts as the bed, nozzle and structure heat up.

**SenseOffset is not a replacement for the scan or for calibration.** An excessively close nozzle can increase extrusion force because the gap provides less outlet space for polymer. A DMS strain gauge measures force, not melt pressure. Pressure can also rise due to a clog, speed, material, temperature, filament/cable preload or a dirty nozzle.

The authoritative formula and coordinate/state ledger are in [offset-ledger.md](offset-ledger.md#simplified-formula-for-printing-normal-z--0); the nominal fade bounds, ECMP and the distinction between planner, correction target and applied motor steps are in [first-layer geometry](../first-layer-control/z-compensation-and-ecmp.md). Eligibility and priming exceptions belong to [SenseOffset](../first-layer-control/sense-offset.md) and [DigitFlow](../first-layer-control/coordinate-frames-and-extrusion.md#dms-speed-is-orthogonal-to-user-speed-override). The motor pulse owner is described in [motion timing](../motion-timing.md).

## Files to read

1. [Offset ledger and actual formulas](offset-ledger.md) — persistent vs live and what contributes.
2. [**Mod Menu live transfer: SenseOffset → persistent Z-offset**](history-and-workflows.md) — Z-up/down alternation, 5 µm steps and EEPROM behavior.
3. [Lifecycle and possible Z jumps](lifecycle-and-findings.md) — boot, Z homing versus stepper disable, consecutive prints, M3006, M3909, menu, mesh save; prioritized source-backed findings.
4. [Full heat-bed scan, point Z-offset scan and storage](scans-and-persistence.md) — calibration procedures, what is committed and when.
5. [Thermal drift and strain-gauge uncertainty](thermal-and-force.md) — historical coefficients, approximate physical behavior, error sources.
6. [Digit CMP / Digit-Z — retired feature](digit-cmp-flash-reserve.md) — formula, dynamics, rationale, exact removal and restoration.
7. [First-layer fade-out and ECMP](../first-layer-control/z-compensation-and-ecmp.md), [SenseOffset](../first-layer-control/sense-offset.md), [adaptive M3912 priming](../first-layer-control/automatic-start-line.md) — allied mechanisms.

## Caution for firmware fixes

**Do not reset a positive SenseOffset abruptly in mid-print:** that can move the nozzle closer and damage a part or bed. Design a **new-print / old-print boundary** and appropriate safe Z state first; separate logical 'controller enabled' from retaining/removing already-applied physical offset. Test with real G-code sequences. Do not treat a perceived random Z shift as proven to have a single cause.

See [lifecycle-and-findings.md](lifecycle-and-findings.md) and [the homing lifecycle patch](lifecycle-homing-fix.md) for the fixes and remaining no-homing risk.
