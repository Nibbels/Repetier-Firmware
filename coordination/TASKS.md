# RFx000 parallel refactoring tasks

Baseline audit: 2026-11-24, `3a27bd83dfc4711fa2694d18b311b67426f91936` on `ai-firmware-review`; original comparison: `community_development` (read-only).
This index and the per-task files are the durable coordination state, following the Gamemation Manager/Worker pattern with **worker self-merge**. The live sequence below is authoritative; the early wave/index entries are historical assignments, not current worker status. Derive detailed task completion from its task file and GitHub history. [Full pre-consolidation coordination history](https://github.com/Nibbels/Repetier-Firmware/blob/dee247eba2a46bfd38c6a0bc0634c9024538b786/coordination/TASKS.md). Superseded schedules in older task records are evidence, not instructions.


## CURRENT owner clarification — performance headroom and Short-Queue-Pacing (2026-11-30)

Owner wants actual magnitude of the low-occupancy pacing speed increase quantified, not an automatic rejection of every tiny difference. Measure positive speed increases separately from decreases (absolute and relative primary rate, physical axis/path speed, pulse/period, transitions, acceleration/braking; especially occupancy 0/1 and quantization). Small quality-only differences may be acceptable (prior approximate 1% speed guidance, not a hard blanket allowance); no violation of mechanical, representation, braking or service/safety bounds. Review the historical nonmonotone pacing law itself and prefer a simple monotone refill policy if it preserves required queue/service behavior; avoid adding runtime alternatives merely for the approximation. Do not equate reported maximum absolute rate delta with maximum positive increase.

Owner now explicitly permits targeted additional Flash savings, including shortening nonessential explanatory text, to enable useful qualified performance improvements such as FastRoot98 and mandatory motion work. This supersedes the earlier prohibition on further text cuts only to this extent. First consider obsolete/duplicate code and strings; measure actual unpadded and recovery-layout changes on all four boards. If needed, shorten useful but noncritical explanatory verbosity, preserve warnings, actionable diagnostics, parameters/values, LCD placeholders, protocol semantics and usable functionality. Record exact old/new text, commit links and restoration notes in Task0040 (or task-owned evidence linked to it for later manager reconciliation); no blind removal of features, no reduction of either 256-byte recovery margin or safety gates. FastRoot98 must have an explicit measured disposition after consolidation and reasonable headroom work, not indefinite deferral or forced adoption. No unrelated cleanup, compiler upgrade, hardware work or premature merge. Existing step-domain contract and combined ownership/order remain binding.

## CURRENT owner direction — step-domain operating envelope now (2026-11-30)

[Task0032 motion-domain owner contract](tasks/Task0032-motion-domain.md) is binding for the active combined #117 worker, not a separate task. Define the technical minimum/maximum nominal and execution domains now, before E scheduling/grouping/service design is finalized. The 0.5 mm/s host floor was a pragmatic test-domain restriction; replace with a derived step-domain policy including real combined speed reductions. Historical 512 ticks and 31250 steps/s are obsolete as *performance policy*; retain proven representation/safety fences until qualified replacement, distinguish Q10 conversion constant. Final sustainable upper rate emerges from actual linked CPU/IRQ and foreground/safety service admission, not a guessed cap. Preserve mechanical limits until justified alternatives exist; no hardware authorization.

Consider narrower microstep/factor/calibration domains or optional coherent Fine/Balanced/Fast profiles **only if** measurable arithmetic, performance, safety or qualification benefit warrants them. Examples are not new limits. Preserve useful settings and no automatic microstep changes; review substantive restrictions with owner. Produce complete numeric domain, physical min/max tables using actual Steps/mm, factor ordering and rounding, explicit disposition of old limits, boundary tests and final same-image proof. Resolve in current Task0032, alongside single physical E owner and automatic smallest sustainable grouping; do not postpone core domain to UI/compiler task. FastRoot98/decimal32 disposition follows the active qualified candidate evidence; no loss of exact energy-root semantics. Existing combined integration, P0 and serialized task sequence unchanged.

## CURRENT owner direction — early combined 0032/0039 baseline before optimization (2026-11-30)

**Live sequence (2026-12-01):** [Task0034](tasks/Task0034.md) P0 software merge [#102](https://github.com/Nibbels/Repetier-Firmware/pull/102) complete → combined Task0032/0039 on [#117](https://github.com/Nibbels/Repetier-Firmware/pull/117), sole production owner `task/Task0032-resend-preflight` → Task0038 toolchain comparison → optional deferred Task0040 if feasible → mandatory Task0036 → independent final audit. No device flash or hardware release. Refresh live PR and workflow metadata; a green diagnostic is not final qualification.

The combined native baseline is already integrated on #117 (first full green #1615). Continue all remaining motion, automatic smallest sustainable grouping, numerical domain, shared E owner and joint finite-window IRQ/foreground service qualification on that architecture, with both Arduino-compatible and native/CMake/provenance/pair gates. Retain the pinned AVR GCC7.3.0 until Task0038, native startup/GPIO/timebase, Timer0 wrap-to-ack <16384 clocks, heater progress, current motion and transport. Exact step counts and directional bounds remain mandatory; FastRoot98 is geometry-only, exact integer energy roots remain exact; decimal32 accepted, rejected float-parser disposition retained. No parallel runtime alternatives or unqualified merge.

[Task0039](tasks/Task0039.md) original [#121](https://github.com/Nibbels/Repetier-Firmware/pull/121) remains frozen historical candidate evidence (source e25a217643b93f3d417569eefef96b45b89608aa, [manifest at 8bf7fc80](https://github.com/Nibbels/Repetier-Firmware/blob/8bf7fc80625931597bb6799c714cd63f91f30ca1/coordination/tasks/Task0039-integration.md)). No separate production merge or active worker. Record its disposition after both combined tasks are qualified; no independent direct writes to the integration target by workers. Historical pre-native failures and integration permission: [archived direction](https://github.com/Nibbels/Repetier-Firmware/blob/dee247eba2a46bfd38c6a0bc0634c9024538b786/coordination/TASKS.md#current-owner-direction--early-combined-00320039-baseline-before-optimization-2026-11-30).

## CURRENT owner direction — restore useful operator guidance later (2026-11-30)

[Task0040](tasks/Task0040.md) records the four text-reduction commits affecting M3900/M3901, M3909, M3902 and Z-screw guidance, including original output calls and information to recover in improved English. Status WAITING / DEFERRED; no new worker or production changes now. Review actual resource headroom after qualified Task0032, Task0039 and Task0038 merges; suggested serialized activation before Task0036 if feasible, otherwise defer and requalify final-image obligations after any later change. No new mandatory release gate, no change to combined Task0032/0039 → Task0038 → mandatory Task0036 ownership/order, and no broad language work during active Task0032. Restore useful information rather than mechanically reverting old code; preserve current safety, protocol and behavioral contracts. The historical source-level string delta (~3006 B) is not measured linked cost. Prefer removing proven redundant implementations over deleting useful operator guidance.

## Current engineering and retirement policy (2026-12-01)

Apply the [mandatory complexity and replacement policy](../AGENTS.md#3-engineering-and-resource-policy): remove already authorized independent retirements before expensive replacements or resource compromises; select one production implementation per responsibility. Benchmark alternatives on pinned commits or isolated harnesses; no permanent parallel branches. Preserve necessary input-domain fallbacks, safety guards and behavioral tests. A candidate may replace the old implementation in an unreleased draft before final qualification; rollback is Git, not an extra production executor. Task-owned evidence and detailed history must be linked from a short current checkpoint rather than accumulated as mandatory startup reading.

Current owner direction for #117: the automatic filament programs M3913/M3914 and all exclusive menus/state/helpers are retired, no replacement or shim. [Dedicated commit d1d5e704](https://github.com/Nibbels/Repetier-Firmware/commit/d1d5e7045488fcb0615fc89ed765cb019acb81c4) and [measured removal evidence](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/coordination/tasks/Task0032-filament-retirement.md). Preserve manual E, preheat, normal print/pause/stop, M3912, M3079, DMS, Advance/ECMP and all motion/thermal protection. The raw savings are 3700–3948 B across the four boards, not a global stack saving. Reserve regained space for core performance/safety; preserve both 256 B recovery margins. [Task0032-specific Flash policy](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/coordination/tasks/Task0032-flash-policy.md). Avoid further text cuts while enough Flash exists; preserve useful guidance for Task0040.

## CURRENT owner direction — common development baseline (2026-11-27)

All integrated work targets `ai-firmware-review`; preserve `community_development` and historical RF1000-Dual-DGLASS-Mod unchanged. Fixed shipping UART 250000 baud 8N1, no configurable baud; 24 motion queue slots for all four boards. Older 115200/500000 and other queue sizes are research controls, not supported modes. Task0033 implementation transferred to Task0032; retired M908 must not return. Preserve complete research via pinned commits and task evidence; completed #101/#103/#105/#106/#108/#109 research is not production completion. Verify ancestry or documented equivalent disposition before retiring any temporary branch. No blind merge of failing or conflicting code. Use short-lived candidate refs only for real dependencies and consolidate selected results into the common baseline.

Task0034 has merged; its old parallel worker assignments and targeted SRAM/LCD candidate windows are historical ([full previous coordination](https://github.com/Nibbels/Repetier-Firmware/blob/dee247eba2a46bfd38c6a0bc0634c9024538b786/coordination/TASKS.md)). Keep P0 safety invariants and immediate defect repair; Task0036 remains mandatory on final four linked images, reusing #118 A73 tooling. Task0034 retirements remain absent: PrintUsage ([Task0035](tasks/Task0035.md)), Visual Micro, Doxygen/finished research workflows, and M3029 ([Task0037](tasks/Task0037.md)). Do not reintroduce obsolete manifests or runtime paths. Preserve local panel behavior, 16x4/20x4 geometries, 5 µm transfer, WobbleFix, retrofit connectors, Arduino IDE/CLI, CMake, canonical CI and active #117 regression checks. Optional Task0035/0037 require later explicit owner activation on the final architecture; absence is valid. M3029 historical source/qualification references and detailed safety scope remain in Task0037 and the pinned [retirement instructions](https://github.com/Nibbels/Repetier-Firmware/blob/dee247eba2a46bfd38c6a0bc0634c9024538b786/coordination/TASKS.md#current-owner-direction--common-development-baseline-2026-11-27).

Task0038 remains WAITING until qualified combined #117 merge: compare the pinned AVR GCC7 baseline with verified newer AVR-GCC candidates and optimization options on identical integrated source; retain the old toolchain if no better qualified candidate exists. Requalify all changed binary and timing contracts and preserve rollback. Task0036 follows optional serialized Task0040; no competing production branch, compiler upgrade or hardware activity now.

## Firmware PR checks

**Mandatory: GitHub Actions is the primary build/test/measurement environment.** No local checkout, AVR toolchain, Arduino CLI, compiler or container network access is required. A missing local tool is never a build blocker. Use the existing pipeline first; use task-private supplementary CI only for otherwise unsupported tests. Query the actual PR head, inspect runs, job logs and artifacts; an empty search, queued/pending run or obsolete cancelled run is not evidence that CI is unavailable. Recheck the latest revision and continue independent work while CI runs. Only report an infrastructure blocker after verifying an actual CI/access problem, and report hardware acceptance separately.

Open or update your PR against `ai-firmware-review`. GitHub Actions runs **RFx000 firmware / Host replays and four AVR builds** for changes outside documentation and coordination. Each PR has an independent job. Use the check on your latest PR revision for the standard host suite and AVR evidence. The checkout is GitHub's test merge commit; record the PR head, tested SHA from summary.json and run link in the task record. Download the firmware-evidence artifact for the four ELF/HEX files, maps, resource totals and logs (available for seven days). Keep important deltas in the task record. Compare against the appropriate target baseline and run any task-specific tests or timing checks. If the target advances, follow the synchronization rule below; a documentation-only update may reuse evidence for identical build and test inputs.

For optional local diagnosis, if available, run the affected replay or use `python3 tools/task0003-baseline.py --avr-only ../new-evidence-dir` from a clean checkout with the pinned tools. A green hosted run covers the same standard build; workers need no local AVR installation to use CI. On failure inspect the first failing step and logs, then fix the task and update the same PR.

## Worker contract (read before work)

1. Read AGENTS.md, this index, own task and relevant mechanism docs. Verify actual current target HEAD and open PRs/branches. Target is `ai-firmware-review`, NEVER community_development. Check predecessor merge evidence. One worker per Task ID; claim with unique branch `task/TaskNNNN-short-name` from latest target. Check for an existing branch/PR for same task, resume rather than duplicate. Record status and ownership in own task file on branch; other task files and index are read-only.
2. Exclusive write scope is a hard boundary. Other files may be read and tested. New files must belong to your module and have distinct names. During waves 1–3, keep cross-module APIs, EEPROM layout, UI/protocol semantics and hardware timing stable. Do not change RF.h, Printer.h/.cpp, Configuration.h, Repetier.h, pins.h, HAL.h/.cpp, AGENTS.md, docs/maintenance-tasks.md or shared roadmap unless explicitly in scope. Do not perform repo-wide formatting. If an unavoidable cross-scope change is needed, document it in own task and defer to designated later task; don't silently expand ownership.
3. **Shared integration exception:** Existing supported build manifests and source-extraction replay `tests/pause-sense-offset.py` / `.cpp` are shared write surfaces, not parallel development files. Workers may prepare their required deltas locally and create task-private tests. Integrate those shared-file deltas only in a short serialized merge window, based on latest target; never overwrite another worker's additions. If an existing shared replay fails because a function moved, adapt source extraction, don't weaken assertions. CMake auto-discovers .cpp files. Visual Micro was retired by Task0034; do not restore obsolete manifests. Do not merge an incomplete/broken supported build. If no reliable merge-window coordination is available, split into internal header-only changes or defer shared edits to the exclusive later wave; do not bypass tests.
4. All workers self-merge via their own PR: synchronize/rebase or merge latest target, inspect full diff and ownership, run the relevant tests. For changes affecting firmware or its build, build all four AVR variants (RF1000, RF2000, RF2000v2, RF2000 X44 retrofit), compare Flash/global SRAM and timing for hot paths. If target moves after checks, refresh and rerun affected checks before merge; verify PR expected HEAD SHA and latest target, use normal GitHub merge (no force push to integration branch). A shared-file merge window means only one such integration PR is in final synchronization/testing/merge at a time; claim via task PR comment with explicit release, check other open PRs before claiming. If contention/ambiguous claims, wait for other worker or defer shared edit; no manual manager approval needed for green in-scope merges. Do not make other workers resolve your conflicts. If GitHub CI is genuinely unavailable or an actual required CI failure cannot be resolved, record BLOCKED with evidence; missing local toolchain is not a blocker. If hardware is unavailable or tests are not authorized, record hardware verification open; never invent results.
5. Own task file is updated in PR with scope/diff, tests, exact tested HEAD, baseline and resource deltas, unresolved items and intended merge status. After merge verify target contains task change and PR is merged; add merge SHA/evidence to own task file only in a small follow-up if needed. Keep handover 3–5 lines with PR/commit link. No deleting other worker branches or changing unrelated files. Manager schedules waves and resolves genuine scope collisions; does not have to merge every PR.
6. Existing docs and behavior constraints apply: preserve EEPROM/protocol, retrofit connector definitions, heater safety, Z/DMS/ECMP/Advance and special panel offset transfer. Separate pure refactors from behavior changes; hardware-only verification stays open. No new feature removal without explicit proof/authorization. Do not claim zero conflicts; disjoint ownership prevents most textual conflicts, latest-target validation catches semantic conflicts.

## Current simulation-first print-core priority

Task0034 heater fail-off is the qualified integrated baseline, not a waiver of P0 or final exact-image safety proof. Task0032/0039 (#117) owns the remaining print-core production and the loss-aware UART implementation from Task0033. Optimize quality-first, preserve physical microsteps and select the smallest sustainable group using linked actual workload/service measurements. Fixed 250000 baud, target 20000 RX bytes/s in representative print operation; qualify RX/TX, parser, planner, Timer1/Timer0, thermal/watchdog and foreground together. Simulate first; hardware acceptance remains separately authorized. Detailed current obligations belong in the active worker's task checkpoint. No additional parallel production worker.

## Delivery and stopping point

Modernize the whole maintained firmware. Use the Task0004 inventory plus all files added since to account for every production module at final review. Clear state ownership, understandable control flow and removal of proven duplication are concrete benefits. Record a reason when an existing implementation already meets the standard. File moves, line churn and source-size reduction alone do not demonstrate completion.

For each task, identify the concrete benefit and the smallest change that delivers it. Close the task once its agreed scope and applicable checks are satisfied. An audit can recommend keeping the implementation when further restructuring has no demonstrated benefit. Record optional improvements as follow-ups. Use integrated wave commits as reproducible software checkpoints. Continue the planned refactoring through Task0016 with host replays, four AVR builds and task-specific evidence. Record each hardware-only question once for the consolidated final printer session; intermediate device runs are not wave prerequisites. Schedule further refactoring according to its contribution to a usable firmware release. Record any deferred scope and review downstream dependencies before rescheduling it.

## Waves

| Wave | Parallel tasks | Shared-file policy |
|---|---|---|
| 1 | 0001, 0002, 0003, 0004 | Isolated driver/communication internals; tooling and audit only |
| 2 | 0005, 0006, 0007, 0008 | Frozen external APIs; persistence vs matrix vs sensors vs parser |
| 3 | 0009, 0010, 0011, 0012 | One UI owner; thermal/RGB/scan contracts frozen |
| 4 | 0013 | Exclusive hardware/build changes |
| 5 | 0014 | Exclusive global ownership/API migration |
| 6 | 0015 | Exclusive common headers/configuration |
| 6b | 0017 | Exclusive operator dry-run retirement and legacy host handling |
| 7 | 0016 | Integration audit and baseline for 0019 |
| 8 | 0019 | Exclusive constants cleanup |
| 9 | 0020 | Comment cleanup prepared separately; integrate after 0019 and refresh final candidate |

| 10 | 0021 | Existing PID/autotune worker PR #90; finish and verify first |
| 11 | 0022 | Exclusive ATmega2560: CPU, SRAM, Stack und Timing-Baseline |
| 12 | 0023 | Exclusive ATmega2560: Compiler- und Linker-Optimierung |
| 13 | 0024 | Exclusive ATmega2560: SRAM und Motion-Queue-Komprimierung |
| 14 | 0025 | Exclusive ATmega2560: AVR-Arithmetik und Festkomma |
| 15 | 0026 | Exclusive ATmega2560: ISR- und GPIO-Optimierung |
| 16 | 0027 | Exclusive ATmega2560: Hardwaretimer und Step Packing |
| 17 | 0028 | Exclusive ATmega2560: Foreground-Scheduler und G-Code-Durchsatz |
| 18 | 0029 | Exclusive ATmega2560: Verbleibende Arduino-Abhängigkeiten |
| 19 | 0030 | Exclusive ATmega2560: Gesamtbenchmark und Regression |
| P0 | 0034 | Merged; heater fail-off invariants retained |
| 20 | 0032 | Exclusive print core: quality-first packing and real-time maintenance budget |
| 20a | 0033 | Historical UART research; 250 kbaud implementation owned by 0032 |
| 20b | 0039 | Combined with 0032 on #117; #121 frozen |
| 20c | 0038 | Exclusive AVR toolchain comparison after combined #117 merge |
| Deferred | 0040 | Optional operator guidance restoration after 0038 if feasible |
| 21 | 0036 | Mandatory final global IRQ-mask minimization after combined 0032/0039, 0038 and any activated 0040 |

## ATmega2560 native optimization

Owner authorized sequential autonomous implementation on 2026-11-25. Task0021 is already reserved for PID/autotune (#90); native tasks are 0022–0030. Preserve the final-cleanup checkpoint and allow Task0021 and any already claimed production work to finish before the first production optimization. Read-only baseline preparation may start now. Exactly one native task active at a time; use separate task branches/PRs, self-merge only after latest-target gates, then update own task record and start the next. No forced performance change: measured no-change is a valid result. Preserve all board variants, X44, EEPROM/protocol, watchdog/thermal protection, Z/DMS/ECMP/Advance and operator workflow; maintain Arduino sketch entry. Physical checks deferred to consolidated owner-approved device session. Report actual measured wins and rejected experiments, not target percentages.

## Staging work around the AVR toolchain

Read-only preparation can start in a later wave once an owner takes the task. Work on a task-private report or host replay can merge independently after reproduction on the exact checkout and diff review. This applies only when the diff has no effect on firmware, its configuration, or supported build inputs. Keep the original task open if binary evidence or implementation is outstanding. Record the evidence SHA, remaining checks and PR links in the task file. A partial PR does not release a successor wave.

Source audits (including Task0004) may close on a reproducible full source scan, manual checks and clearly marked unknowns. Leave per-variant reachability, linked usage and byte savings to Task0003 or the named downstream owner where evidence is missing. A fixture-only inventory is insufficient. Task0003 may land host-tested tooling first. Its baseline is complete only with real output for all four variants.

Production edits still start in their assigned wave. A worker can implement and optionally run host tests locally; use the existing GitHub Actions PR pipeline for required host and AVR verification, including draft PRs. A shared build host is an optional additional execution environment, not a prerequisite. Supply the tested candidate SHA and compare against its target using identical core, compiler and flags. Attach or link four build logs, ELF/map/size results and the task-specific timing evidence where applicable. Record open physical checks separately. Workers verify the current target and self-merge as above. Host and AVR jobs can run on different machines against the same source. Existing wave ordering governs production integration.

## Task index

| Task | Wave | Title | Assignment (early rows are historical initial status) |
|---|---|---|---|
| [Task0001](tasks/Task0001.md) | 1 | DRV8711 intern | READY |
| [Task0002](tasks/Task0002.md) | 1 | Communication und Zahlenformatierung | READY |
| [Task0003](tasks/Task0003.md) | 1 | Build- und Ressourcenbaseline | READY |
| [Task0004](tasks/Task0004.md) | 1 | Vollständiger Altcode-Audit | READY |
| [Task0005](tasks/Task0005.md) | 2 | EEPROM-Architektur | WAITING |
| [Task0006](tasks/Task0006.md) | 2 | BedMatrix | WAITING |
| [Task0007](tasks/Task0007.md) | 2 | Temperatursensoren | WAITING |
| [Task0008](tasks/Task0008.md) | 2 | G-Code-Eingang | WAITING |
| [Task0009](tasks/Task0009.md) | 3 | UI und Menüsystem | WAITING |
| [Task0010](tasks/Task0010.md) | 3 | Temperaturregelung | WAITING |
| [Task0011](tasks/Task0011.md) | 3 | RGB-Beleuchtung | WAITING |
| [Task0012](tasks/Task0012.md) | 3 | ScanSettings | WAITING |
| [Task0013](tasks/Task0013.md) | 4 | HAL, Arduino Core, fastio und Buildsystem | WAITING |
| [Task0014](tasks/Task0014.md) | 5 | Modulübergreifende Zustandsverwaltung | WAITING |
| [Task0015](tasks/Task0015.md) | 6 | Header, Konfiguration und Abhängigkeiten | WAITING |
| [Task0017](tasks/Task0017.md) | 6b | Operator-Dry-Run entfernen und thermische Fehlersperre erhalten | WAITING |
| [Task0016](tasks/Task0016.md) | 7 | Abschlussaudit und Integration | WAITING |
| [Task0019](tasks/Task0019.md) | 8 | Constants.h: ownership, typed interfaces and final evidence | WAITING |
| [Task0020](tasks/Task0020.md) | 9 | Kommentarstil und leere Trennlinien | READY for preparation |

| [Task0021 (PR #90)](https://github.com/Nibbels/Repetier-Firmware/pull/90) | 10 | PID und Autotune (existing PR #90) | IN_PROGRESS on worker branch |
| [Task0022](tasks/Task0022.md) | 11 | CPU, SRAM, Stack und Timing-Baseline | WAITING |
| [Task0023](tasks/Task0023.md) | 12 | Compiler- und Linker-Optimierung | WAITING |
| [Task0024](tasks/Task0024.md) | 13 | SRAM und Motion-Queue-Komprimierung | WAITING |
| [Task0025](tasks/Task0025.md) | 14 | AVR-Arithmetik und Festkomma | WAITING |
| [Task0026](tasks/Task0026.md) | 15 | ISR- und GPIO-Optimierung | WAITING |
| [Task0027](tasks/Task0027.md) | 16 | Hardwaretimer und Step Packing | WAITING |
| [Task0028](tasks/Task0028.md) | 17 | Foreground-Scheduler und G-Code-Durchsatz | WAITING |
| [Task0029](tasks/Task0029.md) | 18 | Verbleibende Arduino-Abhängigkeiten | WAITING |
| [Task0030](tasks/Task0030.md) | 19 | Gesamtbenchmark und Regression | WAITING |
| [Task0034](tasks/Task0034.md) | P0 | Expiring heater authorization and bounded power-off | DONE / merged #102; final-image safety gates retained |
| [Task0032](tasks/Task0032.md) | 20 | Quality-first automatic step packing and maintenance budget | IN_PROGRESS, #117 sole production owner |
| [Task0033](tasks/Task0033.md) | 20a | Loss-aware serial input; fixed 250 kbaud | Research archived; implementation transferred to #117 |
| [Task0039](tasks/Task0039.md) | 20b | Arduino-core independence with Arduino build compatibility | IN_PROGRESS combined #117; #121 frozen |
| [Task0038](tasks/Task0038.md) | 20c | AVR toolchain comparison and qualified compiler selection | WAITING; after qualified 0039 merge, before 0036 |
| [Task0036](tasks/Task0036.md) | 21 | Global interrupt-mask minimization and bounded real-time response | WAITING; mandatory after 0034, 0032, 0039 and 0038 |
| [Task0040](tasks/Task0040.md) | Deferred | Restore useful operator guidance and English diagnostics | WAITING; explicit serialized activation after qualified 0038, preferably before 0036 if feasible |
| [Task0035](tasks/Task0035.md) | Deferred | Optional clean-sheet usage accounting | DEFERRED; explicit owner activation |
| [Task0037](tasks/Task0037.md) | Deferred | Optional clean-sheet remote panel / hardware-harness interface review | DEFERRED; explicit owner activation after 0036 |

## Audit coverage

Prior audit points 1–2: byte/size history and already removed SdFat/FatStructs/SDCard/u8glib (Task0004/0016 verify, not reimplement). Point 3: normalized source overlap (0004). Point 4: driver, EEPROM, UI, Communication, HAL, thermal, matrix (0001/2/5/6/7/9/10/13/14). Point 5: library audit (0003/13). Point 6: obsolete build tooling (0003/13). Point 7: remaining modules, global state and includes (0008/11/12/14/15). Point 8: this wave schedule. Point 9 and additional audit steps: 0003/0004/0016. Existing hardware measurements and behavioral optimization roadmap are not silently marked complete.

Baseline C++/header/INO: 37 files / 2,186,047 bytes original; 109 files / 1,109,597 bytes review. All original surviving source files changed at blob level. Selected normalized code-line overlap: DRV8711 100%, Communication 99%, TemperatureControl 92%, ui.cpp 81%, TemperatureSensors and UiFormatting 75%, UiSettings 67%, EEPROM 66%, HAL 65%, BedMatrix 62%, ScanSettings 51%, Printer 48%, RGB 34%, ZOffsetScan 25%, HeatBedScan 20%. Heuristic, not proof of identical behavior.
