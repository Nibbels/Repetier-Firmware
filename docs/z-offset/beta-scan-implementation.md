# Beta Z scan: selected implementation and live checkpoint

## Owner direction, 2026-12-03

The owner authorizes one actual beta implementation, small durable commits,
retirement of superseded scan paths and subsequent exact software qualification.
Keep the existing small XY variation. Select for repeatable mesh shape and a
repeatable common reference; an unknown fixed manual Z correction is acceptable.
Hardware measurements and first deployment remain a separate owner action.

The new physical observation is a slow unloaded signal change while warming
with filament coupled into the hotend: approximately -130 to above +500 digits,
possibly over several minutes. Relaxing filament preload is a plausible cause,
not an identified exponential time constant. A free hotend means both filament
and any modification-dependent feeder/bearing contact must be clear of its DMS
load path. A short feeder-only filament spacer may prevent the reported bearing
arm contact. Software cannot verify that mechanical preparation from one DMS
reading, nor certify thermal geometry from a stable force signal.

The owner reports that X motion carries the hotend/DMS, whereas Y/Z move the
bed. This motivates settling and scan-local gentle movement, not an assumption
that the shared frame and loaded contact cannot transmit Y/Z disturbances.

## Contact-fit research disposition (2026-12-05)

The owner's physical-model and mathematics discussion is now consolidated in
[contact-curve mathematics](contact-curve-mathematics.md) and the
[independent A–F evaluation](contact-fit-evaluation-2026-12-05.md).
The question was whether early force measurements disturbed by nozzle residue
should be removed, physically replaced with stronger samples, or excluded only
from a **second** regression after the first plateau/loaded-line intersection.
The 20,320-curve synthetic two-stage comparison favored the selected
**all-point single hinge fit (A)** on median geometric error and availability;
option F (remove the single point nearest the first intersection) was close
and had a slightly better modeled P95, but worse median and eight additional
refusals on the 4,320-curve holdout. The research curves are **not actual
scan capture occupancy**, compiled AVR replays or hardware measurements.
**No production sampling, depth, force or fitting change** results from
this research; the existing safeguards and software qualification stay in force.

## Selected design

1. Reuse the current single-shot ADS1100 at 8 SPS nominal and PGA 1 for the
   first beta. Higher rates reduce code resolution; PGA changes range and
   clipping. The alternatives and exact data-sheet evidence are archived in
   the ADC review. Do not silently change the meaning of every pressure limit.
2. Before approach, observe a rolling, multi-second unloaded stability window.
   Continue asynchronous foreground/heater service during a bounded minutes-
   long wait, display actionable relaxation/wait status, and resume when the
   observed window is sufficiently stable. Do not fit a guessed exponential
   or re-zero contact force away. Recheck after thermal changes and recovery.
3. Keep the hardware sample ring short. Own optional scan drift and finite
   per-point curve capture in the pressure measurement module. Scope capture
   explicitly, reject overflow/stale epochs and preserve actual position/time
   attribution. Do not inflate every stack-local averaging object.
4. Use two fresh post-settle conversions for point decisions, while checking
   every raw value, all attempts and conservative movement headroom separately.
5. Execute one guarded coarse approach and one settled monotone unloading
   curve. The beta approaches a minimum compression of 1024 digits (or a
   larger caller contact delta), within the unchanged 8000-relative /
   10000-absolute guards, headroom and travel. The old 10-digit trigger can
   stop less than one microstep into contact and cannot supply three loaded
   coordinates. This deliberate acquisition target supersedes the earlier
   passive study's no-additional-descent proposal; it is not a calibrated
   force or a guarantee at arbitrary stiffness/step calibration. Add at most
   one observation inside an admitted loaded withdrawal and one inside the
   existing clearance move. Corroborate the plateau and calculate A's mark.
6. Publish only after physical clearance has succeeded. Keep the fitted mark,
   actual executed Z and previous physical release coordinate distinct.
   Retire the superseded fine reapproach/release; rollback lives in Git.

The exact constants, resource costs and acceptance outcomes belong to the
implementation/evidence below; this initial checkpoint is not a pass claim.

## Alternative disposition

| Alternative | Disposition and reason |
|---|---|
| B with a free-branch slope | Keep mathematics/evidence in pinned history; not a shipping selector. Helps an affine spatial trend but needs more free spatial support and can fit unwanted slope. |
| Predict end of a multi-minute exponential | Not selected. The physical mechanism/time constants are unmeasured; require a recent stable window instead. |
| Full multi-minute raw ring | Not selected. Five minutes at 8 Hz would need roughly 2400 current samples; a rolling trend summary supplies the needed observation horizon with bounded SRAM. |
| Globally enlarge every PressureMeasurement | Not selected. Ordinary stack-local averages must stay small; scan-only objects own optional state. |
| Old coarse/fine/coarse decision alternatives together | Retire the replaced point path atomically after migrating behavioral tests; retain qualified predecessor and research archives. |
| Faster ADC or dynamic gain/zoom | Not selected for first beta. Rate-dependent code scale, analog headroom, rail detection and shared consumers need their own contract; no free offset-window feature exists in the ADS1100. |
| Temporal averaging without raw extrema protection | Rejected. Neither means nor fitted curves may hide relative overload or unsafe next-move headroom. |
| Individually center every repeated mesh | Diagnostic only; additionally retain a single frozen correction and between-scan offset change, without removing tilt. |

## Starting identities and work ownership

- Qualified predecessor: update/zscan bc7f925f, target f4e2f556, exact qualification
  retained in [the previous checkpoint](update-checkpoint.md).
- Completed second opinion: f2c70a173cc5186cf20e2c9fce387f1e788d15aa,
  [hinge report](hinge-fit-research.md), actual Research #36 at af0e514a.
- Refreshed integration target: 7c4f5c6064f1130f30f4ba297d42db8ba93c0558.
  Its 27 changes since f4 are nonoverlapping workflow/task/proof inputs with
  no Repetier source change. History-preserving synchronization is 647b722f.
- This scan worker prepares the beta on the existing research/candidate chain;
  Task0032/0039 remains the sole writer to ai-firmware-review. No direct target
  merge or flash is performed here.
- Root owns caller/UI integration, motion policy, commits and qualification.
  Delegated scopes are pressure arithmetic/history, ScanProbe/glue, and the
  ADC/motion review. Shared source files have one writer at a time.

Intermediate draft commits may defer CI while a coherent candidate is being
assembled. The final candidate requires the existing exact-head canonical,
native/CMake/pair and supplemental gates and actual artifact/resource review.
No global CI optimization is part of this scan task. Historical benchmark
generators dependent on retired source layouts must be archived or migrated;
retain their safety assertions and negative evidence rather than dead runtime.

## Current implementation state

The pressure-owned history and continuous-knot fit are implemented, together
with one coarse approach/withdrawal and full pre-publication clearance in both
callers. The old fine reapproach/release and their unused settings are removed.
Two independent host implementations agree on 376 mathematical controls,
including the selected 24-position capacity.
Focused point tests cover 21 scenarios and 96 landing/preload/stiffness cases;
current full caller tests cover 32 HBS and 28 ZOS scenarios, two 100-point actual ADC
reuse runs and 11 traverse geometry cases. These are local diagnostic results,
not four-image or physical qualification. See [caller evidence](beta-caller-tests.md).

The queued XY request now applies a scan-local 40 mm/s ceiling and 500 mm/s²
per-axis acceleration cap; ordinary callers retain the default-zero path.
4657 rational-bound cases cover the cap's conservative arithmetic. Direct Z
execution is unchanged. See [motion policy](beta-motion-policy.md).

The selected 24-position source has been replayed on the unchanged independent
mechanical/aperture model: 46 fixed cases, 1436 requested points, 696 published
points, 15 complete series and no accepted point without physical contact.
The largest accepted geometric error is 1.171875 µm in this synthetic corpus.
The owner-quiet amplitude-one control completes 100/100 points; stronger
noise/wave/late relaxation cases remain partly or completely refused. These
counts are a selected sensitivity set, not a reliability distribution. See
[current cooperative outcomes](beta-cooperative-callers.md) and the preserved
[original dynamic outcomes and raw data](beta-dynamic-results.md).

The first coherent candidate 446bfef8 failed the actual four-board Flash budget; its canonical cadence fixture and checkout-cleanliness problems are separately repaired. Supplemental checks and the hosted 46-case dynamic record passed, but do not qualify that firmware. See [the exact failure and retained artifacts](beta-first-build-failure.md). The [shared regression and acceleration-projection repair](beta-resource-sharing.md) is included in the tested candidate. The synchronous fit has since been replaced by [cooperative advances](beta-fit-service.md), with unchanged same-tuple arithmetic and [explicit dynamic differences](beta-cooperative-callers.md). Canonical #1845 and Native #281 now confirm all four recovery-image resource failures; the small scan-presentation reduction leaves RF2000v2 needing at least 6554 B more Flash. The [exact hosted result and artifacts](evidence/beta-fc5517e0-ci.json) are retained. Final four-image service/stack qualification remains open. No Beta AVR or hardware acceptance is claimed.

The [controlled capacity diagnosis](beta-capacity-decision.md) increased the
trace from 16 to 24 positions, adding 32 bytes. The softer SLS endpoint needs
21–22 positions; all 43 unaffected complete rows remained identical. No force,
travel, noise or fit threshold changed. The [compatibility review](beta-compatibility-review.md)
retains existing motion/extrusion admission and durable drift diagnostics.
