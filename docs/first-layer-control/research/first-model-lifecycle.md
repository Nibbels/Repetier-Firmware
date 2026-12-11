# Strict first-model permission through actual lifecycle owners

## Decision and qualification scope

The private comparison implements one unused-opening Boolean beside the existing signed `FirstLayerTag` height. Boot supplies one opening. Accepted regular completion or Stop renews it; reference loss, G28, idle/re-admission and idle-panel presentation preserve its prior value. The first ordinary non-prime XY publication with post-flow positive extrusion intent consumes the opening, either establishing the first model height or discarding unsupported geometry/context. A later model layer cannot inherit an unused opportunity.

Local compilation/execution and independent source review pass. The main composition has **56 actual motion publications, 14 tags and 102 actual slot retirements**, including real warmup slots. Six separately compiled mutations fail their intended assertions. A second runner covers all six existing actual homing cases in both unused and consumed states: **12 cases**, plus a compiled rearm rejection. The canonical host runner automatically discovers both new `tests/*.py` scripts. Hosted exact-merge acceptance and original-artifact inspection are required before treating this as a qualified successor; current qualification is maintained in [PR189](https://github.com/Nibbels/Repetier-Firmware/pull/189).

This changes five private test/helper files and maintained Task0043 prose. No experimental hook is installed under `Repetier/`. Main synchronization copies unchanged Main postimages. Production integration remains with Task0032/0039; DMS history and hardware holds remain.

## Reproducible inputs

The source composition is Main [`6745d22e4aa3eb0daa8909903a4bb236f9b7cfac`](https://github.com/Nibbels/Repetier-Firmware/commit/6745d22e4aa3eb0daa8909903a4bb236f9b7cfac) plus the private work at [`e3ebb1daab4649793774246a6a4ff9c92d8bdd0a`](https://github.com/Nibbels/Repetier-Firmware/commit/e3ebb1daab4649793774246a6a4ff9c92d8bdd0a). Before new work, its complete 1519-leaf tree is `b3c449da0277ebc7e92503bacb1b8afe5b6cd715`. All leaf modes/blobs and directory tree hashes were checked. The 25 effective Main postimages are disjoint from the previous 212 private paths and the five new paths. Main6745 changes no production, compiler or workflow input relative to Mainc6; its four changes are two Task0032 documents, the timer-commit test and energy-witness tool. These owner inputs require their fresh normal qualification; their adoption is not a Task0043 claim that all Task0032 acceptance is complete.

Maintained implementation and entry points:

- [`task0043-first-model-policy.inc`](../../../tests/task0043-first-model-policy.inc): the one-Boolean wrapper, reusing the existing geometric classifier.
- [`task0043-first-model.py`](../../../tests/task0043-first-model.py) and [fixture](../../../tests/task0043-first-model.inc): actual publication, retirement, completion, idle-panel and outer Stop composition, including the six compiled mutations.
- [`first-model-command.py`](../../../research/task0043/first-model-command.py): extraction of actual `CommandQueue`, peek/pop, outer command loop and nested scheduler. It supplies quiet transport/diagnostic/thermal/UI inputs without another FIFO or lifecycle implementation.
- [`task0043-first-model-home.py`](../../../tests/task0043-first-model-home.py): reuse of `homeaxis_inputs`, actual full/partial/failed homing owners and selected P/one-shot comparison. The model slots used to seed its policy are supplied; actual publication and retirement are established by the first runner.

Both runners use the existing C++11 host compiler with `-O2 -Wall -Wextra -Werror`, undefined-behavior sanitization and nonrecovering failures. They write only temporary overlays. No existing shared fixture, historical geometric comparison, production source, workflow or compiler configuration is edited by Task0043.

## State and actual publication

| Event | Geometric tag state | Unused opening | Prepared observation |
|---|---|---|---|
| Boot | Retired until first model | True | None |
| Ordinary travel, E-only or internal/prime publication class | No model opening | Preserved | Existing context rules |
| Rejected or valid zero-step request | No publication | Preserved | Existing context rules |
| First supported model candidate | First flat height established | Consumed | Separate measurement admission |
| First unsupported model candidate | Retired | Consumed | No delayed opening |
| Later model height | Closed, retaining older queued first-layer membership | Consumed | Separate executed-path gate |
| CMP/reference loss, including G28 | Retired | Preserved | Sticky revocation |
| Accepted completion/Stop | Old height retired | True | Sticky revocation |
| Idle gap, re-admission, idle-panel presentation | No new selection | Preserved | Reference cleanup can revoke |

The hook is in the actual private `PrintLine::prepareQueueMove` body after every rejecting preflight and `NoMotion`, but before `insertWaitMovesIfNeeded` or motion publication. The fixture checks unchanged write-index/count at that point and verifies that the actual warmup slots remain untagged. Fresh publication uses the actual task/flag initialization and actual post-flow intent; stale slot contents are not copied into a replacement model.

The hook must not require `PrintJob::isPrinting()`: `publishGCodeMove` calls the planner first and admits Printing only after publication. The direct first model from Idle is an explicit passing case. Measurement eligibility remains a separate executed-motion decision.

Positive fractional E intent can establish the first geometric height while rounding to zero integer E. That slot is untagged. A subsequent same-height positive E slot can carry the tag; a different-height model closes the first-layer opportunity. Invalid zero flow is rejected by the actual planner and preserves permission. Negative intent and internal positive-E publication do not establish the model layer.

## Retired slots, command frames and Advance

The test binds `hasLines`, `queuedMoveCount` and discard to the actual `MoveQueue`, rather than the shared lifecycle fixture's old count-only seam. It uses actual `initializeQueuedPath`, `finishMove` and `retireFront`; completed nominal slots are supplied explicitly. The active pointer is cleared, count falls and the read index advances. Discard invokes the actual queue-clear/`HAL::discardMotionWaitLocked` transaction, with a supplied nonzero timer remainder observed at the HAL seam.

For address reuse, an old model is actually retired, regular completion is accepted and 23 new untagged travel slots are published. The next valid first model reuses the old physical slot address with 23 entries already queued. It is accepted, and the old prepared `Fence` still cannot commit. This proves actual old-slot unreachability and sticky observation invalidation for the composed path. It does not pretend that a raw copied old slot can always be distinguished by height alone, and it introduces no job-ID framework.

The Stop case executes the actual outer `Commands::commandLoop`. The current host frame enters `waitForMotion`, accepts Stop during nested periodic work and remains unable to publish another host move. The actual Stop tail clears queue/active ownership, retires the supplied timer remainder and resynchronizes the retained planner target. The current frame returns and is popped; a second old FIFO entry is discarded without execution. Only the actual outer `servicePendingOutput` releases PrintStop. A later fresh command may publish an untagged prefix and its first model. The fixture contains no manual `allow(PrintStop)` replacement.

The queue at this Stop boundary is stationary/armed. Braking waveform, electrical motion and Timer1 timing are not modeled here. The actual nested scheduler is compiled, while transport, diagnostics, thermal/DMS ticks and UI are quiet declared inputs.

The completion case begins with actual `pendingSteps=0` and Advance lead 2. The actual `AllOutputs` wait invokes `drain`, which removes lead and creates pending -2. Two supplied balance-progress opportunities settle it before the accepted selection boundary. An initial pending-zero check alone cannot pass this oracle. No Timer0 electrical E pulse or delivered filament is inferred from this balance seam.

Accepted completion is checked both with successful physical-presentation outcomes and with later invalid-Y park rejection. The selection boundary remains accepted after that rejection. Idle-panel presentation is checked in unused and consumed states, with actual guarded presentation calls and supplied motor outcomes; it creates no new selection.

## Full homing supplement

The second runner retains all existing mechanical, P/one-shot, reference, CMP, drain and gauge-zero assertions. It executes full XYZ, X-only, Y-before-Z clearance, failed Y retest, paused initial wait and the second-tool clearance shortfall in both permission states. Existing homing output is byte-identical between those states.

The retirement hook is in the actual inline CMP disable before reentrant pressure callbacks. Those callbacks assert unchanged permission and a revoked, nonreplaceable observation. Final checks reject old membership and, when actual homing/compensation succeed, allow a new model only if the opening was previously unused. Even the paused-tail refusal reaches outer CMP disable: its observation is retired, while permission remains unchanged. This supplements the main runner's supplied re-established reference without claiming a continuous timed printer simulation.

## Directed negative controls

Every mutation compiles before execution, and the runner requires the specific abort assertion rather than accepting arbitrary failure.

| Mutation | Fixed rejecting oracle |
|---|---|
| Reference loss sets unused true | Consumed first-model permission must remain consumed |
| Travel/E-only consumes unused permission | Boot preparation must preserve the first-model opening |
| Unsupported first candidate retains permission | No later supported model may acquire a delayed opening |
| First-model opening requires an empty queue | Fresh-job travel prefix must not reject the valid opening |
| AllOutputs checks pending only instead of actual drain | Pending0/lead2 must produce and settle the two-step balance |
| Nested scheduler invokes outer pending-output service | Old executing host frame must still be inhibited |
| Full homing rearm variant in the second runner | Unused/consumed value must survive every homing callback |

## Remaining acceptance

This closes the bounded first-model lifecycle comparison when its exact hosted inputs/artifacts are accepted. It does not select another regulator, change P, choose a new prime-to-P formula, reduce DMS history or install runtime hooks. The captured fresh-conversion, signed-output demand, observation-fence and applied-Z candidates remain separately maintained evidence; their eventual complete selected-feature composition and linked cost must be qualified in the serialized production window. Actual complete braking workloads, global IRQ/stack/service budgets, material response and authorized hardware validation remain open.

The historical `task0043-epoch-reopen` policy remains intact with its original geometric reopen meaning and output. It is not the selected per-selection G28 policy. The previously accepted #2775/#1211/#1731 pair remains the last qualified predecessor until this checkpoint completes its own three workflows and original-archive review. No old image identity or resource measurement is relabeled as the cost of the new private Boolean.
