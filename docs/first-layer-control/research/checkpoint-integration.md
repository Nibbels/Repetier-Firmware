# Task0043 — source-only integration checkpoint

## Scope and status

The checkpoint now carries maintained Task0043 research/test source, explanatory records and compact source identities into the common development baseline via [PR #189](https://github.com/Nibbels/Repetier-Firmware/pull/189), actual Main `7b8ddb5144220c13cfeeff3155acb191a4aacbfc`. It does not activate the experimental controller in firmware. Exact source head `13230b955ef7fae2cecf9bd6f9d8a877dad82fe9`, tested merge `880c792f84ed39dcbde7894298d4451ef39d97a9`, tree `cbff7f2b669f939aa9b0441b4730467ba76f4702` is fully accepted by [#2794](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48790904665), [#1230](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48790906075) and [#1750](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48790904753), all SUCCESS/attempt 1. The preceding actual menu Main `dfbbf043` is also fully push-qualified by #2793/#1229/#1749. The original 35df acceptance and all predecessor evidence remain under their exact historical identities in the PR and linked immutable task record.

The lean-Git policy removes thirteen generated result files from the proposed live tree. Their analytical findings and recorded hashes remain in the linked research reports, together with all maintained generators and regression assertions. None of these thirteen files is an input to the selected `tests/task0043-*` or `research/task0043/*` tests. Two are inputs to offline comparison scripts and remain exactly reproducible as described below. No new raw-image dependency or external transfer is selected by this housekeeping change. The previously retained #2769/#1205 pair remains the selected durable external reference.

## Accepted current candidate and actual Main push

| Workflow | Original artifact | Bytes | Verified SHA256 |
| --- | --- | ---: | --- |
| [Canonical #2794](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48790904665) | 16528026583 | 81050495 | `61f60155a123f08abb9e4ccc3e8ffdf9cde1525e4ef4a2eda16d347a73d94898` |
| [Native #1230](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48790906075) | 16528900314 | 30188862 | `f085fd2e13ea32fdad66c3eaf31359067c64498f95a30089539ded1f33851c02` |
| [Supplemental #1750](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48790904753) | 16526430001 | 43437 | `1df71225a90b993768e95ceb54d218773b72981cedb95c379b57eaf61a70a103` |
| [Supplemental #1750](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48790904753) | 16526265093 | 10549 | `a69ec1510766b1426f3f8ca883c5a3a7ed05df81abed6cd2458a263729f11135` |

Complete original CRCs: 1855 canonical, 730 native and four in each supplemental ZIP. All 53 private outputs match the previously frozen expectations: 51 exact predecessors, the CMP motion extension SHA256 `246d212b41b5e11fec968b06dbc51c797de557c6ceb52c2958e49efe5513fef8`, and the 249-byte current-menu writer result SHA256 `bf6e74ee0f1532869c86af30c793134542d0aa8363b5a45920f23fbc38a488fc` (616 cases, 70 commits, 22 remaining writer events). All 796 actual staged source members and 24 canonical / 16 native linked-image members are byte-identical to the accepted menu reference. Native source text is not present in its archive; audited object inputs and actual images are verified separately. Four actual CMake comparisons, four-board pairing with six negative controls, complete manifest/resource/recovery checks and both supplemental originals with 14 source hashes pass.

Flash / global SRAM remain RF1000 242424 / 4382, RF2000 249682 / 4523, RF2000v2 249642 / 4543 and X44 244728 / 4391 bytes. Both recovery reserves remain satisfied. Reuse of prior numerical/linked timing acceptance is limited to this complete actual source/image identity. These unchanged Main images do not measure the cost of the future installed SenseOffset runtime.

The actual normal squash is `7b8ddb5144220c13cfeeff3155acb191a4aacbfc`, tree `16e208724d83c43fd7f49194114c11edb24a764c`, one parent `97c51edee90d7f9fee852c463ddaf5fca2e215d1`. Its complete 1522-leaf tree equals the accepted candidate except for the exact newer CU-069 prose postimage; all 209 Task0043 paths are integrated. The >200-path admission requirement is satisfied by positively observing all three exact push runs: [#2795](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987), [#1231](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120047), [#1751](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120085). **All three exact Main-push runs and their complete originals are now accepted, attempt 1.** Following task-owned prose updates preserve every actual build/test input and mode and carry no new build claim. No new raw-image dependency is selected for external retention.

### Exact Main originals and completed scope

| Workflow | Original artifact | Bytes | Verified SHA256 |
| --- | --- | ---: | --- |
| [Canonical #2795](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) | 16534401796 | 81050132 | `89c02195c2abd5fbe2738bdebd5298652bc071aaae8fec0db596ca8c4c809bce` |
| [Native #1231](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120047) | 16533812060 | 30188383 | `93a53bec00fd4918965a0c76c096076e195c5497ee4481821e148b81660df5e7` |
| [Supplemental #1751](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120085) | 16529896064 | 43438 | `618b60b6cb7ce89742e0dec51c19f2676fb30318b0c7d6f3d0d238bc8993518e` |
| [Supplemental #1751](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120085) | 16529806036 | 10550 | `d9b842072acc6dae24ad79e6f4bc19ac38cd94cbc63f47485d455e4865305311` |

The published original sizes/digests, all 1855 canonical / 730 native CRCs and eight supplemental CRCs are verified. Both build summaries, all four CMake summaries, pair report and supplemental checkouts bind to the actual push SHA `7b8ddb5144220c13cfeeff3155acb191a4aacbfc`. All 53 private outputs match the same frozen expectations listed above. The 796 actual compiler-source members and 24 canonical / 16 native linked-image members remain byte-identical to qualified menu reference `b02a79e5109727095c9b0a8231f3f2ac6cd961a1`; native audited object inputs are checked separately. Resources/recovery margins are unchanged, four CMake comparisons and four-board pairing with six negative controls pass, and the supplemental originals retain all 14 reviewed source hashes and both reviewed outputs.

This completes the source checkpoint's integration/push acceptance. Only the finite existing source/numerical/linked timing acceptance transfers under the checked input/image identity; no new SenseOffset runtime, general timing/physical/release qualification is claimed. Prose successor `c548ee38c36f93eefedbd9bf8c338ab66217d949` changed exactly four owned Markdown files and preserved the other 1518 leaves/modes. This final closure changes only three of those existing prose files. The next actual firmware candidate remains the [activation plan](../../../coordination/tasks/Task0043-integration.md), with the fixed P500 lower boundary and P7500 standard.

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

The current expected private suite remains 53 outputs: 51 exact #2789 predecessor files, the predeclared CMP extension in motion-context, and the precise retired-menu preset-writer result (616 cases, 70 commits). Final candidate/source/image/native-pair qualification is now complete for this synchronized head. The exact menu Main-push originals are independently accepted as well. The actual Task0043 Main push remains explicitly tracked in the current acceptance section above. Future Task0043 image/source passivity comparisons use the actual menu images, not the superseded Main4d3 images.
