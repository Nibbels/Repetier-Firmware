# Cooperative beta fit: caller and dynamic checks

## Scope and source identity

These are local host diagnostics of the cooperative fit and the shared HBS/ZOS
helpers. They do not qualify an AVR image or a printer. The comparison baseline
is an unchanged source copy of `e5a27ade14a45f4289fc020970804571b5ea122e`,
rerun with the same compiler, plant, case list and existing dynamic CLI. The
candidate's production inputs were identified by these SHA256 values:

| Source | SHA256 |
| --- | --- |
| `Repetier/PressureMeasurement.h` | `797aae09bb7dbd13b68dd250444934976cfc268743a04b8f296064a5d6dcb2f5` |
| `Repetier/ScanProbe.cpp` | `ef95cfe863ccaef5f3107964ded45e2446da6391f966fc4981fdda692ebf3018` |
| `Repetier/ScanProbe.h` | `8ee32ffc4400ef2dd41d354ae3d7e8b7ef9b59014456c886f2a71a5356ca2c80` |

The dynamic manifest retains all other source/extracted-include hashes and
the compiler identification. Its stopped-fit status mapping now includes
`Pending = 8`. The diagnostic advances an unfinished stopped capture to a
terminal result in at most 43 slices; that recomputed status is not a claim
about the original cause of a production refusal.

## Caller results

| Existing actual-source fixture | Result |
| --- | --- |
| `tests/heat-bed-scan.py` | PASS: 33 scenarios and 11 traverse/partial-clearance cases |
| `tests/z-offset-scan.py` | PASS: 28 scenarios and two 100-point actual ADC/probe reuse runs |
| `tests/scan-probe-cadence.py` | PASS: 144 successful pairs; 108 faster and 36 equal in its model; no age-fault pair |
| `tests/scan-beta-dynamics.py` | PASS: all 46 declared cases and assertions |

Both reuse modes retain 100 points, three point retries and 1148 moves. Each
now records 3811 conversions and 634011 simulated milliseconds. These are
fixture observations, not measured firmware performance. The caller assertions
continue to cover complete physical clearance before cell/mesh publication,
fitted coordinates separate from executed Z, fault/cancel rejection, fresh
post-settle conversions, finite recovery and repeated use of the shared probe.

## Dynamic differences from e5

All 1436 requested points remain in the denominator, including uncompleted
suffixes after refusal. The results are sensitivity cases chosen deliberately,
not an estimate of success probability across printers.

| Quantity | e5 synchronous fit | Cooperative fit |
| --- | ---: | ---: |
| Accepted points / requested | 697 / 1436 | 696 / 1436 |
| Complete runs / cases | 15 / 46 | 15 / 46 |
| Accepted without physical contact in the independent plant | 0 | 0 |
| Largest accepted absolute geometry error | 1.171875 µm | 1.171875 µm |
| Accepted-error RMS | 0.4331457491 µm | 0.4332038396 µm |
| Owner quiet-range case | 100 / 100 | 100 / 100 |

Only two case prefixes change length: `wander-noise-3` accepts 14 then 9
points, while `wander-noise-4` accepts 6 then 10. Both still end in
`measure-failed`, with a retry request and no abort reason. Three common marks
change in the former case, one in the latter. In `owner-quiet-noise`, 52 of 100
marks change their nearest-step choice. Every accepted error in these three
cases remains either -0.390625 or +0.390625 µm. All other case statuses,
accepted counts and common integer marks are unchanged. Fault controls retain
their refusal behavior and no-contact controls publish no mark.

The plant and its absolute-time noise laws are unchanged. Cooperative fitting
adds foreground passes, and releasing synchronized ADC triggering at fit entry
also changes subsequent aperture timing. The host model advances one
millisecond per foreground pass but charges no AVR arithmetic cycles. Thus
the changed noisy samples/rounding and prefix lengths do not establish an
arithmetic discrepancy for identical tuples. Conversely, unchanged numerical
results for identical tuples would not establish identical dynamic behavior.
That numerical obligation belongs to the separate fit-oracle/interpreter
checks in [the fit service evidence](beta-fit-service.md).

For example, the 100-point elastic case at 65.536 digits/µm keeps 1223 moves
while modeled elapsed time changes from 561880.8 to 560012.8 ms and conversions
from 4126 to 4127. This apparent gain is not a measured AVR speedup: the model
does not charge the approximately 158 ms total linked fit computation at
capacity or the surrounding foreground/interrupt demand.

## Foreground service and publication review

The production ordering remains `Commands::checkForPeriodicalActions` ordinary
transport, thermal, gauge and feature work, then `handleScanWorkTasks`. While
the trace is fitting, `ScanPressure::service` returns true even though the
averaging measurement is idle. Therefore `dispatchScanWork` admits a caller
phase on each normal foreground pass without waiting for another scan timer
tick. The existing dispatch guard excludes nested scan dispatch during a
motion wait. The new distinct `Fit` phase avoids another final-clearance
sample, duplicate trace append or repeated clearance move.

Before each slice, service checks sensor faults and both raw force ceilings;
the idle measurement cannot alter the sealed trace. `measurePoint` checks
abort before advancing or publishing. Reset invalidates the epoch and returns
the probe to its baseline phase. Successful publication still requires a
Ready fit inside the observed release/free interval and previously completed
physical clearance. The caller's new interruption fixture separately covers
cancel, sensor fault, raw overload and reset after several fit yields.

The existing `latestForScan` bounded `Waiting` state is not a sensor fault:
it can represent a confirmed conversion inside its unchanged timeout after
the preceding snapshot has aged. Fit computation may continue in that state,
using the already validated, sealed clearance trace; it does not acquire a
new point sample or move Z. There is no additional Ready-sample-at-publication
requirement in this implementation. A newly observed fault still aborts
before publication. This preserves the distinction between validity of the
captured trace and availability of a subsequent conversion; it is not proof
that an unobserved hardware change cannot occur after capture.

## Retained local evidence

The [retained diagnostic archive](../../research/scan-beta-cooperative-results.zip)
contains `evidence/e5-dynamics`, `evidence/cooperative-dynamics`, the caller
logs and numerical comparison. The dynamic CLI verifies that its source
inputs remain unchanged throughout the run.

| Evidence | SHA256 |
| --- | --- |
| e5 `observations.jsonl` | `4a83a23a296c3139b6f3daf1b362e85a93104e5feb6d0e3561ef10851d70f4d0` |
| Candidate `manifest.json` | `0796ab745f991fbcbd7583160d710a5fa49d599d28b8ec968586f2a2e32252d0` |
| Candidate `observations.jsonl` | `ade5e74558b45a2b0c7e5b4b85ffbded527f778789d63586eaff24e625072e4e` |
| Candidate `summary.json` | `d8cb91da1ea6b1c9595291e7d4a2ec174ffcfc509af0005c66c52fb11bfbdd18` |

Exact final hosted builds, Flash/SRAM reserves, linked slice/whole-foreground
timing and stack remain separate gates. Hardware noise, compliance, thermal
drift, mechanical clearance and first-layer behavior still require authorized
hardware acceptance; these host results do not close them.

## Final presentation-only checkpoint and hosted reproduction

Source `024b48551965609ac01bc946588afcd9bad16589` replaces the numeric
thermal-soak countdown with a static hint and removes one redundant startup
line. The obsolete formatter-only scenario is removed, so current HBS coverage
is 32 scenarios plus 11 traverse cases. Both heated waits are now verified
through elapsed time (600000–600010 ms each), not status-message volume.

Canonical #1845 on tested merge `9dab26e8c8531e38b1acac39a26a30e1947760b1`
passes the host checks and reproduces all 46 retained dynamic observation rows
exactly. Its final AVR qualification still fails resources on all four boards.
See [the exact CI record](evidence/beta-fc5517e0-ci.json); host success is not a
passed firmware image.
