# Task0032 joint proof interface — 2026-12-03

## Shared qualified reference

All parallel results start from source `7c4f5c6064f1130f30f4ba297d42db8ba93c0558`, tree `63418c2d9c588787136836ba95deae896c4419d0`, exact push Canonical #1836 (47207576588), Native/CMake/pair #272 attempt 2 (47207576583), Supplemental #792 (47207576624). Qualified retention: archive commit `10ba11b04485bff6089f9d6142f5b575414e5687`, package SHA256 `19aef3e5d864e02ea0aa91eb06c33082e52f27d017d213278e152660a657f893`.

Pinned source checkout: `/workspace/scratch/2e28a56222cc/Repetier-Firmware` (read-only, verify HEAD). Retained package: `/workspace/scratch/2e28a56222cc/retention-s3-125/package`. Original canonical/native ZIPs: `/workspace/scratch/2e28a56222cc/ci-s3-125/firmware-evidence-7c4f5c60.zip` and `native-evidence-7c4f5c60.zip`. Original CI metadata is in that directory's `provenance/ci.json`. All raw reports and source/image mappings are in the package. Inspect manifest paths rather than guessing.

Root alone integrates on ai-firmware-review. Current next source 54202ab990b8ed54ae1b440774de795df60168f3 adds finite G21/ACK evidence and is still in CI at interface creation; it is not the common proof reference. Root will record whether each result transfers after qualification. No production/source changes or pushes by reviewers. Private analysis scripts and notes stay in assigned review directories until root integrates useful results.

## Time, events and initial state

Use integer nominal 16 MHz CPU cycles. A window is half-open [t,t+W), W a positive integer; also state whether a result concerns every window, only a finite observed trace, or an eligible busy interval. Use W in {640,4096,16383,16384,160000} as reporting examples, not as the only allowed windows. Timer0 wrap-to-ack must remain strictly below 16384 cycles. UART is fixed 250000 baud 8N1, 640 cycles per frame. The representative 20000 RX bytes/s objective is not an assumption that excludes full-rate bursts.

Record all intersecting carry-in separately: current and reserved motion/profile, physical E pending/lead/direction/cooldown and partial arm; in-flight/masked/nested ISR and resumed instruction; timer phases/flags; UART holding/shifter/FIFO and software rings; parser/command/TX publication state; DMS/TWI and ADC state; thermal/watchdog/lease progress; foreground PC/stack and outstanding work. Missing reachable-state or hardware-event constraints stay explicit unknowns. Declared warm states do not prove boot reachability, powered-heat safety, all phases or silicon sampling bounds.

## Arrival contract (A supplies; B must not infer it from observed service)

Bound completed primary slots and all intersecting segment fragments from independently justified planner/profile/calibration inputs, not nominal feed, ISR counts or measured service. Report signed base E, signed ECMP, absolute additions before cancellation, lead increases/decreases, atomic publications, direction runs, split stores at window edges and non-slot transitions independently. The automatic-fade 0..419430 Q23 premise applies only to its reviewed valid geometry/publication domain; the general ratio domain remains 0..8388608. Dynamic ratio/scale changes, direction changes and E-free transitions retain their own charges. No blanket absolute +5% work claim across reversals.

Required planner inputs include endpoint geometry and calibrated factors, profile/energy and minimum publication gap, queue/refill availability, scale/ratio publication bounds, direction/lead/gain transitions, lifecycle drain/cancel/reset/inhibit behavior and supported calibration domain. If missing, give a conditional formula and name the input. No guessed measured maximum may fill it.

## Service contract (B supplies; A must not infer it from demand that already assumes service)

Separate invocation upper bounds (CPU demand), physical pulse supply lower bounds, pending-to-selection response, foreground availability, hardware FIFO/ring backlog and terminal response. Count exclusive own CPU once and retain inclusive interference, mask/carry-in/resumed gaps, timer equality versus flag visibility, coalescence and actual RX/TX retirement semantics.

An E supply curve applies only while a stated busy epoch remains continuously eligible and armed with stable admitted calibration and no inhibiting lifecycle transition. State sign/direction conditions and count every alignment, cooldown chunk, disarm/rearm and boundary fragment. An Advance reverse singleton can deliberately remain unserved outside drain; it must not receive an invented finite age guarantee. Include active motion, UART RX/TX, DMS/TWI, PWM/ADC, thermal/watchdog/lease and foreground costs or explicitly exclude them. Stress/saturation/fault paths are distinct from the healthy finite traces.

## Quantities and non-circular composition

Let P be signed physical pending E, L the published Advance lead, and Q=P-L the base/ECMP tracking residual. P and Q are balances, not cumulative absolute work. Record positive/negative additions and physical signed deliveries separately. A backlog bound must identify whether it bounds |P|, one-sided debt, Q or an ordered surviving-request queue after opposite cancellations. Carry-in pending work is separate from arrivals inside the window.

Response means elapsed time from a specified visible/admitted event to its selection/publication/completion. Request age means wall time since the corresponding surviving actual addition, with cancellation and held singleton handled explicitly. Eligible service delay is not arbitrary wall-clock request age. Mechanical deviation converts Q and any accepted lead policy using actual steps/mm; electrical timing, commanded pressure lead and accepted filament/path tolerance are separate obligations, not inferred from a green numeric bound.

Composition uses independently obtained arrival upper and service lower curves with the same initial conditions and scope. No service-derived arrival cap and no arrival premise containing the desired backlog bound. If a mutual fixed point is genuinely needed, expose its variables and prove a conservative solution from independent outer bounds. Failed sufficient inequalities establish lack of proof, not a physical deadline miss.

## Reviewer deliverables

A: independent arrival/mutation envelope, residual/age prerequisites and mechanical tolerance gap. B: conditional joint service/response/backlog, saturation/fault/safety scope and missing planner inputs. C: counterexamples, event ordering and phase/coverage audit, domain tables and remaining C–H completion criteria. Each reports exact source/report members, assumptions, derivation or executable checks, proven result, open obligation and smallest next step. Preserve actual negative evidence. Do not select final rates/groups or close downstream tasks.
