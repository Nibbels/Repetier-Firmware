# Firmware CI and regression references

| Workflow | Role |
| --- | --- |
| [Canonical](../.github/workflows/firmware-check.yml) | Host replays, four AVR recovery builds, A73 diagnostic, independent IRQ analysis, actual-source and linked production replays |
| [Native](../.github/workflows/task0039-native.yml) | Native and CMake builds for the same four configurations, exact merge binding and Arduino/native comparison |
| [Supplemental](../.github/workflows/task0032-simulation.yml) | Active models and phase-clock replay, plus source-pinned historical candidate jobs |

The [dated CI inventory](../coordination/audits/task0032-ci-inventory-20261201.md) maps all 48 Supplemental jobs to their assertions, sources, current consumers and evidence. The inventory includes candidates for later consolidation. Preserve used fixtures and regressions before removing their old launch points. Current linked tests still import the AVR interpreter below `research/task0032-step-output/`. Workflow filters affect which input changes trigger which gates. [Task0032 checkpoint](../coordination/tasks/Task0032.md) ties the current runs, artifacts and open timing obligations to the tested merge.
