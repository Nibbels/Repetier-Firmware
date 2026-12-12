# Task0032 — CU070 composition and surrounding corrections

## Current checkpoint — 12 December 2026

**Current integration; exact combined image qualification pending.** The preceding identical-target thermal repair at `769412d1fc192bc628e712fe0a978bb6aa86c4bd` completed exact Canonical2816, Native1252 and Supplemental1772 plus actual archive/source/image/CMake/final-pair acceptance before this functional integration. The three workflows and actual archives for the combined push remain a separate required gate. This is authorized development work, not a release or hardware approval.

The owner asks 0032 to continue around the separately active Task0044 planner rewrite. This composition integrates the qualified incoming cleanup work and two narrow surrounding corrections. It preserves the thermal repair and leaves `MotionPlanner.cpp` and `StepExecutor.cpp` byte-identical to the preceding Main. Existing source-bound measurements are re-established on the new images, not silently carried forward.

## Selected inputs and review

| Input | Exact source and existing qualification | Composition decision |
|---|---|---|
| Safety repair | Main `769412d1fc192bc628e712fe0a978bb6aa86c4bd`; [thermal supervision record](Task0032-thermal-repeat-target.md) | Preserve the setter and all new thermal scenarios exactly. Its separate exact-image gate is accepted before this push. |
| CU070 #260 | Head `60232eb5c3197d85974d5314ce7b214894c65c26`; tested merge `031d82498b21bafd6777e8da529f2ce523862abb`; Canonical2811 / Native1247 / Supplemental1767 SUCCESS | Include the exact documentation-only child `a30b93e69bad71570aa54d814d392e8e5ee0a560`. Preserve persistent X45 Auto/Off, all other connector roles, thermal override and existing volatile host controls. |
| CU070 #261 | Head `85b1cafb1624dc10bb0184b59482cc177ff94013`; tested merge `05773c4dfff7ae2aa51d8941bf1f4a47482df3f1`; Canonical2813 / Native1249 / Supplemental1769 SUCCESS | Include the eight reviewed groups, narrow live EEPROM writer, real warning lifecycle and actual-source regressions. The worker's measured Flash savings are reference deltas, not an estimate of combined Main savings. |
| Narrow CU062 display repair | Reviewed actual renderer and maintained terminal suite | Both motion terminal states display `CHECK MOTION`; transport remains `CHECK SERIAL`, storage remains `CHECK STORAGE`. No fault, actuator, recovery or reset transition changes. |
| CU070 U1/U6 | Local reviewed source `ef7054837e41a5adf9b2b8553ace339280728b45`; [producer, observer and regression evidence](Task0032-cu070-transport.md) | Retire the unreachable decoded format-status chain and the binary branch of the ASCII-only corrupt-frame report. Preserve malformed-bit rejection, recovery boundaries and byte-exact wire output. Qualify the smaller actual receive-session layout. |

The first four inputs were saved as detached remote preparation `b2603fe28e7972f5a9e72f82e2553feb9e55eda9`, tree `e457068d7350cfeab50191a400f78473f599c96e`, without changing Main or triggering a new integration. Its parents bind the actual safety Main, #260 documentation child and #261 head. The subsequent detached checkpoint `34372f448e4068163dabbb8a28c7d4c33b34a1a4`, tree `8793280425bfbe6a745371c10558e16806dfbf92`, adds the reviewed U1/U6 change and this record. Both snapshots are source provenance, not CI acceptance of their composition.

The sole integrator read the production diffs and the detailed [X45 acceptance](../cleanup/CU-070-x45-qualification.md) and [eight-group follow-up](../cleanup/CU-070-followup.md). Independent review checked #261's immediate IRQ constructor use, narrow writer and complete decoder, preserved warmup/protocol domains, lifecycle controls and source pins. Independent review of U1/U6 checked every legitimate producer and the retained wire/recovery gates; its initially stale independent test pin was corrected without dropping assertions.

## Two real composition conflicts

`Repetier/EepromZoneLive.cpp` keeps the narrow production writer from #261 and the X45 include/readback behavior from #260. The complete decoder suffix remains present. No broad production encoder is reintroduced to satisfy a test.

`tests/eeprom-storage.cpp` keeps #261's independent, test-only `projectRestored` projection and adds the actual X45 CaseFan interpretation to its Lighting case. `verifyCaseFanLive` uses that projection. All 256 field-byte cases, persistence/defaults and neighboring-M206 isolation checks remain; only the retired production bulk-writer-mask assertion is removed. Alternative FET3 accessory encoding remains distinct.

All other incoming changes composed without production conflict. Current pacing/refill, slow-E and Timer1 source contracts were reviewed after composition; their 13, 22 and 6 exact inputs respectively match the maintained accepted pins. U1's changed parser/field spans are reviewed separately and intentionally re-bound; unchanged planner/executor premises remain pinned.

## Local integration evidence

Before adding U1/U6, the combined source passed the existing EEPROM storage and protocol suites, UI workflows, full thermal replay, accessory-role contract, status-page role/lifecycle suite and CU062 terminal suite. The thermal log is byte-identical to the repaired safety replay (`cc8882b54df0a0bade68083c17ab9fcd299d3ba41eec67f23d7e6f1da8f3714c`). These are targeted composition diagnostics, not a substitute for four linked images.

The CU062 correction has a demonstrated failing preimage: the new independent motion-label expectation fails on the old renderer. The repaired suite retains 2,016 owner checks, 224 DMS boundaries, both motion terminal phases at both supported display widths and twelve negative controls. A dedicated wrong-motion-hint mutation is rejected. The final combined local log has SHA-256 `52212ed16ddaae5157dbd2dd620436e5107d424e0434a8c4182de1777e261aff`.

The complete U1/U6 serial replay, with its new independent wire assertions, passes on both the old production sources and the candidate. Both 7,561-byte logs are identical, SHA-256 `0fcc3895de6b02f9414d6ce0c57be7b364697782ce3dc62666635e30ddad233f`. Current manifest, overcredit, heterogeneous-kernel, formatter, dispatch, UART-capacity and source-span controls also pass. The old observer fails specifically on its obsolete read of the adjacent owner's nonzero byte. The final local composition changes no source relative to that tested transport candidate; its extra file is this documentation record, so those diagnostics are not redundantly rerun.

Original #260 archive identities were independently rechecked before composition: Canonical artifact16573157440, SHA-256 `783a6f85e34c6581def29692c9c26b9b23faf3f81f27419337a517aea94140bd`; Native artifact16574765962, SHA-256 `9db2db2bf298c188b3abde4625e78fc41be9b89c332e65149c9edf3b80583215`; both original ZIPs pass CRC. Their selective external retention is already documented in the worker record and is not duplicated. For #261, exact successful job logs and artifact metadata were checked; its worker source/image acceptance remains identified as worker evidence, not a new download by the integrator.

## Required final acceptance and remaining scope

Bind the actual combined push to all three successful workflows and the original final Canonical/Native archive digests. Verify complete staged sources, actual ELF/map/image hashes, four CMake reports, both recovery margins and the unmodified independent final-archive pair comparison with its six negative controls. Inspect the completed A73, IRQ and linked-motion/transport steps separately: `summary.json` and an `always()` artifact upload alone do not establish their success. Report actual Flash/SRAM deltas against the preceding qualified Main and the 7b8ddb51 reference.

The new U1 receive-session layout must pass actual AVR/DWARF and linked ingress tests. Any new layout, timing or image-dependent failure remains a blocker; it is not answered by weakening an assertion or by old green PR results. The prior finite numerical and IRQ scopes retain their stated limitations.

Broader CU057 convergence/host-abort behavior, the full CU062 machine-fault owner, fresh heterogeneous captures and the joint-service/thermal/stack/release obligations remain open. Task0043 keeps its current runtime and CU065 ownership. Task0044 keeps queue capacity, lookahead and arithmetic selection. No new planner policy, SenseOffset controller or general safety ownership migration is introduced here.
