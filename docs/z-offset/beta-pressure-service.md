# Beta scan: bounded pressure analysis service

## Selected ownership

`StrainGauge` retains its existing eight-entry hardware history, ADC settings,
timestamps and sequence publication. It is not expanded into an entire-point
logger. `PressureMeasurement` retains fresh-window averaging and owns optional
nested `Drift` and `ProbeTrace` analysis types. `ScanPressure` instantiates these
scan-only objects and routes real acquisition windows; ordinary stack-local
`PressureMeasurement` instances do not contain the histories.

The probe owns motion phases and signed contact qualification. Independent
absolute/relative protection operates on every available raw reading before
averaging, including rejected windows. The service supplies `allMinimum()` and
`allMaximum()` over all accepted raw values since `begin()`, retaining extrema
from every discarded unstable attempt; ordinary `reset()` does not erase them.
Only the next fresh `begin()` starts a new extrema scope. The successful
`Window` contains its own min/max/mean, first conversion start, final read time
and final sequence; callers copy it after `Stable` and before reset/begin.

## Stationary unloaded drift eligibility

`Drift::begin(now)` starts a new evidence interval. `record(start, read, sequence,
digits)` admits fresh sequential observations. `state(now)` is one of
Collecting, Drifting, Stable or Invalid; `mean()` and
`slopeMilliDigitsPerSecond()` provide compact diagnostics.

Eight one-second bins store rounded/truncated integer means and actual minimum
and maximum raw values. The slope is least squares against the real bin midpoint
timestamps. A completed full history must cover at least 6500 ms between the
oldest and newest midpoint, have raw peak-to-peak range at most 8 digits, and
have slope magnitude at most 500 millidigits/s. Three consecutive eligible full
rolling windows produce Stable, typically about ten seconds after beginning
at the nominal eight conversions/s. This is a declared beta policy, not a
calibrated mechanical or geometric tolerance.

Every new raw value can immediately revoke stability on a range violation;
the monitor does not wait for the next bin boundary. Retaining bin extrema
prevents a periodic signal with equal endpoints or zero bin means from being
mistaken for a quiet plateau. A sample older than 750 ms makes `state(now)`
Collecting. Missing sequence numbers or an inter-read gap over 750 ms restart
the evidence span. Backward timestamps, changed data under an already-consumed
sequence, or backward/ambiguous sequence progression return Invalid.
An identical repeated cache snapshot adds no evidence. uint32 time and uint16
sequence wrap are supported by bounded modular differences.

This monitor neither extrapolates an exponential asymptote nor stores five
minutes of data. The caller can remain at unloaded clearance for minutes and
wait for a recent stable interval, with temperature/heater/abort services
running and its own finite overall wait limit. A reset is required after
thermal-state changes, motion/recovery or signal-reference changes as owned by
the caller. Per-point local zeroing remains separate.

## One bounded release trace

`ProbeTrace::begin(now)` returns an epoch. `append(epoch, actualZ, Window)`
records at most twenty-four distinct monotonically increasing machine Z positions
and their mean DMS codes. It validates signed-16 position range, nonoverlapping
chronological windows, advancing sequences, consistency of window extrema and
mean, a start after epoch creation, and at most 60000 ms total capture duration.
Capacity exhaustion fails explicitly. Nothing silently overwrites or decimates
an active point. A stale epoch cannot be used after reset/begin.

Each stored point is only two signed-16 values (Z and digits). Per-window time
and sequence are checked on admission, then the trace keeps the current
chronology boundary rather than duplicating timestamps at every spatial point.
The purpose is the bounded static curve fit, not a full telemetry recorder.

The twenty-four-point capacity replaces the initial sixteen-point allocation
with 32 additional bytes. The paired acquisition/dynamics replay found that a
slowly relaxing case needed 21 or 22 positions before completion; sixteen
overflowed while still loaded. This dimensioning changes neither force limits
nor the model or retry policy. Linked SRAM/stack margins remain required gates;
the synthetic case is not hardware force or stiffness calibration.

The selected model is

`digits = baseline - k * max(0, contactZ - actualZ)`, with positive k.

`fit(epoch, Fit&)` returns a status and, on Ready, an integer nearest-step mark,
unrounded mark, positive slope, fitted baseline, residual SSE, and strict loaded
and free support counts. It requires at least three strictly loaded and two
strictly free positions. A point exactly at the knot counts for neither side.
The caller also validates the separately observed three-position free plateau.
The estimated mark never replaces the actual executed Z position.

The fitter implements A only. For each eligible split it checks the independent
plateau/loaded-line intersection when interior, and refits at every interval
boundary. It rejects a no-kink/affine competitor and numerically tied distinct
minima. Thus it does not clamp an invalid intersection or return a fit merely
because a residual is finite. B and the old complete probing executor are not
retained as runtime alternatives.

Coordinates are relative to the final free position. Signal values are
centered there and scaled; SSE uses actual residuals rather than subtracting
large moment products. The signal scale is in [1, 65535], so its once-computed
reciprocal is positive and finite. Inner point loops multiply by this reciprocal
instead of repeating software division; final coefficients and SSE still use
the original scale. Arithmetic uses float explicitly, including on the
host, to match the AVR's float-sized double. The function has no heap allocation
or local point arrays. The finite full search is O(24²), synchronous and outside
interrupt masking; actual AVR stack/runtime/service-gap costs still require
the final-image qualification. A small stepped search is the targeted remedy
if that measurement finds an unacceptable foreground interval.

## Executed local diagnostics

`tests/pressure-analysis.py` compiles the actual header and C++ regression with
warnings as errors, then compares it to the retained independent Python A
estimator (whose own test uses dense fixed-knot QR).

- Raw extrema survive discarded averaging windows; the published Window refers
  only to the actual successful attempt.
- Constant/quantized plateaus, +/-3 and +/-5 digits/s drift, an owner-like
  exponential relaxation from -130 toward 650, raw oscillation hidden by bin
  averaging, immediate discontinuity revocation and reacquisition.
- Exact duplicate samples, stale time, gaps, backward chronology, uint32 clock
  wrap and uint16 sequence wrap.
- Signed compression, affine/flat/tensile rejection, stale epoch, repeated Z,
  duration/range errors and finite trace overflow.
- 325 numeric cases, including large coordinate/signal offsets, quantization,
  irregular spacing, noise and exact boundary knots: 322 identified and three
  affine cases rejected, matching the independent reference decisions. Largest
  coordinate difference: 0.0009635565729695372 step; largest SSE difference:
  0.0011928422100693226 digit squared after reciprocal reuse. Before that
  arithmetic change the original 140-case replay had the same decisions and
  largest coordinate difference, and largest SSE difference 0.0008309232100698338.
  The original 140-case comparison was extended by 185 cases with 20 through
  24 observations, including long loaded segments and minimum free support.

Host object sizes are window 40 bytes, Drift 104 bytes and ProbeTrace 112 bytes.
These are not AVR layout/stack measurements. This file records local diagnostics
only; the root worker owns hosted CI, integration and final evidence.

No numerical test, plateau policy or fitted mark by itself proves physical
contact or hardware accuracy. Retained force-free counterexamples and the
single frozen-offset full-caller comparison remain required evidence.

## Foreground service and execution bounds

The actual foreground call path is
`Commands::checkForPeriodicalActions -> handleScanWorkTasks -> dispatchScanWork
-> tickHeatBedScan/tickZOffsetScan -> ScanProbe::measurePoint
-> ScanProbe::finishClearance -> ScanPressure::fitTrace -> ProbeTrace::fit`.
The full configured clearance has executed before `finishClearance` fits or
publishes a mark. A fit neither moves an axis nor changes the actual Z coordinate.

`checkForPeriodicalActions` services due temperature control and UI work,
then the shared `StrainGauge`, then due print features before dispatching scan
work. `servicePrintFeatures -> handleStrainGaugeFeatures` independently reads
the shared DMS cache and calls `updateDigitCompensation` for due sense/pause/stop
consumers. The drift branch of `ScanPressure::service` returning false only
suppresses an extra immediate measurement-ready dispatch; the regular scan tick
still polls the nonblocking drift phase. Both full callers renew activity and
keepalive while waiting. The unchanged Z move executor pumps periodic actions,
with the scan dispatch guard preventing reentrant scan phases.

During point acquisition, absolute and point-local relative raw guards run
before `measurement.record`, so they also cover values rejected by the window's
settling/freshness admission and discarded unstable attempts. Window extrema
have the narrower documented scope of accepted values. During unloaded drift,
the independent absolute guard and shared consumer services remain active.

The fitter runs synchronously with interrupts enabled and no explicit periodic
pump inside it. That is a bounded foreground interval, not a zero-cost or
already-qualified interval. For n accepted points (5 through 24):

| Source work | Upper bound | At n = 24 |
| --- | ---: | ---: |
| Interior candidate models | n - 4 | 20 |
| Refitted boundary models | n - 3 | 21 |
| Point-loop visits including loss and support | 5n + (n-4)(5n+1)/2 + 3n(n-3) | 2842 |
| Normalization multiplications | 3n + (n-4)(5n+1)/2 + 2n(n-3) | 2290 |
| Float division evaluations, including the reciprocal | 4 + 5(n-4) + 2(n-3) | 146 |

These are conservative source-expression counts assuming every eligible
candidate reaches its loss calculation, not processor-cycle measurements.
Reciprocal reuse replaces up to 2290 normalization divisions with one division
and 2290 multiplications, lowering the total division bound from 2435 to 146.
There are no variable-sized arrays, recursion or allocation in this fit.

Compiling `tests/pressure-analysis.cpp` locally with g++ 14.2.0, `-O2` and
`-fstack-usage` reported a 56-byte static frame for `ProbeTrace::fit`. This is a
host diagnostic only. The AVR may spill more float temporaries, inline or clone
functions differently, and its software float helpers add nested frames. Add
the actual scan caller chain and admitted interrupt nesting when assessing SRAM
reserve. Neither this host frame nor host elapsed time proves an AVR service
gap or stack bound. Heater lease/progress deadlines and their qualification are
owned by [heater safety](../heater-safety.md).

### Follow-up on the exact CI image

The existing repository tools can support this measurement without changing
the global CI workflow. `tools/avr-motion-diagnostics/linked_motion.py` loads a
canonical build archive's symbols, disassembly and HEX, interprets linked AVR
instructions, and records cycle count and minimum stack pointer. The existing
`tools/task0032/ecmp_float_linked.py` demonstrates execution of the actual linked
float conversion/division/multiplication helpers rather than host replacements.
The interpreter has no peripheral time model; unknown instructions or an
instruction-limit breach fail explicitly.

For each exact hashed four-board CI artifact, first locate and review the linked
fit entry, clones/callers and argument/object layout. Then replay valid traces
of lengths 5 through 24, exact and near-boundary knots, and rejected/tied curves,
recording fit return/output, cycles, nested float-helper calls, and stack low
water. Reuse the independent A oracle for output checks. Do not silently guess
an entry ABI or replace missing/inlined code with a host implementation.

`tools/task0034/foreground-stack-depth.py` accepts that canonical archive and
hash (`--canonical`) and inventories linked frames and callsites.
`tools/task0034/contextual-stack-diagnostic.py` adds reviewed foreground guards;
its source anchors must agree with the actual candidate. These diagnostics are
useful inputs, not a global stack or timing proof. Finite fit replay yields
observed own cycles; IRQ demand and the surrounding foreground interval still
belong in the joint service-gap/stack qualification. No such linked fit replay
has been executed for this beta in the local diagnostic reported above.
