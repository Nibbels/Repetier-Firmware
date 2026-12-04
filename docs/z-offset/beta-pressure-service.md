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

Idle extrema have no measurement meaning and start at zero; `begin()` sets the
required empty-window sentinels before any sample is accepted. The only
production reads of the all-attempt extrema are in the Stable branch of
`ScanPressure::measure`. The capture status is also zero-initializable:
Incomplete=0, Ready=1, Invalid=2, Overflow=3, NoKink=4, Unsupported=5,
Unstable=6, OutOfRange=7, Pending=8. These are internal diagnostics, not a wire protocol.
The [first beta source](https://github.com/Nibbels/Repetier-Firmware/blob/446bfef860de902b18edaa2c6b241c5e273eb63f/Repetier/PressureMeasurement.h)
used Ready=0 and Incomplete=1; do not reinterpret its recorded status numbers
with the new mapping. Numerical tests exchange named statuses and separately
assert this explicit internal mapping. Zero initialization is intended to move
the static scan object from `.data` to `.bss`, saving initializer Flash rather
than SRAM; the complete AVR link must confirm the actual saving.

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

`beginFit(epoch)` seals the completed trace; `advanceFit(epoch, Fit&)` returns
a status after one bounded phase and, on Ready, an integer nearest-step mark,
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

One shared two-pass centered regression now serves the affine competitor,
loaded suffixes and fixed-knot hinges. One shared direct-residual loop serves
the constant, affine and candidate losses. The free-side raw sum is maintained
once as a prefix; each difference and every partial sum have magnitude at most
24 * 65535, so these integer-valued float sums are exact before normalization.
The implementation never obtains a small variance by subtracting large raw
second moments. Trace admission, regressions, residuals, candidate comparison,
coordinate conversion and drift processing have explicit shared call boundaries
to prevent the large caller bodies from accumulating copied implementations.
The old separate regression bodies are removed, not retained as selectable paths.

Coordinates are relative to the final free position. Signal values are
centered there and scaled; SSE uses actual residuals rather than subtracting
large moment products. The signal scale is in [1, 65535], so its once-computed
reciprocal is positive and finite. Inner point loops multiply by this reciprocal
instead of repeating software division; final coefficients and SSE still use
the original scale. Arithmetic uses float explicitly, including on the
host, to match the AVR's float-sized double. The function has no heap allocation
or local point arrays. The finite full search is O(24²), split into at most 43 foreground advances
outside interrupt masking. Each advance performs setup, one candidate or the
final admission. The [measured synchronous interval and cooperative repair](beta-fit-service.md)
retain exact-image diagnostics; actual final four-image stack/runtime/service
qualification remains required. Pending calls leave the caller output unchanged.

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
- 376 numeric cases, including large coordinate/signal offsets, quantization,
  irregular spacing, noise and exact boundary knots: 364 identified and twelve
  constant/affine cases rejected, matching the independent reference decisions.
  The set includes 185 cases with 20 through 24 observations and 51 further
  cases with tightly clustered loaded coordinates near the signed-16 limits,
  the full coordinate range, and null competitors. Largest coordinate
  difference: 0.006211511532455916 step; largest SSE difference:
  0.002007421741902604 digit squared. Replaying the previous separate regression
  bodies on the identical 376 cases gave the same decisions and maximum
  deviations. The earlier, narrower 325-case set had maximum coordinate
  difference 0.0009635565729695372 step; this is a change in tested domain,
  not evidence that the shared kernel worsened that earlier result.

The Python test suppresses bytecode writing locally. A clean copied minimal
source layout remains unchanged after execution, including no `__pycache__`;
the numerical oracle import must not dirty a canonical captured checkout.

Host object sizes are window 40 bytes, Drift 104 bytes and ProbeTrace 156 bytes.
The cooperative work record adds 43 bytes on AVR; a separate fitting flag adds
one byte in ScanPressure. Capture mutation after sealing is rejected, and
reset/new capture invalidates old epochs.
These are not AVR layout/stack measurements. This file records local diagnostics
only; the root worker owns hosted CI, integration and final evidence.

No numerical test, plateau policy or fitted mark by itself proves physical
contact or hardware accuracy. Retained force-free counterexamples and the
single frozen-offset full-caller comparison remain required evidence.

## Foreground service and execution bounds

The actual foreground call path is
`Commands::checkForPeriodicalActions -> handleScanWorkTasks -> dispatchScanWork
-> tickHeatBedScan/tickZOffsetScan -> ScanProbe::measurePoint
-> ScanProbe::finishFit -> ScanPressure::fitTrace -> ProbeTrace::advanceFit`.
The full configured clearance and its final observation complete before
`finishClearance` seals the trace and enters the distinct Fit phase. A fit neither moves an axis nor changes the actual Z coordinate.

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

The fitter now returns to the ordinary foreground dispatcher after each
bounded advance, with interrupts enabled and no internal periodic callback.
The total arithmetic work remains bounded as follows for n accepted points
(5 through 24); this table does not describe one uninterrupted interval:

| Source work | Upper bound | At n = 24 |
| --- | ---: | ---: |
| Interior candidate models | n - 4 | 20 |
| Refitted boundary models | n - 3 | 21 |
| Point-loop visits and free-prefix reads, including loss/support | 6n + (n-4)(2n+2) + 1 + 3n(n-3) | 2657 |
| Normalization multiplications | 3n+1 + (n-4)(3n+5)/2 + (n-3)(2n+1) | 1872 |
| Float division evaluations, including the reciprocal | 1 + 3(2n-6) + 2(n-4) | 167 |

These are conservative source-expression counts assuming every eligible
candidate reaches its loss calculation, not processor-cycle measurements.
The common regression kernel recalculates both means for fixed-boundary models,
so its 167-division bound is slightly higher than the preceding specialized
bodies' 146, while their 2842 point visits and 2290 normalization multiplications
are reduced. The actual call/softfloat cost must be measured; source sharing
does not itself establish a speed gain. No normalization divides inside a point
loop. There are no variable-sized arrays, recursion or allocation in this fit.

Historical synchronous implementation: compiling `tests/pressure-analysis.cpp` locally with g++ 14.2.0, `-O2` and
`-fstack-usage` reported static frames of 224 bytes for `ProbeTrace::fit`,
96 for `regression` and 64 for `loss` after sharing the kernels. The preceding
fully inlined host fit had a 56-byte frame; outlining introduces native-host
call spills. These are host diagnostics only, not an AVR saving or regression
claim. The AVR already calls software float helpers and may spill, inline or
clone differently. Its nested helper frames must also be counted. Add
the actual scan caller chain and admitted interrupt nesting when assessing SRAM
reserve. Neither this host frame nor host elapsed time proves an AVR service
gap or stack bound. Heater lease/progress deadlines and their qualification are
owned by [heater safety](../heater-safety.md). The nominal lease/progress windows
are 200 ms; a fit must leave room for the surrounding foreground work and
interrupt demand, so merely being shorter than 200 ms is not sufficient. If the
actual complete interval cannot be admitted, split fit work cooperatively with
explicit analysis state. Do not insert reentrant periodic callbacks into the
middle of a fit or move the arithmetic into an ISR.

### Linked diagnostic and final-image obligations

The existing repository tools can support this measurement without changing
the global CI workflow. `tools/avr-motion-diagnostics/linked_motion.py` loads a
canonical build archive's symbols, disassembly and HEX, interprets linked AVR
instructions, and records cycle count and minimum stack pointer. The existing
`tools/task0032/ecmp_float_linked.py` demonstrates execution of the actual linked
float conversion/division/multiplication helpers rather than host replacements.
The interpreter has no peripheral time model; unknown instructions or an
instruction-limit breach fail explicitly.

For each exact hashed four-board CI artifact, first locate and review the linked
begin/advance entries, clones/callers and argument/object layout. Then replay valid traces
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
belong in the joint service-gap/stack qualification. The [linked fit report](beta-fit-service.md) records 73 exact-source local
RF2000v2 cases before and after the cooperative repair. Their oversized
diagnostic images do not close final hosted four-image qualification.
