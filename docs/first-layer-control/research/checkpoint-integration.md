# Task0043 — source-only integration checkpoint

## Scope and status

The proposed checkpoint carries maintained Task0043 research/test source, explanatory records and compact source identities into the common development baseline. It does not activate the experimental controller in firmware. The current accepted private source is [35df842a](https://github.com/Nibbels/Repetier-Firmware/commit/35df842acc5b1cf0997985855eb22bca57d2d94d), tested merge `eda87b274c4828228c6a2fd54bef516213237a80` on Main `4d3f70dd48802706dff510ff41ff0fa899c9f93c`. [Canonical #2789](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48764119371), [Native #1225](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48764119472) and [Supplemental #1745](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48764119620) passed; [PR #189](https://github.com/Nibbels/Repetier-Firmware/pull/189) retains exact original-artifact and independent-gate acceptance. A cleaned successor and its actual Main integration require their own applicable qualification; those runs are not claimed here.

The lean-Git policy removes thirteen generated result files from the proposed live tree. Their analytical findings and recorded hashes remain in the linked research reports, together with all maintained generators and regression assertions. None of these thirteen files is an input to the selected `tests/task0043-*` or `research/task0043/*` tests. Two are inputs to offline comparison scripts and remain exactly reproducible as described below. No new raw-image dependency or external transfer is selected by this housekeeping change. The previously retained #2769/#1205 pair remains the selected durable external reference.

## Reproducible offline results

Run diagnostic copies in a temporary working directory and capture stdout there. Keep each script's unchanged source and required relative input layout; give an explicit scratch output directory to scripts which accept one. Do not write generated results into the repository. The historical CSV is the owner-approved `historical-viscosity-2017/historical_vf_clean.csv`, Git blob `a4fb9869f5423b20107cf599477dba19e3ad0f3a`; it is preserved.

| Generated result, relative to this directory | Maintained generator | Required input |
| --- | --- | --- |
| `adaptive-sense-offset-andruck.json` | [adaptive-sense-offset-andruck.mjs](adaptive-sense-offset-andruck.mjs) | Retained `adaptive-sense-offset-envelope.json` |
| `adaptive-sense-offset-prime-coverage.json` | [adaptive-sense-offset-prime-coverage.mjs](adaptive-sense-offset-prime-coverage.mjs) | No input argument |
| `andruck-time-comparison.json` | [andruck-time-comparison.mjs](andruck-time-comparison.mjs) | Regenerated Andruck result below |
| `falling-reference-envelope.json` | [falling-reference-envelope.mjs](falling-reference-envelope.mjs) | No input argument |
| `historical-rate-uncertainty.json` | [historical-rate-uncertainty.mjs](historical-rate-uncertainty.mjs) | Retained historical CSV |
| `historical-scalar-preset.json` | [historical-scalar-preset.mjs](historical-scalar-preset.mjs) | Retained historical CSV |
| `transition-hold-comparison.json` | [falling-reference-envelope.mjs](falling-reference-envelope.mjs) | Regenerated falling-reference result below |
| `two-knot-time-weighting.json` | [two-knot-time-weighting.mjs](two-knot-time-weighting.mjs) | No input argument |

### Regenerating dependent inputs

First run [adaptive-sense-offset-andruck.mjs](adaptive-sense-offset-andruck.mjs) with the retained [envelope input](adaptive-sense-offset-envelope.json), whose exact blob is `1bafc08ed817b90a2dd979f43638ad09f1c07ec6`. Capture its stdout in a temporary file. The result is 271645 bytes, blob `7b0a6ba74713c246ac1a8e537a65d36d05d908a8`; pass that file to [andruck-time-comparison.mjs](andruck-time-comparison.mjs). Its original full-input identity check stays intact.

For the transition comparison, first run [falling-reference-envelope.mjs](falling-reference-envelope.mjs) without an input argument. Capture its stdout in a temporary file: 123358 bytes, blob `3db0e343b7b225ca142d1ce509595b6778e88df6`. Run the same script with that file as its optional input. The original pinned-result guard and the independent preserved-comparator assertions stay intact.

Both intermediate files were regenerated from the unchanged scripts on 2026-12-11, and their complete byte identities matched those original guarded blobs. This verifies these two reproduction dependencies only; it is not fresh firmware, CI or physical qualification.

## Historical host results

The five removed stdout/trace files are generated evidence, not source fixtures. The existing reports retain their original result counts, source/run references and hashes:

| Removed result | Maintained source or compact historical record |
| --- | --- |
| `m3912-motion-context-2540.txt` | [Motion-context report](../adaptive-sense-offset-motion-context.md), canonical #2540 and its recorded complete stdout hash |
| `m3912-motion-context-2560.txt.gz` | [Motion-context report](../adaptive-sense-offset-motion-context.md), canonical #2560 with raw/compressed identities and all relevant assertions |
| `twi-aperture-2565.txt` | [Combined-observation report](../adaptive-sense-offset-combined-observation.md), canonical #2565 and exact stdout identity |
| `zero-gain-writer.txt` | [zero-gain-writer.py](zero-gain-writer.py) and [combined-observation report](../adaptive-sense-offset-combined-observation.md); the script requires its pinned historical Repetier inputs and a scratch output directory |
| `settings-stage-a/preflight.txt` | [Historical Stage A report](settings-stage-a/README.md) and [preflight.py](settings-stage-a/preflight.py); retain sibling patch/manifest/fixture files and supply the exact historical base and research inputs |

The Stage A [proposal.diff](settings-stage-a/proposal.diff) is authored review source; its [source-manifest.json](settings-stage-a/source-manifest.json) is a compact identity input read by the maintained preflight and applicability checker. Both remain, explicitly marked as a superseded comparison. Their retention does not authorize applying the old AutoStart/M3909 proposal.

## Remaining feature work

The successor adds the actual CMP-owner invalidation at the prepared-increment seam as a private source replay. Its local result and limits are recorded below; hosted successor qualification is still pending. Firmware activation needs one coherent standard-SenseOffset/settings, executed-minimum, fresh-DMS and safe-Z-commit candidate, with actual linked resource and execution costs and coordinated qualification with Task0032/0039 and the active menu owner. Optional automatic M3912 force selection may follow separately; the existing dynamic startline remains available. See the [concrete activation plan](../../../coordination/tasks/Task0043-integration.md). DMS-history reduction and hardware acceptance remain separate.


## Bounded CMP regression added by the takeover

The two private files `tests/task0043-motion-context.py` and `tests/task0043-z-captured.inc` extend the existing captured-motion/Z composition. Scenario 3 invokes the actual extracted `Printer::disableCMPnow()`, counts that invocation independently and observes CMP off with a zero correction target. Actual enable/recalculation restores the previous target and applied motor endpoint without a correction pulse. The existing sticky `windowDirty` state vetoes the previously prepared SenseOffset increment. No new pending-request framework, runtime mode or production hook is added.

A second compilation deletes only the CMP-owner notification assignment; the actual off/on calls and all endpoint observations remain. It must abort at the precise assertion that the prepared increment survived CMP invalidation. The previous manual-writer case remains scenario 4. Local complete C++11/O2/Werror/UBSan replay and independent source/output review pass. Removing only the new CMP result/control lines and renaming retained manual scenario 4 back to 3 recovers every byte of the qualified 402377-byte predecessor output; the three 125-phase aggregate hashes stay exact. New output: 402756 bytes, SHA-256 `246d212b41b5e11fec968b06dbc51c797de557c6ceb52c2958e49efe5513fef8`. This is a local private test result, not hosted or installed-feature acceptance.

**Owner clarification during takeover:** normal continuous printing must retain bed compensation. The off/on interleaving is deliberately supplied as a defensive counterexample; it is not an observed reachable failure in ordinary printing, a proposed user operation or a new firmware transition. Actual existing owners disable CMP during presentation/completion, homing, scan admission, reference loss and the idle-only M3028 diagnostic. The replay does not claim that those complete lifecycles execute between two lines of the normal pressure service. Its input is the existing captured motion D/T trace and a supplied dispatch at the preparation seam; it is not one continuous hardware trace. The common captured fixture uses its existing RF1000 path, while the separate unchanged Z suite retains its three board paths.

This focused case is complete locally and travels with the source checkpoint. It does not create another open-ended research prerequisite for starting the actual firmware candidate.

## Compatibility with the active menu candidate

A read-only composition with all 21 production/shared-test/tool postimages from menu [edfc9855](https://github.com/Nibbels/Repetier-Firmware/commit/edfc98556b1c42e85a2f83a98cfe6ca7a22c138a), PR #256, reproduced six private-runner failures: `preset-writers`, `cmp-homeaxis`, `first-model-home`, `epoch-reopen`, `deposition-context` and `prime-owned-context`. Six existing Task0043 private source files repair their actual extraction/UI projections. No menu production or shared-file hunk is included in this change.

The AutoStart UI action and dedicated persistence wrapper are included in the historical writer comparison only when both real owners and their declarations exist. Partial retirement or duplicate owners is rejected. Their intentional removal retires exactly 28 menu-event cases (644 to 616); all 22 remaining writer events and 70 successful automatic commits stay asserted, including direct controller/default/load writers. No fake replacement handler is generated.

The homing fixtures accept the actual new `markHoming()` call only while their action exclusion is held. The deposition fixture instantiates the actual selected Digit-CMP menu macro entry, requires the reviewed matching visibility predicate and explicitly supplies its existing no-homing input. Its maintained C++ file is compiled directly; no Python rewrite of its own assertions is needed. The three helper/mesh/event sections consumed by the prime fixture remain byte-identical. Real menu flag/rendering acceptance belongs to the unchanged independent menu tests.

All six affected runners pass against old Main4d3 with complete byte-identical predecessor output. They also pass in the diagnostic menu composition; only the declared preset-writer retirement changes output. The other five outputs remain exact. Fourteen related private runners need no modification. Independent review passes; the two deposition consumers were independently re-executed on both source generations after the simpler six-file revision. These are targeted local composition results, not permission to integrate the menu owner or a substitute for the actual combined CI and latest-Main check.

## Synchronization after menu integration

Menu PR #256 was normally merged into Main at `dfbbf043afd114c5b9c88536eb66478917d84236`, tree `099d8c2bc6930c365c10570b0584eb8daee61927`. This is the exact menu tree tested at `b02a79e5109727095c9b0a8231f3f2ac6cd961a1` by [#2790](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48785134513), [#1226](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48785134310) and [#1746](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48785134364), all successful. The Task0043 successor copies all actual Main leaves/modes and overlays only the existing 209 task-owned paths; no other owner's postimage is reconstructed or overwritten.

The current expected private suite remains 53 outputs: 51 exact #2789 predecessor files, the predeclared CMP extension in motion-context, and the precise retired-menu preset-writer result (616 cases, 70 commits). Final candidate/source/image/native-pair qualification is pending for this synchronized head. The Main menu push is a separate qualification owned by the menu integrator. Future Task0043 image/source passivity comparisons use the actual menu images, not the superseded Main4d3 images.
