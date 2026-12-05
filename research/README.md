# RFx000 research and replay inputs

The [documentation map](../docs/README.md#where-to-look) links maintained mechanisms and describes directory roles. Consult the experiments here for the original assumptions, inputs and results. The [historical task index](../coordination/tasks/README.md#historical-task-records) links exact versions of earlier work, including the Task0030 queue baseline used in the planner study.

| Area | Entry |
|---|---|
| Planner and queue | [Study and archived input format](task0032-planner-queue/REPORT.md) |
| STEP output and linked execution | [Research handoff](task0032-step-output/HANDOVER.md), [AVR interpreter](task0032-step-output/linked_timer1.py) |
| DRV8711 current, transport, A73 and native AVR | [Driver](task0032-drv8711-current/) · [UART](task0032-transport/) · [A73](task0034-a73/) · [Native AVR](task0039/) |

The current [stop-tail replay](../tools/task0032/current-stop-tail-linked.py) imports the interpreter from this tree. The [Supplemental workflow](https://github.com/Nibbels/Repetier-Firmware/blob/77567db553dc445ec8d927de8b8827361302ebf0/.github/workflows/task0032-simulation.yml) also records its hash and exact path in replay packages. Archived cost jobs read the planner report and a STEP-output baseline by historical revision and verify their Git blob hashes. Keep these older references valid when relocating an active tool.

For a future move, identify imports, archive paths and all affected workflow triggers first. Place reusable emulator code with the linked diagnostic tools and regression assertions with their tests when the corresponding CI changes are qualified on the same inputs. Top-level Python entries under `tests/` are executed by the [canonical test driver](../tools/task0003-baseline.py). Link the engineering conclusion from the relevant mechanism page and retain the original experiment and its input identity.
