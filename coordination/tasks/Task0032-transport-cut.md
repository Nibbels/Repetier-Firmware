# Task0032 — bounded transport loss-to-cut continuation

## Current result — 2026-12-12

The missing protected suffix has now executed on two explicitly identified RF2000v2 reference images. These are isolated diagnostic runs using a narrow authenticated MMIO-model extension, not a firmware repair or a new general safety deadline. The original canonical Overcredit admission report remains byte-identical on each image. Exact Main `4f169e38` qualification is now complete. Its actual Canonical RF2000v2 ELF is byte-identical to the accepted 0b9 ELF, with the same production/model sources; [fresh Main acceptance and separate image comparison](Task0043-main-integration.md). The timed candidate run below remains **0b9**, not a relabelled or newly executed Main run.

| Actual image | Sticky RX loss | Transport terminal | Protected cut complete | Loss → terminal | Terminal → cut | Loss → cut at 16 MHz |
|---|---:|---:|---:|---:|---:|---:|
| Main `7b7110fd` | 1954426 | 2006659 | 2007299 | 52233 cycles | 640 cycles / 40 µs | 52873 cycles / 3.3045625 ms |
| Task0043 PR merge `0b9b059b` | 1954184 | 1957879 | 1958603 | 3695 cycles | 724 cycles / 45.25 µs | 4419 cycles / 0.2761875 ms |

The observed intervals are phase-sensitive frozen cases. The shorter 0b9 admission interval is not a general speedup or a proven worst-case bound. Its protected suffix is 84 cycles longer in this case and executes the three new SenseOffset observation-revocation calls. No attribution of that entire delta to one source change is required for the result.

## Exact boundary and state

The endpoint is the first actual instruction boundary after the original protected `Printer::stopForForegroundFault(false)` transaction restores its saved I state. All three authenticated calls have returned in order: `revokeHeaterOutputsLocked`, `stopTerminalMotionLocked`, `discardTerminalMotionLocked`. The observer verifies real linked instructions, caller/return stacks, saved SREG, register and stack state, uninterrupted I-clear ownership and actual state stores. It does not stop midway through a multi-byte store callback.

On 7b the restoring instruction is `0x10694` and the endpoint `0x10696`. On 0b9 they are independently derived as `0x24b1c` / `0x24b1e`; the latter image has its own 52-byte PrintPause layout rather than the old 53-byte layout. Old addresses and runtime verdicts are not transferred.

| Actual state | 7b terminal → cut | 0b9 terminal → cut |
|---|---|---|
| E pending / lead | 24 / 99 → 0 / 0 | 23 / 92 → 0 / 0 |
| Active queue slots | 1 → 0, active pointer cleared | 1 → 0, active pointer cleared |
| E inhibit | 0 → SafetyLock + Emergency (18) | 0 → SafetyLock + Emergency (18) |
| TIMSK0 | 7 → 5; OCIE0A cleared, other bits retained | 7 → 5; same contract |
| Heater duty, pins and leases | Zero; real revoke/Low stores observed | Zero; real revoke/Low stores observed |
| Direct / pause / idle | Direct Idle, pause/idle cancelled | Same bounded endpoint checks |
| Motor enables | Actual original bits preserved | Actual original bits preserved |
| TIMSK1 | Remains 2, permitted until its next terminal-guarded ISR | Remains 2 under the same contract |
| STEP | All observed pins Low; no post-terminal edge before endpoint | Same bounded result |

Heaters and Direct were already inactive in both frozen fixtures. This therefore demonstrates real queue/E cancellation and execution of heater-revoke instructions, **not an active heater High→Low or active Direct cancellation witness**. SenseOffset evidence was already invalid in the candidate fixture; the actual new revocation calls are observed, not a separate active-learning-to-invalid proof. On 7b, the retained loss-to-terminal interval contains 13 X and 18 E0 pulses; it is not treated as motion-free.

## Why a declared model extension was necessary

The first strict observing-only 7b continuation stopped at cycle 2006725, PC `0x33c10`: the original `WarmPeripherals.write` permits normal foreground MMIO but rejects the authentic foreground TIMSK0 clear. This is a simulator ownership limit, not evidence that the actual firmware failed to clear E. The failed strict run remains retained. One earlier observer initialization assertion failed before any timed replay instruction because the existing engine shallow-copies its Image; only that Python identity assumption was corrected.

A separate subclass then permits only the two actual OCIE0A-clear stores after the independently verified Transport admission. It requires the exact linked LDS/ANDI/STS sequence, authentic SafetyLock then Emergency call chains, foreground ownership with no active ISR, I clear, terminal value 3, sticky loss 1, preserved non-E mask bits, no pending masked-start alternative and already-cleared E debt/drain. It applies the existing TIMSK0 semantics: advance to the same current cycle, write the mask, append existing timer-write bookkeeping. It does not impersonate an ISR/foreground owner, change CPU registers, input stimuli or time, or alter timer flags/counter/OCR/events.

The candidate port uses its own original source bundle, DWARF, caller/return addresses, admission reference and timer-store site `0x348a2`. No further model relaxation was necessary. The 7b sources/results remain byte-intact. A separate read-only review of the candidate port accepted its own DWARF/callsite bindings, actual three SenseOffset revocations and 724-cycle boundary; it performed no additional timed run. Twenty invalid model contexts reject on both versions. Fourteen invalid cut-state predicates reject for 7b and fifteen for 0b9, the extra one covering forbidden SenseOffset counting at the endpoint. These are focused oracle controls, not additional linked firmware executions.

## Inputs and compact reproducibility records

- 7b actual ELF SHA256 `ea1649aa0dca123d8500a0586c02b950e0e84a6e23cca6ef038ff609e4c77b18`; 145 archived source pins match before/after. Admission projection: 57084 B, SHA256 `eab4fa496f6bcfd96f1f6bdea147828293606a660d271c47bf5976f37cafe75a`. Full result: 142510 B, SHA256 `606e751443959816989a21f23a34f662c22250d583cd8f40138e9739db933e99`.
- 0b9 actual ELF SHA256 `b215e160fccdf59cebc7ad253442481011ca7bcd8a3b95d6102562431bb9b3b4`; 146 source pins match before/after. Admission projection: 42113 B, SHA256 `f744c853517f9dd6933c7c32c5474dd653843d5b99b4f433a6ea410b484eb976`. Full result: 134619 B, SHA256 `73fc9c92c4cc2b85acbb66dfe022d9e7b1dfff8f286c0f46b496682306ca1606`.
- 7b had one strict timed continuation and one separately labelled model-extended continuation. Candidate 0b9 had exactly one separately labelled timed continuation. No favourable input/phase selection or old baseline rerun.
- Original source/image inputs remain in the already verified retained [7b canonical reference](Task0032-cu070-selective-integration.md) and [0b9 Canonical #2824 reference](Task0043-main-integration.md). Raw diagnostics are outside Git. The new user checkpoint `transport-cut-7b7110fd-RF2000v2-handoff.zip` retains both scripts, the strict failure, labelled result, unchanged admission projections and setup-failure record: 97068 B, SHA256 `982cc7e7bc876d7dcb4e9c555ecc6d663ef4cbe14452b0f7ec0de30deac166b9`, 20 members. This is a diagnostic handoff, not a hosted CI artifact or new Main gate. The separately saved candidate checkpoint is `transport-cut-0b9-RF2000v2-handoff.zip`, 63578 B, SHA256 `3279e9825052c680cfaf151bc9645e4825d773681a5d7560d1437907b88f07dc`, 16 members; it retains its own scripts, linked/layout preflights, admission reference and fresh result without claiming Main equivalence.

## Remaining bounded work

A complete general loss-response obligation is still open: other phases/boards, independent arrival assumptions, an explicitly justified response requirement, active heater cutoff, and continued IRQ/foreground non-rearming after I restore. A separate existing powered `FaultWitness` is the appropriate positive-heater input; do not silently modify the frozen Overcredit fixture. The now-complete Main qualification and independently established image/source equivalence permit reuse only within this diagnostic's original finite scope; they do not supply a new run, powered input or later non-rearming proof. Preserve holding torque, the deferred Timer1 mask contract and immediate safety repairs. This result alone does not justify changing LCD/firmware behavior or setting a new deadline.
