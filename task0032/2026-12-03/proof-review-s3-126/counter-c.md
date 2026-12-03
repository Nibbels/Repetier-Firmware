# Task0032 — independent adversarial audit C

**Portable reproduction update:** the original reports below remain unchanged. Current probes accept explicit `--source`, `--package`, `--images` and `--out` paths, or the `TASK0032_C_*` variables documented in `README.md`. That README supplies the complete archive-independent commands. The retained7c source and permanent canonical1825 ZIP reproduced all findings in `portable-reproduction/`; `parity.json` compares the original and new evidence without changing model, seed or cycle fields. Set those paths before running the historical absolute-path commands below.

## Scope and identity

Reviewed baseline: `7c4f5c6064f1130f30f4ba297d42db8ba93c0558`, tree `63418c2d9c588787136836ba95deae896c4419d0`, independently read from Git. Canonical **#1836**, run `47207576588`; native **#272 attempt 2**, run `47207576583`; supplemental **#792**, run `47207576624`. The later `54202ab990b8ed54ae1b440774de795df60168f3` G21/ACK qualification is separate.

Exact canonical archive used here:

`/workspace/scratch/2e28a56222cc/ci-s3-125/firmware-evidence-7c4f5c60.zip`

SHA256 `f82dff72792569bd6597122a38b859dd5170890c014ee080d173975340c129c0`.

Original reports are under `/workspace/scratch/2e28a56222cc/retention-s3-125/package/original-artifacts/canonical-1836/task0032/`. All production/source reads use `/workspace/scratch/2e28a56222cc/Repetier-Firmware`. This audit writes private probes and reports only. It does not choose rates/groups, modify safety gates, or establish `releaseProof`.

## C1 — persisted E limits are not runtime invariants; one valid configuration causes an ordinary feed menu edit to fail terminally

**Priority:** material domain/ingress finding; resolve before treating the full settings domain as qualified.

**Exact source:** `Repetier/EepromZoneValidation.h`, ExtruderMotion case; `MotionNumericDomain.h::toolCalibration`; `Extruder.cpp::applyCurrentSettings`; `UiSettings.cpp::changeExtruderSetting`, maximum-feedrate case; `HAL.h::constrain`; `EepromZoneSession.h::saveChecked/patch`; `EepromZoneRuntime.cpp::storeToolMotion/persist/accept/failSettings`.

**Rejected assumption:** the validated persisted limits `jerk <= feed <= 99.99999f` continue to hold after cold derivation and every runtime edit.

**Actual-source counterexample, reproduced on all four board configurations:**

1. A full factory tool block patched to `stepsPerMM=2`, acceleration `10000`, feedrate `1`, jerk `1` passes the production `Session::patch`, `Session::read` and `validBlock`. The calibration products are valid: acceleration steps `20000`, manual jog `0.5` step, park displacement `2` steps.
2. The unchanged `applyCurrentSettings` computes the minimum E speed and raises live jerk to **141**. The unchanged persisted feed remains 1. Thus even the derived, otherwise nonfaulted state already violates `jerk <= feed`.
3. One positive maximum-feedrate menu increment evaluates the actual clamp `constrain(1+1, 141, 60)`. Its first comparison returns the lower endpoint **141**; the reversed endpoints do not produce 60.
4. The UI publishes live feed 141 and calls the actual `applyCurrentSettings` **before** persistence. The host replay observes physical period **887** timer ticks (previously **125001**) and derived axis feed **140.924469**.
5. The production checked EEPROM transaction rejects the proposed full block. It performs **zero EEPROM writes**. Actual `accept/failSettings` latches the settings fault, sets `blockAll`, revokes outputs and locks movement; durable feed stays **1**.

**Impact:** this is a rejected user edit after live publication, with the existing terminal defense preserved. It is **not** evidence of continued unprotected motion at 141 mm/s. A domain table must distinguish valid persistence, derived live state, proposed/menu publication, and motion-admitted state. A service theorem cannot substitute the persisted 100 mm/s ceiling for a proved invariant of its actual initial and transition states.

**Smallest next step:** explicitly record this accepted tuple and failure sequence as a regression. Have the sole production owner reconcile minimum-jerk normalization, the menu's coupled endpoints and checked publication before claiming that every admitted calibration supports these edits. Validate the complete proposed tool state before exposing it; do not silently narrow the supported calibration domain or remove the fail-closed persistence defense.

**Reproduction:** `python3 /workspace/scratch/2d5b162a1c4a/reviews/counter-c/probe_runtime_domain.py`.

Output: `runtime-domain-results.json`; exact extracted source sections, C++ harness and four binaries in `runtime-domain/`. This is a host replay of unchanged source with explicit hardware/printing and already-completed-drain stubs. It is not AVR execution timing, a full boot proof or a powered hardware test. Native host double precision differs from AVR for the unsuffixed `1.41`; the counterexample has a broad margin, while the exact linked numerical value still requires an image execution if used as a numeric bound.

**Related domain distinction:** `GCodeMotion.cpp::configureAdvance` admits all finite `Y` in `[0,250]`, including `(0,20)`, whereas persistence admits zero or `[20,250]`. A's prepared gain bound can remain valid; the persisted minimum is not a runtime minimum. `setPrintAcceleration/setTravelAcceleration` validate the actual E acceleration product and need their own runtime row rather than inheriting the persisted `accel <= 10000` policy.

## C2 — one additional timer phase disproves using the existing finite trace maxima as universal stack/response caps

**Priority:** proof-scope blocker if finite maxima are promoted to bounds; no observed firmware invariant failure.

**Exact report and model:** baseline `linked-advance-debt.json::boards[*].jointTxCases[0]`; `tools/task0032/nested_e_linked.py` and `peripheral_fixture.py`. The private probe retains the same prepared three 144-slot XE segments, rate5000, gain1310, Advance, ECMP0, full main/RX/thermal/DMS/TX continuation and exact image. Only the shared timer phase changes from0 to1.

| Board | Metric | Baseline phase0 | Additional phase1 |
|---|---|---:|---:|
| RF2000 | Peak observed stack | 283 B | **314 B** |
| RF2000 | Maximum compare response | 490 cycles | **491 cycles** |
| RF2000 | Maximum outstanding age | 65768 | 65767 |
| RF2000-X44 | Peak observed stack | 313 B | **314 B** |
| RF2000-X44 | Maximum compare response | 597 cycles | **600 cycles** |
| RF2000-X44 | Maximum outstanding age | 56501 | **56507** |

Both added cases pass the current finite assertions, retire all432 prepared slots, execute640 E rises and finish with pending0. The differences therefore are valid additional witnesses under the current model, not assertion bypasses.

**Impact:** old observed peaks remain valid for their exact traces. They cannot close the global stack reserve, all-phase response, service or mechanical lag gates. Replacing them with these larger samples would still not prove a global bound.

**Smallest next step:** retain the phase1 witnesses as regression evidence and bind every reported maximum to its explicit phase/configuration. For global closure, use a structural context/response proof or exhaustive justified equivalence classes across the independent phase dimensions. A sweep of one common phase cannot establish independence of Timer0/3/5/ADC, serial arrival and foreground state.

**Reproduction:** `python3 /workspace/scratch/2d5b162a1c4a/reviews/counter-c/probe_phase.py --case rf2000-timer-phase1 --case x44-timer-phase1`.

The saved full six-case report is `phase-results.json`; full successful traces have corresponding `*.json` filenames. Re-running a subset replaces the summary file, so preserve the existing summary before using a subset. Uniform late TCNT-read ordering and ADCphase1 controls also passed; this does not prove arbitrary per-event mixed ordering.

## C3 — a physically spaced serial input reaches an explicit TX/MMIO ambiguity rejection

**Priority:** model-domain coverage gap, not an observed receiver loss or firmware failure.

**Exact source:** `usart_tx.py::UsartTx.access`, called by `nested_e_linked.py::read` for UCSR0A. **Exact private witness:** RF2000, TX bit phase43, first RX start484 rather than100, existing later burst unchanged. Frames still have640-cycle start spacing and616-cycle start-to-completion in the declared RX model.

First two TX UDR acceptances occur at461 and536. The first shifter load is491 and its frame completes at1131. The actual RX-handler instruction at **PC0x1fcba** reads UCSR0A over the modeled interval **[1130,1131]**. `UsartTx.access` rejects `TX event overlaps MMIO` because the completion is at1131.

**Impact:** the test runner correctly fails closed. It does not cover this valid caller-selected phase; therefore an all-phase UART/ACK or joint-service claim is unsupported. Component tests of all64 TX phases do not remove a tie in the joint handler chronology. Changing the RX start restores no general proof.

**Smallest next step:** keep this rejection. Either represent both compatible hardware orders and prove the relevant observations, or prove that this particular read is insensitive to the ambiguous TX bits. The production RX handler masks status with `FE0|DOR0|UPE0` (`0x1c`), while TX changes `UDRE0/TXC0` (`0x60`), so exact linked TX-status noninterference is a small promising proof obligation. No such certificate is asserted here. Do not silently relax the model or treat one chosen order as silicon behavior.

**Reproduction:** `python3 /workspace/scratch/2d5b162a1c4a/reviews/counter-c/probe_phase.py --case rf2000-txc-phase43-rx-shift384`. Original traceback and MMIO/event context are retained in `phase-results.json`.

## C4 — current Timer1 suffix and resumed foreground blackout are not mutually exclusive response terms

**Priority:** prevents an invalid tightening of B's conservative admission bound. Existing additive bound is preserved.

**Exact source:** `HAL.cpp` Timer1 final masked suffix and return; actual `Commands::checkForPeriodicalActions` CLI/load/SREG-restore block; `advance_service.py::pending_admission_upper`; mandatory one-instruction resume rule in `nested_e_linked.py`.

**Concrete exact-image RF2000 witness:** initialize a conditional valid foreground context just before CLI at **0x262d4**, with saved SREG.I=1, and actual pending E state5/direction+1/interval64. A declared prior physical compare sample at−896 armed offset65, producing the normal-mode flag at3328; `cooldownRemaining=0` is consistent with that already-consumed chunk. Execute the full first Timer1 invocation on the actual CPU stack. Its final masked suffix starts3093 and RETI ends3356. The pending E flag cannot select during the suffix. The mandatory resumed foreground instruction is CLI; actual four LDS and SREG restore delay selection until3366 atPC0x262e8.

Thus pending delay contains **28 current-Timer1-tail cycles +10 foreground-continuation cycles =38**. These two contributions occur sequentially in one valid conditional trace. This is not a claim that independently maximal terms can all coexist, nor a full boot/host-reachability proof. It suffices to refute their assumed mutual exclusivity under the reviewed response theorem's carry-in model.

**Smallest next step:** retain the sum in the service bound. Any tighter maximum composition needs an exact source/control-flow exclusion proof that covers Timer1's final suffix and mandatory RETI resume; do not infer exclusion merely from the initial I-bit/context label.

**Reproduction:** `python3 /workspace/scratch/2d5b162a1c4a/reviews/counter-c/probe_suffix_cli.py`. Full actual instruction/mask chronology: `suffix-cli-results.json`.

## Missing domain/completion gates, source-bound inventory

| Gate | What is established here / existing baseline | Specific remaining closure |
|---|---|---|
| C safety inheritance | Baseline warm peripherals retain zero thermal demand, actual PWM/OVF/ADC progression and the existing terminal fields. C1 confirms actual settings failure revocation in a source replay. | Exact final-image P0 computed proof, positive-demand/lease/fault/startup/reset transitions and global masked context inventory. Warm zero-demand observations do not cover these paths. |
| D transport | Seeded TX ring retirement/UDR/shifter completion and96 comment RX bytes share the clock; G21/ACK is separate later evidence. | Actual command/planner/refill work, saturated ACK/recovery states, independent wire-burst and foreground-consumption envelopes, all relevant event orders. C3 remains rejected. Ring-tail retirement cannot substitute for final wire completion. |
| E arrivals/service | A's source-based arrival terms and B's response contract are independent work products. Current traces measure finite pending/age and service. | Independent slot/lead/ratio publication arrivals over actual planner and transitions; compatible service lower curve; debt/age/mechanical tolerance; noAdvance/Advance and direct/guarded/ordinary joins; continuous shortage/refill. C4 forbids one unjustified bound reduction. |
| F configuration domains | Tool validation gives coupled calibration/product limits; automatic-fade Q23 arithmetic is closed only for valid geometry/owner premises. | Per-board/axis/tool/microstep nominal/reduced minimum/maximum speed and IRQ/group table; distinguish EEPROM, panel, M-code, derived and admitted domains (C1). The ordinary1-step/s floor is nominal, reductions can be lower; policy31250 and physical grouping remain unselected. |
| F arithmetic/work | Q23 publication maximum419430 is for valid automatic fade, not fabricated geometry or all generic ratios. Exact quotient/root semantics already have separate proofs. | Absolute-work arrivals must account for direction/residue transients, publication jitter and lifecycle. A documents reversal counterexamples; do not convert the5% ratio into an unconditional absolute-work multiplier. Full ramp/profile and pacing quality/service cost remains open. |
| G resources | Exact image identities and finite peak stacks retained. | Proven worst stack across admitted foreground/IRQ contexts, near/far Flash and recovery reserves on final canonical/native images. C2 demonstrates additional legal observed nesting; no global stack bound follows from phase0. |
| H joint closure | All private results remain conditional and `releaseProof=false`. | Same-image independently justified arrivals, nested/resumed response and carry-in, strict T0 wrap-to-ack<16384, required-event noncoalescence, bounded recovery and worst continuous blackout; independent final audit and downstream sequence. Neither finite PASS nor failure of a conservative sufficient cover settles this gate. |

## Source-transfer checklist

1. Pin source commit/tree, all three exact CI families and native attempt. Preserve original ZIP hashes and individual ELF/HEX/recovery/member hashes. Do not attribute7c reports to542 or a G1 candidate merely because firmware is believed unchanged.
2. Verify all40 image/recovery reference files are byte-identical before reusing linked PCs/timings; separately verify source/compiler/core/bootloader provenance. If changed, regenerate layout, linked paths, cost tables, fingerprints and all affected reports.
3. Pin base interpreter Git blob `8728ea63b8cfac7ceceff04021787e742ac9b6dc`, its adapter, nested scheduler, peripheral models and caller seeds. Exact same ELF is insufficient when execution/model semantics change.
4. Compare old raw board objects after removing **only** declared new fields. Preserve unsuccessful/rejected witnesses, including C3, and complete raw successful traces. Documentation changes do not authorize rewriting prior evidence.
5. Carry declared warm-state initialization, zero-heater domain, queue preparation, clock/prescaler/ADC/TX phases, RX start/completion hypothesis, tie-order rules, interval/calibration and mandatory-resume rules as proof premises. Classify observations versus universal bounds explicitly.
6. Carry C1's admission-stage distinctions, C2's finite-peak caveat and C4's additive terms into composed theorems. Any changed owner, validation, helper or lifecycle requires re-review, not only a fingerprint update.

No production code was changed by C. The private evidence is reproducible with the commands above and remains an audit input rather than a release certificate.
