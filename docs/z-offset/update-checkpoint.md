# Z-scan update — current checkpoint (2026-12-03)

## Authority and current state

The owner now authorizes an actual single beta scan, removal of superseded
paths, small durable commits and complete software qualification. The scan
worker owns `research/zscan-contact-witness` and the single integration
candidate `update/zscan` / [draft #128](https://github.com/Nibbels/Repetier-Firmware/pull/128).
Task0032/0039 remains the sole production writer to `ai-firmware-review`.
No direct target merge or hardware flashing is performed here.

The implementation and current gates are recorded in
[beta-scan-implementation.md](beta-scan-implementation.md). It selects an
unloaded drift gate, pressure-owned bounded histories, two fresh post-settle
decision values, one compression/unloading trace and a continuous
plateau/line fit after verified clearance. The old fine reapproach/release is
removed. Scan XY positioning is limited to 40 mm/s and 500 mm/s² per axis.
The ADS1100 stays at 8 SPS/PGA1.

Implementation is persisted through the pressure, motion, probe/caller,
retirement, compatibility and capacity commits. The coherent source now uses
24 curve positions, justified by the retained 21–22-position soft-relaxation
case. All targeted local safety/mathematical/caller/compatibility gates pass.
The [46-case dynamic record](beta-dynamic-results.md) keeps successful points
and refusals visible. It includes a synthetic amplitude-one 100-point control
matching only the rough quiet range reported by the owner; it is not raw
printer data. The first full hosted candidate failed its Flash budgets and two test-environment checks; repair is active. See [the retained failure](beta-first-build-failure.md). No Beta firmware build is qualified yet.

The latest synchronized target is `2b028d46959d7bb91225b1bfb8d568a9c2476af3`, carried by merge `7eadf81f`. Its nine additional Task0032 proof/checkpoint files contain no production source change. The earlier target 54202ab9 was preserved by merge a7fa58cc. Intermediate research commits deferred CI;
candidate 446bfef8 was tested as merge 5c1f57cf. Supplemental 794 passed; Canonical 1838 and Native 274 failed. Exact original failure artifacts are retained at archive 4d62a4fa. The cadence fixture and test-local bytecode issue are fixed in 8723813c; the [resource-sharing repair](beta-resource-sharing.md) is now assembled for the next coherent candidate.

## Qualified predecessor and preserved history

The previous qualified candidate is
`bc7f925f306b07f089607f56139d8043d3101ff7`, target
`f4e2f5566666cbe6bb83874c8d60dc592aaea031`.
Canonical [#1830](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47122726383),
Native/CMake/Pair [#266](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47122726475)
and Supplemental [#786](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47122726390)
passed on tested merge `c6989e52535cd021bd58a8f471a959b9b924f0d9`.
Head and tested merge had identical complete trees; actual image/artifact
bindings are in [the integration audit](evidence/scan-integration-bc7f925f.json).

Target synchronization `647b722f` carries exact nonoverlapping target
`7c4f5c6064f1130f30f4ba297d42db8ba93c0558` workflow/task/proof blobs.
It added no production source change. Refresh the live target before final
qualification and preserve the sole production owner's newer work.

The complete pre-beta checkpoint, branch dispositions, old resource table
and experiment index remain at
[f2c70a17/update-checkpoint.md](https://github.com/Nibbels/Repetier-Firmware/blob/f2c70a173cc5186cf20e2c9fce387f1e788d15aa/docs/z-offset/update-checkpoint.md).
The [hinge second opinion](hinge-fit-research.md), [Community comparison](community-scan-comparison.md),
[pressure-window evidence](pressure-window-research.md) and actual retained
archives are historical evidence, not tests of the new beta.
[Retirement decisions and coverage transfer](beta-retired-paths.md) pin rollback
and deleted source blobs. No branch deletion is implied.

## Remaining completion work

1. Preserve the completed dynamic record and its refusal rates; do not
   relabel a small fit residual as physical contact or hardware accuracy.
2. Finish integration compatibility and service/stack review. Keep raw
   extrema protection independent of averaging/fit, and actual Z independent
   of the estimated mark.
3. Repair the actual Flash deficit: RF2000v2 needs at least 8808 B saving in the hole-free probe including both 256 B recovery margins; preserve all safety/acceptance rules. Then guarded fast-forward one coherent candidate to `update/zscan` and repeat the existing canonical, native/CMake/pair and supplemental gates. Inspect exact four-image resources and linked fit timing/stack. Do not relabel host or predecessor results as Beta qualification.
4. Update this checkpoint and draft #128 with the resulting evidence and
   remaining physical limits. No global CI optimization is part of this task.

The owner's warm load pairs calibrate a pull direction approximately; they
do not establish upward compression stiffness, nozzle residue behavior,
mechanical bandwidth or thermal geometry. The [first-layer budget](first-layer-accuracy-budget.md)
remains a design objective. Stable common height bias may be corrected once;
spatial shape error and scan-to-scan reference movement must remain visible.
No firmware claim of real-printer micrometer accuracy or universal superiority
over Community is made without corresponding measurements.
