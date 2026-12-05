# Beta scan: ADC rate/gain review

Decision, 2026-12-03: retain the existing **ADS1100 single-shot, 8 SPS nominal,
PGA=1** for the first selected beta. The faster modes are real capabilities,
but no tested whole-scan advantage presently justifies changing the shared
digit domain, aperture and protection semantics at the same time as replacing
the contact estimator. This is a bounded first-beta choice, not a claim that
8 SPS is intrinsically optimal.

Read-only review. No production edit, new firmware build or hardware trial.
Scan source: qualified bc7f925f firmware, research evidence f2c70a17. Live
target inspected by root: 7c4f5c6064f1130f30f4ba297d42db8ba93c0558.

## Manufacturer facts

[TI ADS1100 datasheet SBAS239B](https://www.ti.com/lit/ds/symlink/ads1100.pdf),
pp. 3, 6-10:

| Nominal SPS | Specified SPS range | Resolution | Output code range |
|---:|---:|---:|---:|
| 8 | 6.5-11.5 | 16 bit | -32768...32767 |
| 16 | 13-23 | 15 bit | -16384...16383 |
| 32 | 26-46 | 14 bit | -8192...8191 |
| 128 | 104-184 | 12 bit | -2048...2047 |

Codes are right-justified and sign-extended. PGA choices are 1, 2, 4 and 8;
the differential range is +/-VDD/PGA. Individual input voltages must remain
inside their specified supply-related limits. Gain also changes input
impedance. The register exposes mode, rate, gain and busy/start; it provides
no programmable analog offset/window center. Software zeroing cannot prevent
analog clipping. The modulator clock is internal; no external clock input is
available.

Single-shot starts through ST/BSY, clears busy after completion and then powers
down. A start while busy does not restart conversion. Leaving continuous mode
finishes its current conversion. The output register retains its prior result
until a new conversion completes. TI describes single-cycle conversion and a
sinc1 filter; this does not certify external mechanical/electrical settling.

## Existing implementation and scale

`Repetier/StrainGauge.cpp` writes configuration 0x1c, and 0x9c for starts.
`setSampleRateHz()` only restricts trigger spacing to 1-8 Hz; it does not change
ADC DR bits. The first status check is 120 ms after the start write completes,
then polling uses 5 ms spacing and a 200 ms deadline. A separate data frame
after observing idle prevents a completion between data bytes and status from
being assigned as the new reading. These freshness rules should survive any
future rate change.

The ADC equation implies the following *derived* comparison with today's
8-SPS/PGA1 digit unit:

| Hypothetical mode | Multiply new raw code by | Quantization in old digits | Analog span in old digits, approximately |
|---|---:|---:|---:|
| 16 SPS, gain 1 | 2 | 2 | +/-32768 |
| 32 SPS, gain 1 | 4 | 4 | +/-32768 |
| 128 SPS, gain 1 | 16 | 16 | +/-32768 |
| 16 SPS, gain 2 | 1 | 1 | +/-16384 |
| 32 SPS, gain 4 | 1 | 1 | +/-8192 |
| 128 SPS, gain 8 | 2 | 2 | +/-4096 |

The ranges and nominal scale relation do not include offset/gain error or
the installed board's analog source impedance. The tempting 16-SPS/gain2 mode
preserves ideal digits per volt while trading away half of the headroom.
It is a real twofold nominal acquisition-rate option, not free extra bits.
The chip cannot select an arbitrary -1000...+1000 window around a previously
measured offset. Raising gain magnifies the whole differential input, including
its physical preload/bridge offset before firmware subtraction.

## Concrete existing protection incompatibility

The live target's `Repetier/Configuration.h` declares pressure pause limits
of +/-11000 and pressure stop limits of +/-12500 digits. `StrainGauge` accepts
zero offsets strictly between -5000 and +5000, and currently bypasses zero
subtraction near the 16-bit ADC rails (outside -27768...27767).

A blind global change to 16 SPS/PGA2 can clip at +16383. With an admitted
+4999 zero offset, the delivered corrected value would remain +11384 even as
physical force increased further. That cannot cross the configured +12500
stop threshold. The negative direction has the analogous problem. The old
rail-detection boundary is unreachable in this narrower raw domain. This is
an arithmetic counterexample, not a hardware test.

Scan's independent corrected +/-10000 backstop is smaller, but that does not
authorize changing the shared service globally: print pressure protection,
DigitFlow/Digit-Z, SenseOffset, Digit Homing, scan limits, display/host digits
and stored/user-adjustable thresholds share the unit. A scan-only PGA switch
would instead require a fully owned entry/exit/recovery protocol and explicit
mode identity for samples. No such dual-mode path is needed for this beta.

Faster gain-1 operation avoids the analog-headroom loss, but its values must
be normalized centrally before *all* consumers, including raw extrema and
discarded windows. Multiplication must be wide and rails detected in the
native code domain first. Converted integer range asymmetry and step size
must be explicit; e.g. 16-SPS gain1 positive saturation maps to 32766, not
32767. Existing ten-digit contact deltas and drift/noise tests would then be
tested against the coarser quantization, not unchanged synthetic digit input.

## Timing and noise interpretation

Derived nominal conversion times are 125, 62.5, 31.25 and 7.8125 ms. Taking
the specified minimum rates gives 153.846, 76.923, 38.462 and 9.615 ms before
I2C and foreground delays. The present hardcoded 120-ms first poll and 125-ms
start interval would erase most benefits if only the DR bits changed.

[TI's explanation of sinc filters](https://e2e.ti.com/blogs_/archives/b/precisionhub/posts/delta-sigma-adc-digital-filter-types-sinc-filters)
relates a first-order sinc to averaging over a conversion interval and
explains the settling/rejection tradeoff. A shorter interval changes temporal
averaging and frequency rejection. More output values therefore do not imply
the same noise per value or a square-root improvement in a later average.
Quantized constant inputs can repeat exactly; electrical/mechanical noise can
be correlated. No unmeasured high-rate noise distribution is selected here.

If rate/gain is reconsidered, change only from an observed idle converter,
configure/read back the intended mode, invalidate old pending measurements,
wait the required external settling, start a complete new conversion and
accept a separate result read only after its completion. Keep mode/epoch
boundaries explicit in any retained trace. The datasheet does not justify
treating a configuration write during a running conversion as a fresh sample.
Continuous operation would additionally need conservative aperture attribution
or whole-cycle discard after motion; changing it does not remove that work.

## Drift history and axis observation

The current raw ring has eight published samples plus one publication spare.
Each sample contains two uint32 timestamps, a uint16 sequence and an int16 raw
value: 12 payload bytes. At ideal 8 Hz the oldest-to-newest span is only
0.875 s, so 3-5 digits/s produces approximately 2.6-4.4 digits of change in
that span. This is a poor sole basis for proving a minutes-long relaxation
has ended. Five minutes of raw samples would need roughly 2400 entries or
28.8 kB of payload, unsuitable for this AVR.

Use a bounded, slower stability history or successive interval summaries
inside the responsible DMS/pressure component. A point-fit trace is another
bounded operation of that component: only admitted settled observations,
with session/epoch, executed Z and timestamps; reject overflow/missing coverage.
Do not silently expand the continuously written acquisition ring to minutes
of data or infer spatial support from duplicate readings at one coordinate.

The owner's observation that X moves the DMS/hotend directly while Y/Z move
the bed is credible machine-specific evidence. It supports separate motion
settling policy and a fresh unloaded trend check after X travel. It does not
establish zero transmitted frame vibration on Y/Z or absence of loading during
Z contact. Appropriate acceleration limits can reduce excitation; an actual
resonance, damping constant or optimal acceleration is not known here. Keep
the same-point short contact and existing position spreading. A local slope
can detect ongoing relaxation without fitting an exponential or predicting
when a five-minute drift must finish.

## Selected and excluded choices

- **Selected beta:** unchanged 8-SPS/PGA1 single-shot acquisition, bounded drift
  eligibility and settled withdrawal fit in the shared pressure responsibility.
  This preserves existing digit units and raw headroom while changing the
  estimator and its acquisition deliberately.
- **16 SPS/PGA1:** best modest future rate-only candidate. Deferred because
  central normalization, quantization-aware model/tests and full caller timing
  are needed to demonstrate benefit; no dormant production mode is added.
- **16 SPS/PGA2:** potentially useful same-scale mode, excluded from this beta
  by the demonstrated shared-protection clipping counterexample and added
  entry/exit ownership if limited to scans.
- **32/128 SPS:** excluded as first-beta defaults because coarser gain1 codes
  or smaller high-gain headroom consume contact/drift resolution or load margin.
- **Automatic range switching:** excluded because it adds sample-domain,
  calibration and recovery transitions before a measured need exists.
- **Arbitrary offset-window/overclock:** unavailable through this ADC interface.

Actual noise, installed analog filtering, mechanical response and qualified
maximum scan speed remain hardware acceptance work. This review supplies no
new physical force limit and changes none of the established guards.

## Additional motion audit: scan-local changes only

Source locations below refer to the inspected snapshot, before the beta edits.
The generic planner and Configuration.h were also read at live target
7c4f5c6064f1130f30f4ba297d42db8ba93c0558.

### Z probe increments are already a different profile from queued XY

`Motion.cpp:292-366`, `PrintLine::runScanMove()`, uses the common Timer1
executor and all existing admission/cancellation/position guards, but prepares
a **constant-rate** profile: zero acceleration/deceleration steps and equal
start/end/maximum rates (`Motion.cpp:349-352`).

RF1000.h:274-275 and RF2000.h:312-313 retain 100-us high plus 100-us low
nominal periods. The derived ceiling is 5000 steps/s, further limited by
the calibrated maximum Z feedrate. Configuration.h defaults Z microsteps to
16, and both board headers derive 80*microsteps/mm, hence nominal default
1280 steps/mm and 3.90625 mm/s at that pulse ceiling. EEPROM calibration can
change this; the implementation uses runtime steps/mm.

The ordinary configured Z travel acceleration is 100 mm/s^2, but it does
**not** shape these scan increments. There is no 10000-mm/s^2 scan-Z parameter
to reduce. Calling this constant-rate start a measured low-acceleration ramp
would be wrong. `StepExecutor.cpp:1079-1102` retains the guarded time-domain
path and final validation after its final pulse.

### XY scan repositioning uses normal queued ramps

`ScanProbe.cpp:412-439`, `Calibration::moveXY()/moveXYSteps()`, records the
physical starting positions, requires an empty queue, submits a relative
queued XY move with waitEnd/abortAtEndstops, waits for completion and checks
executed displacement against the published plan. Preserve all those checks.

The path is `Printer.cpp:398-420` -> `Motion.cpp:123-186` ->
`MotionPlanner.cpp:63-210`. The planner derives primary acceleration from
each calibrated axis at lines 162-184. The queue's isolated entry/exit speeds
are stationary (lines 189-193); no separate scan pulse executor is needed.
Existing HBS point traversal uses Y homing feedrate and column/revisit moves
use the relevant minimum axis homing feedrate; ZOS uses the same shared XY
wrapper. Configuration defaults are 80 mm/s X/Y homing and 1500 mm/s^2 X/Y
travel acceleration, with menu acceleration bounds 100...6000. These are
source defaults, not a readback of the owner's EEPROM.

A feedrate cap in the shared scan XY wrapper is a very small change and
preserves calibrated limits, but it does not cap the slope of the ramp.
It reduces speed and the energy to dissipate, not necessarily peak inertial
force. Do not describe that change as an acceleration limit.

### Smallest explicit policy if a true scan acceleration cap is selected

Use the existing queue/step executor. Thread a scan-positioning request
through the existing `queueRelativeMMCoordinates` / `prepareQueueMove` /
`prepareCheckedMove` preparation, defaulting ordinary callers to unchanged
behavior. Inside the planner's existing acceleration calculation, cap each
moving X/Y axis before the primary-axis projection and round the permitted
step acceleration downward. Keep lower calibrated axis limits. This owns
the constraint on the prepared move rather than temporarily rewriting global
Printer acceleration or invoking `updateDerivedParameter()` during a scan.

A moderate first engineering candidate is **40 mm/s XY path speed and
500 mm/s^2 per-axis XY acceleration**, both also limited by calibration.
It is a proposed beta policy, not a measured resonance optimum. In a simple
zero-endpoint trapezoid for an isolated 20-mm axis move, the default 80/1500
values give 0.3033 s; 40/500 gives 0.5800 s. This adds about 0.277 s per such
traverse while reducing acceleration by a factor of three and speed by two.
Actual planner quantization, service, endstop and settle time must be measured
through the caller; this arithmetic example is not a scan-time benchmark.

If the root chooses the wrapper-only feed cap for this beta to avoid a shared
planner API change, record that narrower scope honestly. The acceleration
cap is not delivered by that edit. Do not divide one move into foreground
microsegments to imitate a ramp: that creates a second motion policy and
repeated stop/start/settle work.

For Z, a slower requested constant rate could likewise be passed explicitly
to the existing `runScanMove` admission, but that is still not an acceleration
ramp and would increase contact dwell/clearance time. No particular reduction
is justified by the present observations. Retain the current guarded Z path
for the first beta unless the root implements and qualifies a genuine profile
through this same executor. Never globally lower axis calibration, alter pulse
timing macros or create another timer path to make the scan appear gentler.

Preserve `ScanRandom`/wear spreading exactly; it does not conflict with
scan-local preparation caps. Evaluate fresh unloaded trend only after the
repositioning and required settling complete. The owner's X/Y/Z observation
does not support removing the existing post-Z acquisition boundary.
