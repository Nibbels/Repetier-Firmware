# Task0043 — owner clarification: near-bed pressure gradient and M3912 reference

Research only, 2026-12-07. Source inspected at [f8f23109](https://github.com/Nibbels/Repetier-Firmware/commit/f8f23109386af886723e6fd465c7888d2adaeb26). Prior research PR #167 is merged. [Task0043](../../coordination/tasks/Task0043.md). No runtime change or new machine settings, no hardware experiment or qualification.

## Owner's physical model and process intent

The operator deliberately adjusts manual Z and the SenseOffset limit to produce a closed, well-adhering first layer with barely visible individual paths. The operating point is not free extrusion and not direct mechanical contact. Work in the rising part of the near-bed flow resistance curve: detectable material back pressure, but not excessive force or scraping. The hotend contributes internal extrusion resistance even in air; turning/spreading/displacing molten material contributes additional resistance at the surface before the strong near-contact throttling regime. Near-bed annular area can become smaller than the bore. That makes force a sensitive *conditional* observable of gap when actual flow, temperature, material, nozzle and baseline are comparable; not a unique gap sensor.

A plugged nozzle is a process fault, not a reason to keep raising Z: printing substantially above the intended first layer (owner's example +0.2 mm) may produce poor adhesion or spaghetti. Do not solve low force at the expense of bead closure. Preserve manual gap and user-selected force ceiling. Flex especially must avoid excessive force and filament buckling above the feed path; the owner describes a pressure-responsive prime below about 1000 digits as an example, not a universal limit or a newly qualified hard ceiling. The prime should still deliver substantial material, preferentially by moving more slowly so the volume per unit time falls, rather than starving the prime of material per unit distance. Existing pressure protection remains independent.

## Geometric and fluid-mechanical rationale

For bore diameter d, gap h, annular exit area at the bore radius is A_gap=pi*d*h and A_bore=pi*d^2/4. Ratio=4h/d; equal area at h=d/4 (100um for d=0.4mm; 62.5um for d=0.25mm; 150um for d=0.6mm). Nominal 0.35mm M3912 gives ratio 3.5 for a 0.4mm bore, versus 0.5 at 50um. Geometry alone is not a pressure law and equality is not a discontinuity or universal onset of back pressure. The radial path length, nozzle face diameter, actual wetting, adjacent material, moving substrate, temperature, viscosity and extrusion rate matter.

For a restrictive ideal Newtonian stationary radial slit, lubrication flow at fixed volumetric Q, viscosity mu, full gap h and fixed inner/outer radii r0,R gives delta_p=6*mu*Q/(pi*h^3)*ln(R/r0). This follows by integrating the plane-Poiseuille flux 2*pi*r*h^3*(-dp/dr)/(12*mu). Under the analogous power-law fluid assumptions with index n, delta_p scales as Q^n/h^(2n+1) for fixed radial extent. Illustrative exponents 1.6,2,3 are sensitivities, not fits to PLA/PETG/Flex. The model is most meaningful at small gaps; do not extend it as a calibrated law to the prime, to dry contact or to arbitrary rheology. The DMS measures mechanical force transmitted by filament/hotend/mount, potentially including direct normal/contact and baseline contributions, not delta_p itself.

[FFF materials review](https://doi.org/10.1002/mame.202200197) summarizes the role of nozzle/substrate distance in pressure-driven spreading and intimate contact; [analytical extrusion-force study](https://www.sciencedirect.com/science/article/abs/pii/S2214860420311635) addresses layer-height-dependent force. [Radial power-law fluid study](https://doi.org/10.1007/s00397-020-01203-x) supplies the broader lubrication-flow context. See also existing [SenseOffset physical intuition](sense-offset.md) and [thermal/force limitations](../z-offset/thermal-and-force.md).

[Model](research/adaptive-sense-offset-prime-force.mjs), [data](research/adaptive-sense-offset-prime-force.json), normalized to the *gap-dependent term* at 100um (not total digits):
| gap um | m=1.6 | m=2 | m=3 |
|---:|---:|---:|---:|
| 100 | 1 | 1 | 1 |
| 90 | 1.183619 | 1.234568 | 1.371742 |
| 75 | 1.584536 | 1.777778 | 2.37037 |
| 50 | 3.031433 | 4 | 8 |
| 40 | 4.332155 | 6.25 | 15.625 |
| 25 | 9.189587 | 16 | 64 |
For m=3, another 5um approach from 100um raises the modeled gap term 16.6%, from 50um 37.2%, from 25um 95.3%. This is why a steep gain is useful and why delayed, repeated approaches are risky. Corrective lift must be small, actual applied Z and new conversions observed before further corrections, especially in the steep regime. No inference of physical stiffness, safe gap or a controller gain from this table.

## M3912 is a useful near-free reference, not a free-air test

Current [StartLine.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/f8f23109386af886723e6fd465c7888d2adaeb26/Repetier/StartLine.cpp#L14-L38) uses defaults S/P=1500/4500, E20, F15mm/s and temporary Digit Flow -70% E, -83% speed; custom thresholds are sorted, lower >=500. They are response-profile thresholds, not a verified force cap. [Line generation](https://github.com/Nibbels/Repetier-Firmware/blob/f8f23109386af886723e6fd465c7888d2adaeb26/Repetier/StartLine.cpp#L61-L97) uses nominal Z=0.35mm and E increment E_setting*X_length/200, segmented in 0.0025 fractions. Actual gap includes BedMesh, offsets, errors and elastic effects. SenseOffset is gated out of prime; pressure affects rate and E. [DigitCompensation](https://github.com/Nibbels/Repetier-Firmware/blob/f8f23109386af886723e6fd465c7888d2adaeb26/Repetier/DigitCompensation.h) changes feed and extrusion factors with different ownership/time semantics (planner-time E amount vs execution speed). Do not treat commanded speed or E as delivered flow, or priming DMS as a free-air baseline.

With assumed 1.75mm filament, straight X, nominal E20/F15, ignoring user overrides/ECMP/Advance, ideal E volume per mm is 0.240528 mm2 (0.1mm filament per mm XY), nominal Q=3.6079mm3/s. At the maximal combined DMS profile, speed=17%, E amount=30%, nominal Q=5.1% and material per path length=30%. A speed-only reduction at the same ideal Q preserves 100% material per path but moves more slowly. This is a comparator to investigate, not an instruction to change M3912 or its established profile; actual response, queue/Advance debt and achievable throughput may differ. Prime quality and delay require testing, including starvation and excessive dwell/heat transfer.

| speed factor | E factor | Q mm3/s | volume per path length mm2 |
|---:|---:|---:|---:|
| 1 | 1 | 3.607923 | 0.240528 |
| 0.5 | 1 | 1.803961 | 0.240528 |
| 0.17 | 1 | 0.613347 | 0.240528 |
| 0.17 | 0.3 | 0.184004 | 0.072158 |
| 0.051 | 1 | 0.184004 | 0.240528 |

Research use: retain actual stable delivered-command proxy Q (executed E including flow/Advance/ECMP semantics, not proof of material delivery), speed, material per length, temperature, nominal/applied Z, tool and ADC sequence/context. After initial fill/transients, estimate a compact conditioned prime force curve or a few supported bins with uncertainty; only compare first-layer observations at comparable flow/temperature/context. A strong prime brake does not by itself prove a clog or known baseline; adaptive selection of Q is endogenous. The prime retains turning/spreading/displacement load. Avoid extrapolating across unobserved rates or treating different line geometry as a fixed offset. Do not automatically retune operator P, set Z from the prime, overwrite mesh, or declare successful extrusion from E steps. If internal/prime load is already close to limit, remaining headroom is small and further Z lift may only spoil adhesion; investigate diagnostic/preserved-volume rate mitigation under existing constraints before any new active policy. No changes to M3912 or protection in this checkpoint.

## Consequences for research

Keep absolute force ceiling and independent protection; consider first-layer excess relative to a context-matched priming reference as an *additional* observation, never as the ceiling. Test pressure-gradient plant with uncertainty, flow, strong h-dependent gain, delay, blockage/slip and thermal drift; include manual intentional squeeze and Flex near-low-force regime. Compare fixed-limit time/path exceedance and minimal necessary lift, then conditional reversible relief only with strong evidence. Do not infer safety from a positive derivative (clog/slip remain confounders) or from a low measured force. Investigate speed-first prime behavior and force reference extraction as optional research, preserving deposited material per length; no automatic speed/flow modification for first-layer SenseOffset without a separate justified decision. DMS raw-history reduction stays blocked. No production code change.
