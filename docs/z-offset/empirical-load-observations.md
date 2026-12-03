# First empirical load and thermal observations

## Evidence status

These are owner-reported observations from 2026-12-03, using an installed
`community_development` firmware without homing. They are the first physical
load/readout observations in this scan research, not time-stamped ADC/motion
traces. The exact flashed revision, board, ADC settings, display processing,
explicit zeroing history and measurement uncertainties were not reported.
The current `update/zscan` candidate has not been flashed. Its software tests
remain separate from observations made with the installed community firmware.

The [initial structured A/B record](../../research/scan-empirical-load-observations.json)
preserves the first readings and sequence. The later
[structured C observation](evidence/empirical-load-observation-c.json) records
the third pair, force direction and subsequent spacer-geometry clarification without
rewriting that original record. This document combines all three observations,
their setup clarifications, assumptions and derived arithmetic. No plant,
filter, protection or firmware parameter is changed from these observations.

## Reported sequence

| Observation | Reported condition | Readout |
|---|---|---:|
| A, unloaded | Filament clamped; prior to the described heating sequence | -130 digits |
| A, added load | 1000 g hung at the hotend/DMS, filament still clamped | 1309 digits |
| Heating | Approximately 20 to 180 deg C, filament inserted | From -130, rising approximately 3-5 digits/s; rise continued after reaching 180 deg C |
| Later plateau | After the owner reported relaxing the filament; approximately 5 cm had emerged from the nozzle during the sequence | Approximately 490 digits, roughly +/-1 on a seconds timescale, rare further drift of a digit |
| B, unloaded | Filament removed; tensioner operated to keep the bearing arm from pressing on this hotend | 668 digits |
| B, added load | Same reported 1000-g load, no filament; approximately the same tensioner actuation | 2365 digits |
| C, unloaded | Reported exactly 180 deg C; short cut filament piece clamped only between gear and bearing, no hotend/DMS contact | 650 digits |
| C, added load | 1000 g reweighed and hung downward; same short spacer keeps the bearing arm clear of the hotend | 2339 digits |

The temperature of A was not separately measured; it precedes the reported
heating from approximately 20 deg C. B follows heating to 180 deg C, but neither
its exact temperature nor the temperature of the DMS or supporting structure
was recorded. The interval lengths and the exact time of each mechanical
intervention are unknown. The readings 490 and 668 are different states, not
interchangeable unloaded references for B. C explicitly reports a hotend
temperature of 180 deg C; it does not measure DMS or supporting-structure
temperature. A post-removal return reading for the 1000-g load was not reported
for any pair. The owner explicitly distinguishes the downward hanging force
from the upward force on the nozzle during nozzle-against-bed probing.

### Filament and bearing-arm topology

The owner describes a short distance between the drive gear/counterpressure
bearing and hotend inlet, intentionally preventing flexible filament from
escaping sideways. The arrangement is reported to be mechanically stable;
an earlier version had a larger distance.

With no filament, the bearing arm can swing farther toward the drive gear and
press lightly on the hotend. The owner therefore operated the tensioner during
B, and confirmed approximately equal actuation for the unloaded and loaded
readings. Record B as **no filament, bearing arm held away**, not simply an
unconstrained filament-removal experiment. Equal arm actuation improves the
comparability of the pair; no independently measured clearance or parasitic
force is available.

The owner suspects cold filament may have pushed or pulled on the hotend.
Both remain hypotheses for A and the heating sequence.

The subsequent owner clarification resolves C: the filament had been cut short
and clamped **only between the drive gear and counterpressure bearing**. It
kept the mechanism from closing far enough for the bearing arm to contact the
hotend. The owner explicitly reports no contact with the hotend or DMS assembly.
Thus C has a short filament spacer in the feeder, with no filament path into
the hotend; it is not a measurement with filament clamped in the hotend.

B and C both avoid the described direct filament/hotend and bearing-arm/hotend
contact paths, using different ways to maintain arm clearance. C replaces the
manual tensioner actuation described for B with the clamped spacer, making this
part of the setup better specified. This is owner-reported geometry, not an
independent measurement of every parasitic force or of repeatability.

## Load history and persistent zero changes

The owner additionally states conditionally that bending the DMS assembly to
readings "over 12000 digits or more" would permanently change its unloaded
reading. The [structured load-history note](evidence/empirical-load-history-note.json)
preserves this as an owner-described mechanism, not a new measured
load/unload trial. The reference zero, bending direction, actual force,
deflection, residual shift and observation duration were not specified.
Nothing in this statement establishes that such an event occurred between
A, B and C or explains their differences.

The approximately 12000-digit figure is not a measured yield, damage or safe
operating limit. Whether it denotes an absolute display value or a deviation
from a contemporaneous unloaded value is unspecified. Do not extrapolate the
1000-g secant into a validated damaging force or infer that lower readings
are necessarily elastic or safe.

The unloaded readout, force/readout sensitivity and geometric reference must
remain distinct. Schematically, an effective readout can be written as
`D = b(history, temperature, time) + G(history, temperature) * F_transmitted`.
The physical zero-force surface or nozzle position is a separate quantity.
A changed unloaded signal does not identify a purely electronic offset:
mechanical seating, displacement or plastic deformation are possible
contributors. Hysteresis describes load-history dependence and is not by
itself proof of permanent plastic deformation; no mechanism is identified
by the present conditional statement.

Subtracting a newly acquired unloaded value changes the signal reference.
It does not reverse mechanical changes or establish unchanged sensitivity,
geometry or load capacity. The force factor measured in C therefore remains
conditional on a comparable mechanical state. For general technical context,
[Interface's overload explanation](https://www.interfaceforce.com/understanding-and-preventing-load-cell-overload/)
describes permanent deformation under overload and explains that electrical
re-zeroing does not restore affected performance. Those manufacturer statements
supply no RFx000-specific digit limit.

The existing unilateral SLS relaxation model does not identify a permanent-set
law, yield threshold or post-event gain. Its reversible internal memory must
not be presented as a calibrated representation of irreversible bending.
An analog offset change that stays within a declared nuisance envelope can
still be covered by that numerical assumption; a change in geometry or
sensitivity is a separate issue. The conditional release-gap proof retains
its fixed model/geometry premises. No new damage law, threshold, recovery
authorization or firmware behavior is selected from this note.

## Readout source comparison

A read-only comparison pins the current community branch to
`49a60a97eefb5dbd5b5eeea4344f090979c2d070` and the scan candidate to
`ecfe8b340270037de1436e60378869a835fb8dc2`. This identifies the inspected source,
not the owner's installed binary. The standard LCD DMS field and first host
`F:` value in both sources are signed ADC counts after an optional additive
zero offset, with no global scale factor or sign inversion. A constant offset
cancels in a load-pair difference. No homing alone does not establish zero
offset: the community has other zeroing paths, including its legacy filament
macros. The separate digit-compensation filter is not this standard display
value. The exact field used by the owner remains unreported.

Both configure DR=11/PGA=00: 16-bit, nominal 8 samples/s, gain 1. The community's
`0x8C` is continuous conversion despite its old comment describing single mode;
the candidate uses `0x1C` and triggers with `0x9C`, true single conversions.
The [ADS1100 configuration register](https://www.ti.com/lit/ds/symlink/ads1100.pdf)
defines these bits. Matching digit scale does not establish matching sample
timing or independent new conversions on repeated display reads.

Sources: [community acquisition and correction](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF.cpp),
[community display](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/ui.cpp),
[candidate acquisition/correction](https://github.com/Nibbels/Repetier-Firmware/blob/ecfe8b340270037de1436e60378869a835fb8dc2/Repetier/StrainGauge.cpp)
and [candidate display](https://github.com/Nibbels/Repetier-Firmware/blob/ecfe8b340270037de1436e60378869a835fb8dc2/Repetier/UiFormatting.cpp).

## Conditional force scale

Use the conventional standard gravity 9.80665 m/s^2 for arithmetic, not an
assertion about local gravity or a certified mass. The nominal force increment
from 1.000 kg is 9.80665 N. Subtract each pair's own unloaded reading:

| Derived quantity | A: filament clamped | B: no filament, arm held away | C: 180 deg C, short feeder spacer without hotend contact |
|---|---:|---:|---:|
| Increment | 1439 digits | 1697 digits | 1689 digits |
| Digits per gram of added mass | 1.439 | 1.697 | 1.689 |
| Effective digits/N | 146.737163 | 173.045841 | 172.230068 |
| N/digit | 0.006814906 | 0.005778816 | 0.005806187 |
| Gram-force equivalent per digit | 0.694927 | 0.589275 | 0.592066 |
| Nominal equivalent of 100 digits | 0.681491 N | 0.577882 N | 0.580619 N |

B's observed increment is 17.9291% larger than A's; C is 17.3732% larger than
A and 0.4714% smaller than B. These are three one-step secants of different
tested configurations. They are neither an uncertainty
interval for one universal gain nor proof that filament removal changes the
intrinsic DMS sensitivity by that amount. Temperature, preload, arm condition,
nonlinearity and load sharing are not independently controlled between A and B.
In a linear unchanging load path, a constant preload cancels in a within-pair
difference; a different increment then requires some other changing component
or departure from those assumptions.

C is close to B with the described direct filament-to-hotend connection absent
in both warm observations. This supports a similar effective hanging-load scale
for these two arrangements. It does not show that filament clamped into the
hotend has no effect: C did not test that condition. The earlier provisional
inference based on reintroduced filament is withdrawn after the owner's setup
clarification. A still differs in both thermal and filament/mechanical state;
cold mechanical constraint, evolving temperature, preload, load sharing and
readout changes remain possible contributors, without an identified cause.
Agreement of the two warm increments within approximately 0.47% is not a
statistical uncertainty bound, repeated-cycle hysteresis measurement or proof
of equal tension/compression sensitivity. No arithmetic mean is selected as a
new calibration constant.

For a rough hanging-force estimate in the warm configurations, approximately
173 digits/N corresponds to 0.58 N per 100 digits. If the opposite direction
has the same effective sensitivity and force transmission, upward nozzle force
would conditionally satisfy `F_up = (current_unloaded_digits - pressed_digits)
/ G`, with G approximately 173 digits/N. This formula predicts a falling
readout under upward force; the owner has confirmed the geometry, not yet
reported an upward-force readout. A comparable readout chain, unchanged
parasitic loads and directional symmetry remain assumptions. Local linearity
near first contact has not been measured. Mechanical stress or contact pressure
also requires the relevant cross-section/contact area. No digit-to-voltage
conversion is identified by the hanging mass.

The synthetic plant's force remains in digit equivalents. A conditional Newton
annotation does not make its stiffness, actual peak force, load path or timing
empirically qualified, and is not a new permitted-force limit.

For the purely elastic 65.536-digits/um example, conditionally applying B's
force scale gives 0.378720456 N/um, or 378.720456 N/mm. Its predicted effective
penetration at 9.80665 N is 25.894165 um. This is a prediction of the complete
assumed probe/contact compliance, not a measured hotend displacement. A hanging
hotend alone does not load the bed/support contribution to nozzle-against-bed
compliance. In the general SLS model, total overlap also contains the internal
state: `c = F/K + alpha*q` in contact; division by instantaneous K gives the
elastic contribution relative to the instantaneous zero-force surface. No
static load point identifies either total compliance or the SLS state.

## What this adds to the model

A useful separation is the electronic/readout offset, the transmitted mechanical
load, and its conversion gain. Schematically, the readout is the quantized
acquisition average of offset plus gain times transmitted load, plus nuisance.
The transmitted load can include the nozzle or hanging mass, filament forces,
arm contact and thermally generated constraint forces. These paths need not
transmit the same fraction of each applied load.

The thermal report gives a real reason to retain slow state and preload effects
in addition to short-term noise. Continuing change after the displayed hotend
temperature reaches 180 deg C does not distinguish delayed temperature change
of other parts, material relaxation, filament extrusion or electronic drift.
The reported 490-digit plateau with +/-1-digit fluctuations is one observed
window, not a global noise distribution or a bound on every operating state.

In particular, the estimated 3-5 digits/s happens to reach the 5-digits/s term
used in the synthetic witness envelope. This does **not** validate that envelope:
there are no timed samples or established extrema, and mechanical changes can
produce additional steps or load-dependent effects. Do not fit the assumed
noise/drift bound to these approximate descriptions.

The already retained constant +4/-4-digits/s full-caller cases are useful fixed
software challenges: all twelve stiffness/policy combinations store no cells
and end with `StepDeltaOutOfRange` after five retry homes. They have already
passed initial idle; these are not examples of an initial-idle rejection. This
preserves an observed model limitation at rates near the owner's description,
without asserting that constant drift reproduces the actual heating process
or that model elapsed time predicts hardware time.

A force/readout pair supplies no displacement. It cannot determine digits/um,
N/um, backlash, relaxation time, temperature-dependent geometry, or the height
at zero nozzle load. The [bounded late-release counterexample](contact-witness-research.md)
also shows why a historical contact witness alone cannot qualify the final
released height. The empirical observations and that counterexample strengthen
different parts of the model; neither substitutes for the other.

The next empirical records, if supplied by the owner, should retain their actual
setup and chronology. No new firmware is flashed and no additional hardware
action is prescribed by this record. Software stability and independently
bounded publication remain the immediate development work.

## Metrology references

- [BIPM, 3rd CGPM Declaration 2](https://www.bipm.org/en/committees/cg/cgpm/3-1901/resolution-2): conventional gravity used in the arithmetic above.
- [NIST, Calibration of Force Transducers](https://www.nist.gov/programs-projects/calibration-force-transducers): force-to-readout calibration belongs to a specified measurement chain and tension/compression loading. This is general context; the owner's observations are not a NIST calibration or a complete directional calibration.
