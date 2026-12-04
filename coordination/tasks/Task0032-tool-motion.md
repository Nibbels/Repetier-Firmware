# Task0032 — configured tool motion and checked publication (S3.129)

## Concrete repair and retained policy

The [retained C1 analysis](https://github.com/Nibbels/Repetier-Firmware/blob/3f8ed5f2b254af0b768c2310cd1516a88f08fa7a/task0032/2026-12-04/tool-domain-review/report.md)
shows a valid stored tuple: steps/mm2, acceleration10000, feed1 and jerk1.
The old initializer overwrites configured jerk with its derived minimum141.
A feed-menu edit then publishes141 before checked persistence rejects the full
block. That failure already performs zero EEPROM writes and locks motion and
outputs; the finding is not evidence of unprotected continued movement.

The repair keeps configured `maxEJerk` and the selected tool's derived
`Extruder::motionJerk_` separate. All four foreground planner consumers use
the getter. The initializer preserves the exact existing minimum expression
and arithmetic order. Simply deleting that minimum or capping it at feed1
would create a zero start rate and an unrepresentable32000000-cycle first
Direct interval; the existing accepted16000000-cycle start must remain.

The cache is recomputed from the current configured tuple each time, so lowering
acceleration or increasing resolution can lower a previous derived minimum.
This intentionally removes historical ratcheting of the configured field.
Repeated identical application emits no additional effective-jerk diagnostic.
Zero initialization and invalid-period reset preserve fail-closed planner
admission. No instance member or EEPROM layout changes. The single cache adds
four static bytes before linker effects; final image resources remain a CI gate.
The existing settings initializer owns all refreshes; no ISR gains floating
point work, a new reader or an interrupt mask.

## Field transaction and menu behavior

All five menu proposals use the existing settings owner. It checks a complete
committed block first, applies the proposed field in a local29-byte buffer and
validates the full proposal. A rejected proposal changes neither durable nor
live fields. A corrupt committed block or transport failure follows the existing
terminal settings-fault path. `lastOperationSucceeded()` remains false during
preflight and commit and reports success only after successful publication.

`Session::patchAndPublish` performs the verified commit and keeps ownership
through publication of only the selected field. This also publishes a selected
live field on a durable no-op: a stored Advance0 and temporary M233 Advance10
must return to live0 when the menu requests0. Editing another field preserves
that volatile override. Inactive-tool edits do not change the active cache,
physical interval or Advance policy. Active Advance invokes its existing owner;
the other four active fields invoke the existing full settings initializer,
including its established E acceleration-array refresh.

Terminal admission is checked before work, after the checked read, before live
publication and after Apply. EEPROM service may latch a thermal or motion fault
during a transaction. A publication failure after commit is not rollback: the
stored proposal can be durable while outputs remain inhibited for this boot.

The menu retains AllOutputs draining, action exclusion and the extra Steps
admission. It does not acquire the host editor's idle/cold restriction. Feed
uses the unchanged persisted ceiling99.99999 with configured jerk as its lower
bound, fixing the valid feed90/jerk80 case. Jerk retains its unit increment;
nonpositive proposals are rejected and positive proposals are capped at feed,
so valid subunit feed/jerk settings stay within the persisted domain.

## Validation and remaining qualification

The actual-source test compiles C++11 with UBSan and float-cast-overflow checks.
It passes174 executed cases across four board profiles, with34 absent-tool cases
explicitly marked. It extracts the actual Apply, switch, UI and owner functions
and uses actual Session, Storage, validation and defaults. Controlled devices,
completed drains and terminal injections are explicit fixture premises.
Cases cover all five fields on active/inactive tools, durable/live no-ops,
M233 preservation, all relevant failure stages, cache changes and diagnostics.

Existing EEPROM storage/protocol,163840 interval pairs,20000 pair plans and the
complete pause/direct/Advance/stop replay pass locally. Fixture changes expose
the new getter or use the real EEPROM declaration; previous assertions remain.

The canonical workflow also runs `tool-motion-linked.py` on each exact new AVR
image. Ten generated Direct cases and four deterministic-cache controls execute
actual initializer, planner, Timer1 startup and period arithmetic. First-step
cancellation executes actual stop and timer service; it is not a moving-stop
latency or physical-service proof. The corresponding original-image probe
passes on all four retained S3.127 images. Candidate-image results, resources,
P0/IRQ and the complete existing joint chronology still require exact push CI.

## Exact S3.129 qualification

Source `46db48fa8dfacd26385158a315ecdb6a93f34361` passed exact push
[Canonical #1846](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699787),
[Native/CMake/pair #282](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699930)
and [Supplemental #802](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47234699875),
all attempt1. Both summaries bind that SHA, all four boards have no build failures,
and all native pair differences are resolved. The C1 actual-AVR report executes
ten Direct and four deterministic-cache controls in total across the four boards,
`releaseProof=false`.
The canonical host log confirms174 actual-source and34 explicit absent-tool cases.
The [retained exact package](https://github.com/Nibbels/Repetier-Firmware/blob/9436d1a14f8945ed1bfce6667856c09220a84606/task0032/2026-12-04/tool-motion-s3-129/README.md)
checks1417 retained members and806 Git-bound source files and reproduces the
complete original Direct/cache report from the retained images and sources.

Padded Flash/static SRAM bytes are RF1000 244558/5779, RF2000 250952/5743,
RF2000v2 250956/5861 and RF2000-X44 246878/5758. These are image resources,
not a global stack or timing proof. S3.128 remains the pre-repair reference;
no firmware image equality to it is claimed.

The separate microstep/full-live-block finding is addressed by the subsequent
[S3.130 repair](Task0032-microstep-persistence.md). Independent arrival/refill
and foreground completion envelopes and all remaining C–H obligations stay open.
`releaseProof=false`; FLASH FORBIDDEN.
