# First empirical load and thermal observations

## Evidence status

These are owner-reported observations from 2026-12-03, using an installed
`community_development` firmware without homing. They are the first physical
load/readout observations in this scan research, not time-stamped ADC/motion
traces. The exact flashed revision, board, ADC settings, display processing,
explicit zeroing history and measurement uncertainties were not reported.
The current `update/zscan` candidate has not been flashed. Its software tests
remain separate from observations made with the installed community firmware.

The [structured record](../../research/scan-empirical-load-observations.json)
preserves the reported readings, sequence, setup clarifications, assumptions
and derived arithmetic. No plant, filter, protection or firmware parameter is
changed from these observations.

## Reported sequence

| Observation | Reported condition | Readout |
|---|---|---:|
| A, unloaded | Filament clamped; prior to the described heating sequence | -130 digits |
| A, added load | 1000 g hung at the hotend/DMS, filament still clamped | 1309 digits |
| Heating | Approximately 20 to 180 deg C, filament inserted | From -130, rising approximately 3-5 digits/s; rise continued after reaching 180 deg C |
| Later plateau | After the owner reported relaxing the filament; approximately 5 cm had emerged from the nozzle during the sequence | Approximately 490 digits, roughly +/-1 on a seconds timescale, rare further drift of a digit |
| B, unloaded | Filament removed; tensioner operated to keep the bearing arm from pressing on this hotend | 668 digits |
| B, added load | Same reported 1000-g load, no filament; approximately the same tensioner actuation | 2365 digits |

The temperature of A was not separately measured; it precedes the reported
heating from approximately 20 deg C. B follows heating to 180 deg C, but neither
its exact temperature nor the temperature of the DMS or supporting structure
was recorded. The interval lengths and the exact time of each mechanical
intervention are unknown. The readings 490 and 668 are different states, not
interchangeable unloaded references for B. A post-removal return reading for
the 1000-g load was not reported.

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
Both remain hypotheses. A short piece clamped only between gear and bearing
was suggested as an alternative way to maintain arm position; no measurement
with that arrangement was reported. Such a future comparison would have to
distinguish maintaining arm position from opening a new axial filament load
path. This document records the suggestion, not an instruction or performed
experiment.

## Conditional force scale

Use the conventional standard gravity 9.80665 m/s^2 for arithmetic, not an
assertion about local gravity or a certified mass. The nominal force increment
from 1.000 kg is 9.80665 N. Subtract each pair's own unloaded reading:

| Derived quantity | A: filament clamped | B: no filament, arm held away |
|---|---:|---:|
| Increment | 1439 digits | 1697 digits |
| Digits per gram of added mass | 1.439 | 1.697 |
| Effective digits/N | 146.737163 | 173.045841 |
| N/digit | 0.006814906 | 0.005778816 |
| Gram-force equivalent per digit | 0.694927 | 0.589275 |
| Nominal equivalent of 100 digits | 0.681491 N | 0.577882 N |

B's observed increment is 17.9291% larger than A's. These are two one-step
secants of different tested configurations. They are neither an uncertainty
interval for one universal gain nor proof that filament removal changes the
intrinsic DMS sensitivity by that amount. Temperature, preload, arm condition,
nonlinearity and load sharing are not independently controlled between A and B.
In a linear unchanging load path, a constant preload cancels in a within-pair
difference; a different increment then requires some other changing component
or departure from those assumptions.

For a rough force estimate in the B configuration, the proposed interpretation
is |loaded digits - current unloaded digits| / 173.045841 N. It additionally
assumes a comparable readout chain, no changing parasitic load and transfer of
the measured hanging-load sensitivity to nozzle-against-bed compression.
Compression polarity, directional symmetry and local linearity near contact
have not been measured. The hanging load increases the readout; do not silently
invert or assert the compression sign. Mechanical stress or contact pressure
also requires the relevant cross-section/contact area. No digit-to-voltage
conversion is identified by the hanging mass.

The synthetic plant's force remains in digit equivalents. A conditional Newton
annotation does not make its stiffness, actual peak force, load path or timing
empirically qualified, and is not a new permitted-force limit.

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
