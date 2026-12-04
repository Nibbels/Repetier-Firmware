# Beta full-caller test migration — local handover

2026-12-03. Worker `/root/beta_adc_review`; integration and qualification owned
by root. Source directory `/workspace/scratch/d2a8ead8d188/zscan` is a local
source snapshot, not an independently qualified firmware commit. No production
source, GitHub, CI configuration, or hardware was changed by this worker.

## Files ready for integration

- `tests/heat-bed-scan.py`, `tests/heat-bed-scan.cpp`
- `tests/z-offset-scan.py`, `tests/z-offset-scan.cpp`
- `tests/scan-point-reuse.cpp`
- `tests/scan-strain-gauge.h`
- `tests/scan-traverse-plant.h` (root-authorized one-parameter type change:
  continuous geometry oracle receives a double Z instead of truncating it).

The Python entry points extract and compile the actual current caller, probe,
mesh and storage implementation. Removed source-mutating microbenchmarks
compared the retired fine approach/release path, old idle batches and scheduling
variants. Their immutable archive URLs are embedded in both entry points:

- https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/tests/heat-bed-scan.py
- https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/tests/z-offset-scan.py

No alternate production code is compiled to preserve those old experiments.
New `pressure-analysis.py` and `scan-beta-probe.py` are **not nested** inside the
ZOS entry point: root confirmed the canonical host runner auto-discovers every
`tests/*.py`, so nesting would execute them twice. Both passed during this
migration before that redundant nesting was removed. The old wave/late-release
evidence files and research generators were not edited by this worker.

## Active behavior contracts

The elastic plant now decreases digits under upward nozzle compression.
Successful `measurePoint()` must finish its actual full positive clearance
and final fresh window before publishing a fitted mark. HBS checks every
newly published raw cell against actual motor Z, full configured clearance and
post-settle acquisition time. ZOS checks the same before mesh extents/correction
are published. A fitted root never replaces the simulated motor coordinate.
The real-ADC reuse fixture asserts subsequent `retreat()` is motion-free.

Existing admission/cancel/terminal stop, finite retries, raw absolute/relative
limits, deferred-cell recovery, XY refusal/truncation, EEPROM behavior,
thermal offsets, no incomplete mesh publication, fresh-conversion boundaries,
20/21-ms handoff, expired data, sensor failure and uint32 clock rollover
assertions remain active. New XY stubs require the actual per-request
500 mm/s² acceleration limit and a positive feed no greater than 40 mm/s.
Mock homing now resets XY motor and planner coordinates; the previous fixture
only counted homing and caused false failures after genuine bounded recovery.

Added full-caller cases in both HBS and ZOS:

1. Synthetic 300-second relaxation from -130 to +590 digits:
   `b(t) = -130 + 720 (2u - u²)`, `u = min(t / 300 s, 1)`.
   Initial slope 4.8 digits/s; no approach during the fast-changing interval;
   status reports waiting and then resumes automatically.
2. Sustained 4 digits/s drift, bounded by the ten-minute preflight timeout.
3. Cancel after 20 seconds of drift: no approach or result publication.
4. A 150-ms raw 10000-digit spike during preflight: raw overload terminates
   before a trend/mean can grant motion.
5. A raw -10000-digit fault at the completed clearance endpoint: no cell or
   mesh correction is published, and no subsequent XY is enqueued.

Successful HBS scans count one preflight episode for ordinary grids, two for
PLA/ABS including the changed nozzle temperature. Thus the long trend gate
cannot accidentally move into every ordinary grid point. ZOS counts one
initial preflight in its normal cases.

The real-ADC reuse fixture additionally injects four seconds of noise only at
the final clearance window. It proves the previous accepted mark remains
unchanged, the failed window adds no second lift, a finite retry is requested,
and one bounded recovery produces a cleared accepted result.

## Traverse geometry and numerical limits

The successful traverse cases use the RFx000 nominal 1280 Z steps/mm with
128/256-step lifts (exactly 100/200 µm), a 5-step small withdrawal, and the same
flat/rising/falling/saddle/hidden-ridge physical surfaces as before. The
geometry oracle retains 10-µm coordinate units and now accepts fractional
positions. Its explicit synthetic elastic slope is 100000 digits/mm, below
the production approach-budget bound; this is not a measured machine value.
Fitted integer motor marks introduce at most half a step (0.390625 µm) of
rounding in the ideal mesh oracle. Traversal clearance may include up to one
small withdrawal increment of overshoot beyond the ideal free location.

The main small caller fixture remains 100 Z steps/mm, with a fractional root
at -122.5 steps rounding to -123, so fitted and actual free coordinates are
explicitly distinct. A separate `coarse-z-refused` control retains the old
100-step/mm integer-root case with fewer than three loaded motor coordinates;
it must reject after bounded recovery, without publishing any cell. No fit
support requirement or raw-force guard was relaxed to make it pass.

The hidden 300-µm ridge remains deliberately invisible at sampled nodes. Both
lifts traverse that counterfactual ridge, and the final ideal interpolation
error remains about 299.69 µm including motor rounding. Those are retained
**negative controls**, not evidence that the hardware can safely traverse an
unseen obstruction. Rising/falling 180-µm edges with 100-µm lift and the saddle
with insufficient clearance are stopped by the independent path oracle.

## Final diagnostic commands and observed results

Run from `/workspace/scratch/d2a8ead8d188/zscan`:

| Command | Result |
| --- | --- |
| `python3 tests/heat-bed-scan.py` | PASS, 33 complete caller scenarios plus the 11 traverse controls in normal canonical discovery |
| `python3 tests/heat-bed-scan.py --traverse` | PASS, 11 geometry/partial-lift scenarios |
| `python3 tests/z-offset-scan.py` | PASS, 28 caller scenarios plus two 100-point actual ADC/probe runs and focused recovery/freshness checks |

All use C++11 `-O2 -Wall -Wextra -Werror`. Observed deterministic simulator
values in the final run:

| Metric | HBS | ZOS |
| --- | ---: | ---: |
| First approach after the relaxation starts | 281510 ms | 277170 ms |
| Sustained drift terminated | 603050 ms | 600080 ms |
| Cancelled while drifting | 20020 ms | 20020 ms |
| Raw preflight spike terminated | 5210 ms | 5210 ms |

Each real-ADC 100-point run: three baseline-recovery points, 1148 Z moves,
3809 conversions, 635796 ms simulated elapsed time. It covers both signs of
idle zero (-4500 through +4410), two slopes (65536 and 131072 digits/mm),
125/154/190-ms conversion duration, and real acquisition age/rollover handling.
Those times are software-fixture observations, not measured print-machine
scan speed. Caller motors and heaters are deterministic mocks; motion takes
no modeled time and neither mechanical ringing, backlash, thermal distortion,
residual polymer nor the ADC's analog aperture is identified from hardware.

The 1280-step/mm traverse examples preserve full scan/recovery coverage:
flat 100-µm lift minimum modeled clearance 100.31 µm; flat 200-µm lift 201.09 µm;
200-µm lift over rising/falling 180-µm edges reaches 20.00 µm minimum clearance;
saddle 200-µm lift reaches 100.00 µm. A partial failed lift admits neither a
subsequent XY command nor a mesh save.

## File hashes at caller integration

```text
5ce8d4d51fa0978c396e987a9a839f5103991e106a994a2204ae61fe5b2885c2    4190  tests/heat-bed-scan.py
cc0118cccb04b7a2f9eca4d322579f76f3296d00169c4746c0918dba482ae279   34414  tests/heat-bed-scan.cpp
7f6ab831704b2c8a893b508e4a3eeec7879582329b4be14aef3296ce3484d9cd    5141  tests/z-offset-scan.py
898726c99e5b21ae9a43aeb31f4b6751916688f5fd12c421f1668fd70a666aa5   26539  tests/z-offset-scan.cpp
4e7fa379a263e5ca363c7e10f950fea98bb3e6c94291e9300b984966ada6177a   18453  tests/scan-point-reuse.cpp
d182ab430fd5d4402220bbee2c351206c8ec2e8c2b445a43ad8902a17f883425    4245  tests/scan-strain-gauge.h
63383fb5ceb7953aa117273f10a536a6ffd8a1ff11edbcf47e95fe8b97e50bec    1870  tests/scan-traverse-plant.h
```
