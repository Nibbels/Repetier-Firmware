# S3.149 bounded admission after idle CMP (prepared, not integrated)

Exact predecessor is the S3.145 repaired source at 4e40a7e5491b2d8957f4816e7e7e4cb04401e89d. Do NOT push before all three exact push workflows are green; if the head changes, rebase/review actual overlapping sources. Prefer this targeted single gate over stacking both artificial cuts or combining with the unqualified CMP level/batch E candidates. S3.148 remains available separately.

## Motivation and scope

Actual #1933 mask maximum 2054/2060/2060/2035 clocks; independent artificial cut after idle CMP gives 1584/1583/1583/1574 clocks BEFORE adding gate/codegen. Largest single improvement in that sensitivity. Candidate adds one explicit SEI; NOP; CLI at the end of StepExecutor::stepSlowedZCompensation in the normal no-active-queue/no-Direct branch, before the existing needCmpWait and later ordinary queue/idle dispatch checks. The old E-only and service-only windows, compare commit and early thermal/mechanical fences remain unchanged. No new step owner, rates or microstep changes.

## Required invariants and exact-image proof

Timer1 is self-masked, IRQs closed, temporary TOP already committed. The idle correction call has returned, including all physical STEP falling edge and ledger operations; no pending high STEP transaction, no borrowed Timer1 TEMP latch across the new gate. Direct was false and queue.active absent. No foreground runs inside Timer1. Timer0A may service existing E debt/direction/cooldown or fail off; Timer3 fail-off leaf revokes heaters and grant state, not queue/direct. Timer0 OVF only advances clock; USART0 RX/UDRE publish rings/status. Timer0 COMPB publishes PWM/ADC/ticks and may execute UIDisplay::fastAction: reviewed current code can only stop a stoppable Direct jog, and that predicate requires a non-idle Direct task (Motion.h/Motion.cpp); it cannot create Direct or activate queue. Other relevant geometry/stop/queue checks occur after the window. Re-review exact sources when changing these owners, especially pending PR #136; source snippets and owner inventory in intermediate.md of S3.145. The normal terminal/lease invariants still apply, no loss of P0 or motion admission checks. No independent proof of generalized lower-handler arrival rates from this gate.

The new linked validator requires a unique extra root-context SEI/NOP/CLI, distinct from the original E-only and service-only gates. It requires the complete preceding linked idle correction call/return, no alternate entrance into the NOP/CLI, I=0 at SEI, I=1 through the two following boundaries, I=0 after CLI. SEI's mandated successor is NOP; a nested RETI resumes CLI before further arbitration, thus at most one nonnesting lower handler admitted there. Existing self-exclusion and all normal-gate dominance/priority proofs remain. This is a new bounded wall-time opportunity, not a proof of shorter total CPU service; recalculate stack, own/body costs, E response, compare tail/deadline, PWM/OVF/UART and physical pulse counts from the exact produced ELF.

## Transfer

The five full-file blobs are staged replacement sources, not a production commit. Their integration paths and expected old blobs at 4e40a7e5:

| file | intended path | old blob |
|---|---|---|
| HAL.cpp | Repetier/HAL.cpp | b854066a2dda023a2d5676b0c03bfa8407bb1dcf |
| task0032-long-wait.py | tests/task0032-long-wait.py | e6d5140981fb7825d155f246da48e2a42be2fa3d |
| irq-mask-cfg.py | tools/task0034/irq-mask-cfg.py | 10ee338470b09d06b73dad3edfdeca6d022513b0 |
| joint-chain-window.py | tools/task0032/joint-chain-window.py | af015d3c21852e1aaa996a3ac64448ad93896051 |
| slow-e-overflow.py | tools/task0032/slow-e-overflow.py | 4f9533711352329b3f9ed89e828d1db8ceb82a64 |

Source pin changes only bind reviewed HAL span/file. Keep the existing proof fields and all prior tests. The long-wait host test adds an explicit idle gate action between correction and wait decision, checks no active/direct owner, IRQ closed, Timer1 disabled and temp TOP, and checks the initial idle service has exactly one such opportunity. Independent local actual-source old/new dispatch differential (C++11/UBSan) passed 1024 state/remaining combinations, with identical non-gate action sequence and delay and exactly 64 idle-gate selections. Reproduce.py.xz and report.json retain exact inputs/hashes. This does NOT emulate nested hardware effects.

Qualify through all standard CI workflows, inspect actual linked gate topology and review source-owner premises. Reject/revise if meaningful timing gain absent or any safety, correctness, response, resource or linked replay gate worsens without accepted justification. No hardware activity. releaseProof=false.
