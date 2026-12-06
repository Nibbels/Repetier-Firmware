# Firmware CI and regression references

| Workflow | Role |
| --- | --- |
| [Canonical](../.github/workflows/firmware-check.yml) | Host replays, four AVR recovery builds, A73 diagnostic, independent IRQ analysis, actual-source and linked production replays |
| [Native](../.github/workflows/task0039-native.yml) | Native and CMake builds for the same four configurations, exact merge binding and Arduino/native comparison |
| [Supplemental](../.github/workflows/task0032-simulation.yml) | Active models and phase-clock replay, plus source-pinned historical candidate jobs |

The [dated CI inventory](../coordination/audits/task0032-ci-inventory-20261201.md) maps all 48 Supplemental jobs to their assertions, sources, current consumers and evidence. The inventory includes candidates for later consolidation. Preserve used fixtures and regressions before removing their old launch points. Current linked tests still import the AVR interpreter below `research/task0032-step-output/`. Workflow filters affect which input changes trigger which gates. [Task0032 checkpoint](../coordination/tasks/Task0032.md) ties the current runs, artifacts and open timing obligations to the tested merge.

The [versioned CI evidence index](https://github.com/Nibbels/Repetier-Firmware/blob/a7ba9166ba21636fea7918e264852055367a2eec/README.md) provides the exact Planner #440 input, linked canonical/native #1680/#116 images and reports, and reproducibility inputs from 16 historical runs. The [archive manifest](https://github.com/Nibbels/Repetier-Firmware/blob/a7ba9166ba21636fea7918e264852055367a2eec/task0032/2026-12-01/manifest.json) records original and selected-file checksums.

## Retaining CI evidence

Preserve evidence when it establishes a qualified reference, supports an acceptance decision, is needed by a historical replay or captures a failure needed for comparison. Source, fixtures and text already tracked in Git can be linked at their exact revision. For distinct expiring outputs needed later, use [`archive/ci-evidence`](https://github.com/Nibbels/Repetier-Firmware/tree/archive/ci-evidence). Record the source and tested merge SHAs, run and artifact IDs, relevant members and hashes, scope and outcome. Verify the retained bytes and link the exact archive commit from the task or audit. Apply this while the workflow artifact is available. The [archive manifest](https://github.com/Nibbels/Repetier-Firmware/blob/a7ba9166ba21636fea7918e264852055367a2eec/task0032/2026-12-01/manifest.json) shows the distinction between an original upload and selected retained files.
