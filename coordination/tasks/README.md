# Task records and evidence

[Current ownership and order](../TASKS.md) governs assignments. Read the current checkpoint of the task you are working on.

| Where to start | What it contains |
|---|---|
| [Task0032](Task0032.md) and [Task0039](Task0039.md) | Combined print core, transport and native AVR status for #117 |
| [Task0034](Task0034.md) | Integrated heater-safety baseline, limits of its proof and final-image obligations |
| [Task0043](Task0043.md) | Completed standard SenseOffset and transferred CU065 scope on exact950: manual live P, cleanup, atomic Digit-CMP retirement and maintained DMS contract; [combined Main acceptance](Task0043-closeout-integration.md) |
| [Task0045](Task0045.md) | Deferred automatic M3912 force-reference/P selection, fully separated from0043 completion; existing research/replay references |
| [Task0044](Task0044.md) | Active planning/queue selection on its task branch alongside independent0032 work; serialized composition and joint E/DMS/activation/resource qualification before compiler comparison |
| [Task0038](Task0038.md) and [Task0036](Task0036.md) | Subsequent compiler comparison on selected 0044 baseline and mandatory final qualification |
| [Audit reports](../audits/) and [device plan](../audits/Task0016-device-plan.md) | Verification results and remaining physical checks |

Keep the task file current by updating the checkpoint in place. Record the owner, open decisions and checks, and exact evidence references. Before retiring a log or moving a task to history, verify that its original revision is reachable and that every open obligation has a current home. Link exact source and binary evidence from the checkpoint. Details needed only on demand belong in mechanism notes, audit/evidence reports or pinned history. Use the [versioned CI archive](https://github.com/Nibbels/Repetier-Firmware/blob/a7ba9166ba21636fea7918e264852055367a2eec/README.md) for selected external artifacts and the [CI rules](../../docs/ci-regression-map.md#retaining-ci-evidence) for preserving new ones.

## Retired / transferred tasks (2026-12-07)

The original task files remain reachable by immutable links and short redirect records; there is no separate active TASK assignment or outstanding duplicate gate.

| Original task | Current disposition |
|---|---|
| [Task0035](https://github.com/Nibbels/Repetier-Firmware/blob/967e4ed3a330f684d50349f5302e16e435d5817e/coordination/tasks/Task0035.md) | CLOSED, owner explicitly rejects replacement PrintUsage; original removal c383a671 retained. |
| [Task0037](https://github.com/Nibbels/Repetier-Firmware/blob/967e4ed3a330f684d50349f5302e16e435d5817e/coordination/tasks/Task0037.md) | CLOSED, owner explicitly rejects replacement M3029; original removal a4294bda retained. |
| [Task0041](https://github.com/Nibbels/Repetier-Firmware/blob/967e4ed3a330f684d50349f5302e16e435d5817e/coordination/tasks/Task0041.md) | DONE / archived as [CU-063](../cleanup/COMPLETED.md#cu-063--abschluss-task0041-konstanten-header-owner-und-kleine-konsistenzkorrekturen); #148 and follow-ups qualified; specific remaining homing/text issues transferred. |
| [Task0042](https://github.com/Nibbels/Repetier-Firmware/blob/967e4ed3a330f684d50349f5302e16e435d5817e/coordination/tasks/Task0042.md) | Transferred to [CU-064](../CLEANUP_TASKS.md#cu-064--xy-referenz-und-tool-recovery-task0042-abschließender-ownership-cleanup), including independent reference/safety review; #153 remains tracking. |
| [Task0040](https://github.com/Nibbels/Repetier-Firmware/blob/967e4ed3a330f684d50349f5302e16e435d5817e/coordination/tasks/Task0040.md) | Transferred to [CU-065](../CLEANUP_TASKS.md#cu-065--bedienhinweise-und-diagnose-texte-task0040-auf-heutige-firmware-konsolidieren), current consistent operator guidance, no legacy restoration. |

## Historical task records

The original records below come from the retained integration revision [2e89bbc](https://github.com/Nibbels/Repetier-Firmware/commit/2e89bbc5c441c4a0d6607700163421483e37b5bf). Their original status lines and schedules describe their own checkouts. Follow the [current device plan](../audits/Task0016-device-plan.md) for open physical checks and the [current index](../TASKS.md) for assignments.

| Original task | Topic |
|---|---|
| [Task0001](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0001.md) | DRV8711 intern |
| [Task0002](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0002.md) | Communication und Zahlenformatierung |
| [Task0003](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0003.md) | Build- und Ressourcenbaseline |
| [Task0004](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0004.md) | Vollständiger Altcode-Audit |
| [Task0005](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0005.md) | EEPROM-Architektur |
| [Task0006](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0006.md) | BedMatrix |
| [Task0007](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0007.md) | Temperatursensoren |
| [Task0008](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0008.md) | G-Code-Eingang |
| [Task0009](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0009.md) | UI und Menüsystem |
| [Task0010](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0010.md) | Temperaturregelung |
| [Task0011](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0011.md) | RGB-Beleuchtung |
| [Task0012](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0012.md) | ScanSettings |
| [Task0013](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0013.md) | HAL, Arduino Core, fastio und Buildsystem |
| [Task0014](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0014.md) | Modulübergreifende Zustandsverwaltung |
| [Task0015](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0015.md) | Header, Konfiguration und Abhängigkeiten |
| [Task0016](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0016.md) | Abschlussaudit und Integration |
| [Task0017](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0017.md) | Retire operator dry run |
| [Task0018](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0018.md) | Boot-only LCD eye animation |
| [Task0019](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0019.md) | Give firmware constants explicit owners |
| [Task0020](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0020.md) | Kommentarstil und verwaiste Trennlinien |
| [Task0021](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0021.md) | PID and relay autotune audit |
| [Task0022](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0022.md) | CPU, SRAM, Stack und Timing-Baseline |
| [Task0023](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0023.md) | Compiler- und Linker-Optimierung |
| [Task0024](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0024.md) | SRAM und Motion-Queue-Komprimierung |
| [Task0025](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0025.md) | AVR-Arithmetik und Festkomma |
| [Task0026](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0026.md) | ISR- und GPIO-Optimierung |
| [Task0027](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0027.md) | Hardwaretimer und Step Packing |
| [Task0028](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0028.md) | Foreground-Scheduler und G-Code-Durchsatz |
| [Task0029](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0029.md) | Verbleibende Arduino-Abhängigkeiten |
| [Task0030](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0030.md) | Gesamtbenchmark und Regression |
| [Task0033](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0033.md) | UART research, superseded baud candidates and implementation transfer |

## Prior revisions of current checkpoints

| Topic | Original notes |
|---|---|
| Task0032 / Task0039 | [0032/0039 history index](Task0032-0039-Index.md) · [0032 full active log at the inspected #117 head](https://github.com/Nibbels/Repetier-Firmware/blob/77567db553dc445ec8d927de8b8827361302ebf0/coordination/tasks/Task0032.md) · [earlier compact manager checkpoint](https://github.com/Nibbels/Repetier-Firmware/blob/7db31dbfbf29e16c12d00fed62103b8c0a8ea7e3/coordination/tasks/Task0032.md) |
| Task0034 | [Full P0 work log](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0034.md) · [final P0 acceptance and transfer](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0034.md#L1389-L1425) |
| Task0040 | [Earlier output and exact source references](https://github.com/Nibbels/Repetier-Firmware/blob/77567db553dc445ec8d927de8b8827361302ebf0/coordination/tasks/Task0040.md#historical-output-archive-source-derived) |
| Coordination | [Task waves and original audit map](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/TASKS.md) · [manager handover](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/MANAGER_HANDOVER.md) · [earlier manager history](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/MANAGER_HISTORY.md) |
