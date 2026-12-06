# Adaptive SenseOffset — spatial evidence, paired-path witnesses and operator force envelope

Research only, original production baseline 6bdeca14; integration head 525e7ddf inspected during this checkpoint (StrainGauge retains eight samples; executed XY motor/nominal snapshots remain distinct). No production source, AVR replay, hardware experiment, safety proof, or shipping parameter selection. See [Task0043](../../coordination/tasks/Task0043.md), [initial observability](adaptive-sense-offset-research.md) and [dynamic experiments](adaptive-sense-offset-dynamic.md).

## Owner clarification — the process setting is intentional

Owner describes the existing manual workflow: set Z deliberately close for adhesion and a visually closed first layer, choose SenseOffset's force limit for the actual filament/nozzle/hotend/speed/temperature combination. For stronger intentional squeeze, permit for example 150% of the usual force. Flex often needs below 1000 digits and nearly pressure-free extrusion, otherwise faster feed can jam. PLA often works around 1500 digits; PETG often around 3000–3500 digits, and observed friction/lubrication changes may reduce the useful setting by ~500 digits, not reliably. These are owner examples only, not universal/default thresholds, not a recommendation to lubricate, and not hardware measurements in this task. The desired outcome is an automatically protected nozzle and bed, good adhesion, and a closed first layer with barely visible or no individual lines.

Preserve M3909's operator-selected limit as an independent process ceiling, NOT a material-independent force target and not a dynamically learned average that overrides the operator. Deliberate high allowed force is not a fault; low force is not permission to approach. For Flex, low force can be the desired normal regime. Distinguish:
1. independent existing hard protection, including raw/fast checks and limits, not replaced by a filtered quality control;
2. time/path load relative to the operator limit, e.g. excess max(0,F-P), and optional short/long mean and exceedance exposure; never divide by a near-zero normal load and never cancel absolute overload through centering;
3. common-mode and local signed residual in *comparable extrusion context*, used as diagnostic/attribution, not a replacement ceiling;
4. manual offset/process intent, actual applied Z, geometric closure/volume and minimum correction necessary. Positive-only initially. No auto negative offset, auto retune of P, or alteration of material/flow/speed settings to make the experiment pass. Research a carefully gated return of previously added offset only if warranted by independent evidence and explicit quality/safety limits. Manual 5um transfer invariant remains.

The previous dynamic study's 100um gap-error score is a useful diagnostic but insufficient and can penalize intentional squeeze. Future controller scoring must use operator-selected process intent, force-limit exposure/peak, positive correction economy, material delivery and ideal/observed bead closure, as well as local minimum clearance and hardware safety. The force-normalization oracle in that study must not quietly set a universal desired force.

## Spatial observation — 1152 cases, no active control

[Source](research/adaptive-sense-offset-spatial.mjs) and [data](research/adaptive-sense-offset-spatial.json). Six synthetic excess-force fields (flat, uniform +1000, ridge, broad, central bump, two zones), four speeds, three hidden delays, with/without additive common-mode drift, eight map policies. Training uses four distinct adjacent lanes in each of four Y bands, two per direction; y=50 entirely held out. Every query is held out from training; neighboring lanes within same cell are not independent generalization to unknown interior. Whole synthetic 125ms aperture and 100..300ms assumed process lag must fit the X cell; two samples per lane; optionally both directions and <=300 digits disagreement. No control, actual flow normalization or motion telemetry. Common-mode subtraction uses the median of the *completed* training lane: a noncausal-per-sample offline diagnostic, not yet a streaming algorithm or claimed SRAM cost. Direction gate tested independently.

| Mode | Query coverage % | MAE on covered relative force digits | True local high recall % (all queries) | False highs |
|---|---:|---:|---:|---:|
| raw5 | 40 | 661.44 | 27.71 | 3670 |
| raw5both | 39.97 | 661.29 | 27.42 | 3669 |
| center5single | 40 | 30.11 | 23.06 | 22 |
| center5 | 39.92 | 29.52 | 22.19 | 19 |
| center10 | 20 | 18.64 | 12.79 | 0 |
| center3x5 | 59.09 | 50.44 | 24.32 | 121 |
| sparse16 | 11.81 | 39.58 | 20.54 | 20 |
| sparse16wide | 32.71 | 70.52 | 24.61 | 124 |

- Flat+drift: raw5 and raw5both each falsely flag 480 queries; center5single and center5 each 0. Centering, not the direction gate, supplies the observed improvement. In the uniform +1000 case it also removes the *entire real* uniform geometric load (absolute reconstruction error ~1000 digits). Do not use the spatial residual as the global process signal. The broad field has the same loss of common-mode information.
- Center5 coverage by speed 10/20/40/80: 80/79.67/0/0%; 3x5: 80/79.61/76.75/0%. These are aggregate query counts with deliberately strict attribution, not an optimal resolution or typical printer. 10x10 only usable at 10mm/s in this setup. Sparse16 eviction preferentially keeps already bidirectional/large residual entries and loses coverage; it is not an efficient demonstrated replacement. It trades unknown area for recall, not free memory savings.
- No held-out center-band query was predicted by any candidate. Unknown is explicit, never normal. All map errors conditional on predicted queries; high recall uses all queries including unknown. More permissive interpolation/attribution needs independent evidence. Array budgets from prior checkpoint are conceptual lower bounds; actual per-direction sums/counts, age, context, position uncertainty and completed-lane centering could cost much more.

## Paired-path response witnesses — 10368 cases

[Source](research/adaptive-sense-offset-witness.mjs), [data (column-labelled compact rows)](research/adaptive-sense-offset-witness.json). Six synthetic response/confounder scenarios; matched adjacent 100mm straight paths before/after an assumed already executed +4um opening, both directions, 10/20/40/80mm/s, 100/200/300ms true lag independently per pass; 100mm or 40mm queried ROI; interpass additive changes -140/-40/0/+40 digits. Models rectangular aperture and deterministic noise, no flow or temperature changes, neighboring lane geometry equal by construction, no controller. Compare nominal matching, same-direction-only nominal matching, and offline worst mean drop over every allowed relative shift (+/-0.2*v mm) minus assumed 60-digit drift+noise allowance; at least three supported samples. The envelope's piecewise-linear interpolation extrema are checked at endpoints and knot crossings. This is a conservative test of this observation model, not an actual delay or noise bound.

Subset excluding slip mimic and -140-digit violated bound:
| Method | Accepted responses / real response cases | False accept / no response cases | Unknown total |
|---|---:|---:|---:|
| sameDirectionMean | 633/1296 | 24/864 | 1080 |
| nominalMatch | 1273/1296 | 37/864 | 0 |
| shiftEnvelope | 586/1296 | 0/864 | 270 |

At 80mm/s, stable uniform response, no added drift, 100mm ROI, same direction: all three methods accept 9/9 delay pairs. On 40mm ROI shiftEnvelope accepts 0/9, all unknown; no nominal matching shortcut. On ridgeResponse at zero drift across full paths shiftEnvelope accepts only 2/72, versus 72/72 nominal. Conversely even the envelope accepts a clog with genuine gap sensitivity (72/72 at zero drift/full paths) and slip mimicking force relief (72/72 at zero drift/full paths), and 310/432 no-response cases when the assumed drift bound is violated (includes slip mimic). Response is not causality or a safe authorization. A later matched path can supply evidence at speed, but does not permit automatic approach or repeated lifts merely because a slope is positive. No dither or movement in the real firmware. Need compact streaming witnesses, context invalidation and bounded aperture association before selecting a candidate.

## Force ceiling versus closed first layer — 48 analytic cases

[Source](research/adaptive-sense-offset-envelope.mjs), [data](research/adaptive-sense-offset-envelope.json). Illustrative invented force law F=Ffree(q)+K(q)*(100um/h)^2, not material rheology or hardware calibration. Ideal obround bead section with deposited area A=Qactual/v, width w=A/h+(1-pi/4)h, assumes wide-bead branch and h<=width; does not model wetting, overlap dynamics, adhesion, die swell, roughness or material slip from motor counts. Illustrative path pitch 0.4mm, commanded area 0.04mm2, deliberately close manual gap 70um, relative flow 0.5/1/1.5/2, hidden delivery fraction 1 or 0.6, illustrative operator limits 900/1500/3300 and 1.5x sensitivity control (the 1.5x Flex case is NOT a recommended setting). Vary q while holding commanded area per path length constant; use independent delivered fraction to show ambiguity. A positive Z correction is feasible only when gap >= both manual and force-required minimum and <= ideal closure maximum. If free force >= P, no finite gap solves the assumed law.

- PLA example, q=1 full delivery: at chosen 70um, 1564.3 digits. P=1500 needs +3.38um opening in this model; P=2250 intentionally allows no change. Both under ideal closure maximum 106.03um. The new controller must respect this distinction.
- Flex example, q=1.5, P=900: free extrusion alone is 975 digits; no Z solution. A warning/process-speed diagnosis rather than unlimited lift is the research implication. No automatic speed/flow modification introduced.
- Flex example, q=1, delivery fraction 0.6: measured modeled force only 532.7 digits at 70um, bead width 0.3579mm versus pitch 0.4mm; max ideal closure gap 62.07um. Positive-only control cannot restore closure here. Low force alone cannot prove proper extrusion or authorize approaching.
- Across the artificial 48 rows, 16 compatible, 5 free-force infeasible and 27 no positive-Z solution. These counts are not estimates of print failure frequency.

## Disposition / next checkpoint

All three datasets reproduced exactly from the retained scripts; 1152 spatial + 10368 paired-path + 48 envelope cases, distinct from the earlier 288 closed-loop cases. The preliminary 720-case spatial result is preserved at eb3802b2; the expanded factorial separates centering and direction and adds the uniform counterexample. An initial envelope fixture used 80um, for which the chosen PLA force was below both limits and could not distinguish deliberate squeeze; changed to 70um to create the explicitly illustrative threshold-crossing counterexample before retaining the data.

No map or controller is selected. Next: compare simple one-sided time/path exceedance with existing exact-source SenseOffset behavior under operator-selected ceilings, test under/over-extrusion and intentionally close settings, track force exposure and closure rather than universal nominal gap. Investigate compact per-conversion motion aperture provenance, fault/gap processing and time/path EMA fixed-point arithmetic on actual source; paired spatial evidence is optional unless it earns its cost. Keep DMS raw history frozen pending the agreed contract. Research only; production waits for qualified Task0032/0039 and serialized scope.
