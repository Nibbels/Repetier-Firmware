# Firmware CI and regression references

| Workflow | Role |
| --- | --- |
| [Canonical](../.github/workflows/firmware-check.yml) | Host replays, four AVR recovery builds, A73 diagnostic, independent IRQ analysis, actual-source and linked production replays |
| [Native](../.github/workflows/task0039-native.yml) | Native and CMake builds for the same four configurations, exact merge binding and Arduino/native comparison |
| [Supplemental](../.github/workflows/task0032-simulation.yml) | Active models and phase-clock replay, plus source-pinned historical candidate jobs |

The [dated CI inventory](../coordination/audits/task0032-ci-inventory-20261201.md) maps all 48 Supplemental jobs to their assertions, sources, current consumers and evidence. The inventory includes candidates for later consolidation. Preserve used fixtures and regressions before removing their old launch points. Current linked tests still import the AVR interpreter below `research/task0032-step-output/`. Workflow filters affect which input changes trigger which gates. [Task0032 checkpoint](../coordination/tasks/Task0032.md) ties the current runs, artifacts and open timing obligations to the tested merge.

The [versioned CI evidence index](https://github.com/Nibbels/Repetier-Firmware/blob/a7ba9166ba21636fea7918e264852055367a2eec/README.md) provides the exact Planner #440 input, linked canonical/native #1680/#116 images and reports, and reproducibility inputs from 16 historical runs. The [archive manifest](https://github.com/Nibbels/Repetier-Firmware/blob/a7ba9166ba21636fea7918e264852055367a2eec/task0032/2026-12-01/manifest.json) records original and selected-file checksums.

## Retaining CI evidence

**Owner directive — 2026-12-09: CI artifact archival freeze, effective immediately.** The mandatory [AGENTS.md](../AGENTS.md) directive applies to every branch, manager, worker, research and detached commit. The previous mass-retention procedure is superseded.

Keep Git as a compact evidence catalog: source/tests/reproducers, exact source and tested commit IDs, workflow/run/job/artifact IDs, relevant member hashes, measured deltas, acceptance or rejection rationale and unresolved obligations. Do not commit generated/downloaded CI artifact bytes (including full or selected ZIPs, images/ELFs, maps/disassembly, source snapshots, bulk logs/reports, or compressed/split/delta variants) or launch archive-only transfer workflows. This also applies to `archive/ci-evidence`. Normal CI generation, artifact uploads, downloads for analysis and required qualification gates are unchanged.

Existing historical evidence remains untouched and may be read. The [historical archive manifest](https://github.com/Nibbels/Repetier-Firmware/blob/a7ba9166ba21636fea7918e264852055367a2eec/task0032/2026-12-01/manifest.json) is provenance, not a new retention instruction. A genuinely indispensable expiring original requires an explicit owner-approved exception or alternate retention destination. Do not equate an omitted or expired payload with verified equivalence or waive an open obligation. No automatic history rewrite, artifact deletion, branch deletion or release qualification is authorized by the freeze.
