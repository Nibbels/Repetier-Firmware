# Contact validity before publishing an HBS point

## Scope and stable baseline

Host-only follow-up to [the dynamic model research](dynamic-model-research.md).
The owner confirms that this firmware has never been flashed and that no real
acquisition/motion traces exist. The immediate objective is a stable software
baseline. Missing physical data does not block the software experiment below;
it does prevent treating synthetic parameter choices as measured printer bounds.

The starting scan head is `f086c4c68bd3c0118e322b3dbe1e7cb76c2936c2`, synchronized
with target `75b8538e3a94385f75a7a55375e0eec4e54f1fd5`. Its exact PR test merge
`30fff6f1e119bd212657d7a56e0449221d63c084` passed [Canonical #1826](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47099605441),
[Native/CMake/Pair #262](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47099605451)
and [Supplemental #782](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47099605499).
The [retained integration record](../../research/scan-model-integration-f086c4c6.json)
contains actual archive digests, exact source identities and separate resource
comparisons against the target and the previous scan head.

Task0032/0039 remains the sole production integrator. Work here uses a short-lived
`research/zscan-contact-witness` branch and is consolidated into `update/zscan`.
No production scan edit, landing choice, new probing movement, height estimator,
clearance reduction, hardware experiment or release is selected by this protocol.

## Question and decision boundary

Can the directional loading/unloading evidence already present in an ordinary
scan reject the retained false contacts before `HeatBedScan::recordPoint`, while
preserving the quiet positive controls and existing fault/retry protections?

The candidate is a publication veto **after successful retreat**. The first
comparison isolates the positive directional witness used by the earlier
[`both`/`repeat_both` research](joint-contact-interval-research.md). It does not
silently inherit that estimator's common-root, stiffness, finite-height interval
or error-radius claims. A valid contact witness is not a height-accuracy proof.

Start with passive observation. Existing dynamic-caller outputs must remain
byte-identical to the retained 63-case raw file, SHA256
`d7a0fef2cd207f07a2fd323a802acaa3bfabeceeff27820a535e96c7ccbd83e3`.
Observation records go to a separate file. Only after this check may a host veto
alter publication through the caller's existing finite retry/abort path.
The witness adds no movement of its own. Existing recovery can still cause
additional complete probe attempts; their total travel, time and load must be
reported rather than described as zero added descent.

## Observable information

Record the ADC values actually consumed by the scan, including raw and corrected
digits, sequence identity, conversion start and published read time. Add the
commanded scan Z, completed movement and direction, coarse/fine/loading/unloading
phase, local-baseline epoch, resets/retries and successful retreat boundary.

The published `StrainGauge::Sample` has no exact physical conversion-completion
timestamp. Start/read times bound an acquisition interval; the observer must not
substitute the plant's exact aperture endpoint. A sample reused at a phase
transition remains the same observation. Host collection can retain a complete
trace for analysis, but that is not a proposed second firmware sample history.

Actual plant position, force, free surface, gap, disturbance identity, seed and
hidden mechanics parameters belong only to the independent evaluator. They may
score false acceptance and load, but must never decide whether to publish a point.

## Fixed controls and assumptions

Use the existing cases without searching for easier parameters:

| Role | Existing dynamic-caller cases | Required interpretation |
|---|---|---|
| Quiet positive controls | 0/1 | Complete meshes and unchanged raw heights; rejecting everything fails. |
| Mechanical challenge | 6/7 and 14/15 | Retain every rejection, failure and availability loss. |
| Wave counterexamples | 2-5 and 16-19 | Keep the exact free-contact counterexamples, including delayed onset and finite XY. |
| Noise counterexamples | 12 and 20 | Keep the original three landing policies as research controls, not selected firmware alternatives. |
| Existing signal ambiguity | Persistent free offset and offset disappearing on withdrawal | Reuse the earlier witness counterexamples; do not call a change of direction sufficient evidence. |
| Fault/publication controls | Existing acquisition, overload, retreat and retry cases | No publication after failure, no new retry allowance and no descent after a terminal fault. |

The previous pairwise difference envelope `22 + 0.005 * elapsed_ms` digits follows
from stated noise/drift/rounding assumptions. Those component assumptions are not
measured hardware facts. For the new temporal processes, check both their premise
status and the actual difference envelope: violation of one component assumption
alone does not establish that every combined difference bound is violated.
Use conservative acquisition timing and do not fit thresholds to the retained
counterexamples. No stiffness or common-root inference is required for a purely
directional signal witness; any later geometry claim needs its own valid premises.

## Required evidence and current status

The experiment must retain the exact source SHA, hashes of consumed inputs and
golden results, passive output equality, new observations, candidate decisions,
all incomplete outcomes, elapsed model time, retries, Z travel, physical model
peak load and the actual commit/save outcome. Existing force/travel, fresh-ADC,
retreat-before-publication and finite-retry invariants remain independently active.

**Passive implementation recorded; hosted qualification pending.** The new
[`scan-contact-witness.py`](../../tools/scan-contact-witness.py) imports the existing
dynamic caller unchanged and instruments only its extracted host source.
Local diagnostics reproduce all 63 raw results byte for byte, including 46
saved and 17 aborted outcomes. Separate observations contain 110907 accepted
samples, 93757 phase uses and 4628 successful measurement/retreat/publication
boundaries. No veto is active in this checkpoint. The focused research workflow
now includes this passive comparison with exact source and input provenance.

A passing research job establishes reproducibility and stated software
invariants. It does not certify physical parameter bounds, actual scan timing
or printer accuracy.
