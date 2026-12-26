---
name: semantic-cleanup
description: Find and prioritize semantic and structural cleanup opportunities in RFx000 firmware. Use for requests to find further cleanups, historical leftovers, unnecessary macros/flags/storage, inconsistent C++ style, duplicate implementations, wrong ownership, apparently redundant interfaces, or Refactoring-Algebra (simplifying conversions and historical guards). Present concrete findings for selection first. Implement only what the owner authorizes.
---

# RFx000 semantic and structural cleanup

## Origin and intent (2026-12-07)

The owner's initial questions concerned "2 Varianten für dasselbe" in historically grown firmware, such as a constant outside its natural namespace or mixed include-guard styles. The later explicit instruction was: "Bei den definitionen wie EEPROM_DELAY .. eigentlich sollten die in die klassen, vielleicht sind sie da nicht weil man sie vergessen hat und nicht mehr braucht. Prüfe das - wenn es get wegschmeißen, wenn wir sie behalten müssen in eine klasse/namespace als modernere syntax." This is an existence/ownership/representation audit, not a cosmetic style pass. The full original wording of the earliest conversation was not recoverable; the method below reconstructs the owner's concrete requests rather than inventing a quotation.

**Delete before relocating; understand before simplifying; measure before claiming a resource gain.** A dead definition should disappear, not merely become a nicer constant. A redundant abstraction should be challenged before both implementations are modernized. A fixed value is not a user setting just because it has historically lived in Configuration.h. Do not equate cosmetic uniformity with technical correctness.

## Start and boundaries

1. Read AGENTS.md, coordination/TASKS.md and the relevant current task checkpoint. Managers also read coordination/MANAGER_HANDOVER.md. Pin actual `ai-firmware-review` HEAD; inspect open branches, PRs and their real changed paths, not only titles or old task summaries. Respect exclusive owners and the CI contract. Use GitHub Actions for qualification.
2. Unless the owner has selected implementation work, this skill is **read-only discovery**. Return a numbered shortlist so the owner can choose and delegate independent topics. No speculative refactoring, no new production branches/workflows, no repeat findings already assigned or resolved. For the overnight 6–7 Dec 2026 work, EEPROM/BedMesh, DMS measurement histories, SenseOffset/viscosity/extrusion measurement research, live print-core work, FastIO and assigned UI/thermal cleanups are exclusions. Refresh these from current owner direction every invocation; this is a dated example, not a permanent ban. Task0042 homing and Task0043 research dependencies remain governed by their task records.
3. For selected implementation, use a small isolated branch/PR and hand over to the sole active integrator; no competing main edits or overlapping feature work. Do not remove a usable feature without owner authorization. No hardware experiments or flash/release authorization.

## Owner-authorized cleanup pass execution (2026-12-07)

When asked "Übernehme einen Clean Up Pass und lege los" (or equivalent), this is an implementation request for **one** already owner-approved pass, not read-only discovery. Read [the live cleanup queue](../../../coordination/CLEANUP_TASKS.md), choose the first eligible unclaimed CU item after checking actual dependencies and overlapping write scopes, and claim it with a guarded documentation-only Main commit **before** editing production. Follow the queue's precise status/checkbox protocol, own task checkpoint, branch/PR and Task0032/0039 handover. On a head race re-read and retry or choose another free item; never steal a claim. This narrowly authorized coordination write does not permit direct Main production writes, changes to other entries, or any weakening of qualification or safety. A generic request to search for new cleanup candidates remains read-only. Do not add or execute unapproved candidates.

## Search method

Work from concrete code, not a generic clean-code checklist. Sample headers and implementation bodies by responsibility, and follow each suspicious definition to its real readers/writers. Prefer questions whose answer resolves several follow-ups.

| Lens | Questions |
|---|---|
| Existence | Is there any productive consumer? Is a writer never read? Is a function/flag/config option left behind by a removed feature? Is apparent use only a declaration, comment, test shim, or detached historical reproducer? |
| Ownership | Which class/namespace/translation unit actually owns the responsibility? Is a global or public interface only used internally? Is an implementation detail wrongly exposed as a board/user setting? |
| Duplicate representations | Are addresses, IDs, field sizes, table lengths, limits, units, defaults, conversion formulas or protocol masks defined independently? Can one authoritative typed definition derive the rest? |
| Duplicate behavior | Do two branches, helpers or modules implement the same contract? Identify genuine differences (e.g. timeouts, admission, fault recovery, formatting). Consolidate only if those differences can remain explicit without more complexity. |
| Storage and lifetime | Are constant data in linked SRAM, fixed fields in every instance, dead queue members, redundant histories, spare capacity, copied values or mutually exclusive workspaces unnecessary? Establish lifetime, concurrent readers, interrupt and reentrancy rules. Prefer deletion or derivation over moving needless data to Flash. |
| Types and arithmetic | Does the representation match unit, range, signedness and lifetime? Look for truncation, AVR 16-bit intermediate overflow, repeated argument evaluation, sentinel collisions, wrap-around, narrowing before validation, and stale values. Do not widen hot or stored fields merely for style. |
| Preprocessor and style | Are there two spellings for the same thing (#pragma once vs guards, macros vs constexpr, legacy aliases vs fixed-width types)? Use typed constants/functions where C++ suffices; preserve required preprocessor operands, token pasting, deliberate X-macros and AVR flash address-space access. |
| Hidden coupling | Are menu indices, enum ordinals, array positions, magic numbers, unrelated global flags, or implicit external variables used as a control contract? Prefer an explicit, compact owner and compile-time constraints where possible. |
| Historical naming/documentation | Are names, comments, public declarations, compatibility wrappers or feature flags still describing a removed subsystem? Remove obsolete production claims while retaining pinned historical evidence and actual protocol/EEPROM IDs. |

Investigate call sites and both conditional and generated code for every supported build (RF1000, RF2000, RF2000v2, RF2000-X44; relevant single/dual profiles). Search production, maintained tests and tools. Do not mistake research/archived detached-source artifacts for live consumers; preserve their original pins. A grep over selected files is a preliminary finding, not a whole-tree dead-code proof. Distinguish references in comments, literals, preprocessing, source extraction and evidence hashes. Check code generated by LTO/ELF where resource or timing claims matter.

### Refactoring-Algebra

Use this when a conversion, branch or guard looks out of place. **Which reachable input and machine state would make its removal observable, and which result is required?** An irregularity is a reason to investigate. A neat expression alone proves nothing.

1. Trace one path across its owners. Fix the accepted inputs, units, limits and outputs before simplifying. For motion, follow serial G-code through to the STEP/DIR sequence, including timing, retained state and fault behavior.
2. Write the simplest equivalent rule you expect. Trace conversions into and out of the working representation, including any operation in between. Check AVR widths, rounding, saturation, fractional carry, side effects and interruptible reads. Identify the independent invariant that would make a branch redundant. The branch itself cannot supply that proof.
3. Try to break the rule at a boundary or with a short sequence. A counterexample exposes either a necessary exception or a behavior change that needs its own decision. If the proof is incomplete, keep the path and name the gap. If the intended behavior is unclear, describe the smallest differing case to the owner and ask which output they expect. Passing examples alone cannot establish equivalence.
4. After an authorized simplification, revisit adjacent exceptions that depended on the old representation. Record what a future maintainer can now reason about locally. Keep the existing scope and qualification rules.

See the [worked examples](../../../docs/development-roadmap.md#refactoring-algebra) before treating a historical guard as dead code.

## Mandatory historical contract check (owner instruction, 2026-12-07)

Before proposing or registering **each new cleanup candidate**, check the relevant history in addition to the live code and current cleanup queue. This is a required discovery step, not optional follow-up.

1. Inspect the file/symbol's recent and relevant earlier commits, changed hunks, merged PRs, original task/audit records, owner decisions and regression tests (including their history). Search by previous symbol names when a function has been renamed; follow the substantive change rather than just its latest cosmetic commit. Retrieve prior discussion when relevant and available, but never invent an owner quotation or treat failure to retrieve a chat as proof that no decision exists.
2. Establish what was already changed, why it was changed or intentionally retained, which behavior and edge cases are independently tested, and whether the earlier decision remains binding on the inspected HEAD. A historical implementation may deliberately preserve an asymmetric or seemingly redundant contract. A prior passing test documents behavior; it does not prove that every later fault scenario was tested.
3. Do not reopen an already resolved question or register the same work under a new CU ID. If a concrete new defect, changed prerequisite or previously uncovered contract question warrants further work, isolate that **delta** from the earlier work and preserve the established contract. Link the earlier task/commit/PR and regression evidence, explain exactly what is new, and name the decisive new acceptance question. If the historical intent remains uncertain, say so and keep any behavior-changing proposal subject to explicit owner decision.
4. Record the historical disposition with every candidate in the report and queue entry (or explicitly state which sources were checked and what remains unavailable). Verify that the current code still contains the finding. Do not substitute historical context for the live branch, ownership or CI check.

Calibration: CU-045 initially rediscovered the RF1000-vs.-RF2000-family EEPROM presence/identity question. Task0014 [4f1d8345](https://github.com/Nibbels/Repetier-Firmware/commit/4f1d83452400482364a2bd2c6ed6c0e4cce64dbd) and [1ddafdf4](https://github.com/Nibbels/Repetier-Firmware/commit/1ddafdf43fae8b45723363e9d84f02cd5a260db3) deliberately preserved and tested the family acceptance and exact write sequence; [#158](https://github.com/Nibbels/Repetier-Firmware/pull/158) already localized its constants. Only the distinct, unproved read/write failure question was retained, not another identity cleanup. See [CU-045 reconciliation](https://github.com/Nibbels/Repetier-Firmware/commit/8e23e1d650d48b03cf4866cdad4801020b3f16bc).

## Report format (discovery)

Begin with the inspected commit and current excluded work. For each numbered candidate provide:

- concrete file, symbol, and a short actual-code excerpt or permanent commit link;
- what it does now and why it looks historically redundant;
- observed consumers/ownership and what is still unverified;
- historical disposition with linked prior decisions, changes and regression contracts; the concrete new delta if earlier work touched the same area;
- proposed deletion, consolidation, scoping or representation change (or reason to retain);
- expected benefits: understanding, code size, static SRAM, stack, CPU or qualification complexity; label source-derived estimates separately from linked measurements;
- risks, dependency/write conflicts, effort and priority;
- one decisive acceptance question/test. For a simplification, include the independent invariant or the smallest distinguishing case, and state what remains unproved.

Finish with a compact choice table. Avoid padding the list with trivial stylistic churn or inventing exact savings. Be willing to say there are no further high-value findings. Keep a candidate open if only a subset of callers was reviewed, and do not call a potential defect reproduced unless it was reproduced.

## Implementation and evidence (only when selected)

- Formulate the step's acceptance question and an observable criterion. Pin the predecessor; inventory all live use and independent tests. Use existing regression cases first. Add focused negative/edge cases for actual uncovered risks; preserve prior behavioral assertions and fixture variation. Repair extraction/source pins with an explicit review of what changed, not by weakening the proof.
- Remove independently authorized dead code before replacing active implementations. Prefer a simple common implementation, no compatibility wrappers or abstractions without a live need. Preserve behavior, safety, exact persisted/wire values and physical settings unless the owner explicitly changes the contract.
- Verify all affected board/profile configurations and the required canonical/native/CMake/pair/supplemental linked-image gates. Compare actual Flash, SRAM, stack and relevant ISR/foreground service costs; preserve both recovery margins. Timing claims distinguish measured linked cases, derived upper bounds and untested paths.
- Secure small commits and push to the assigned branch. Keep a concise overwritable resumption at the top of the task-owned checkpoint (goal/open acceptance, qualified reference, secured changes/status, next step). Provide PR number, exact head/test merge, CI/evidence links, unresolved conflicts and required integration checks to Task0032/0039 or the current authorized integrator. A green host replay is not a qualified main or release.
- If discovery surfaces a real safety issue, communicate the finding immediately to the owner and active responsible worker; do not silently implement outside the write scope.

## Calibration examples from the 6–7 Dec 2026 cleanup

- #156: the historical 10 mm mesh capacity was not the actual fixed 20 mm scan stride; derive one capacity from the real grid. Estimated 736–880 B SRAM reduction. Owner explicitly waived old oversized mesh compatibility for this unreleased firmware. Do not treat that authorization as a universal compatibility rule.
- #158: retire unused external EEPROM constants and move required ones to the driver/mesh owner; normalize time arithmetic without widening stored DMS interval; make fixed ScanSettings fields static. Verify linked data, not merely const declarations.
- #162/#166: name wire bits once and remove unused decoded float storage while retaining frame parsing, presence bits, resend and diagnostic contracts.
- #168: share sequential drift/trace workspace after proving mutually exclusive lifetimes; do not conflate it with Task0043 raw DMS history research.
- #171/#173/#183: consolidate genuinely common board defaults, sensor IDs and thermal fault catalogues while preserving distinct board settings, labels, wire/storage values and safety.
- #184/#185: one DRV8711 namespace and current owner; delete unused HAL macros instead of modernizing them. Retain active aliases and legitimate AVR mechanisms.

These are examples, not current work requests. Read the actual integration/PR status before selecting new changes.

## Reusable owner request (reconstructed)

"Suche in der aktuellen Firmware systematisch nach historisch gewachsenen Inkonsistenzen, unnötigen Definitionen, redundanten Implementierungen und falschen Zuständigkeiten. Frage bei jeder Auffälligkeit zuerst, ob sie überhaupt noch benötigt wird. Wenn nein, entfernen; wenn ja, zum fachlichen Eigentümer verschieben und die einfachere, moderne, technisch passende C++-Variante wählen. Prüfe auch unnötigen SRAM/Flash, redundante Datenhaltung und versteckte Abhängigkeiten. Berücksichtige bereits beauftragte und integrierte Arbeiten. Zeige mir zunächst konkrete neue Fundstellen, ihren Nutzen und ihre Risiken als nummerierte Auswahl; ich entscheide, was als Nächstes umgesetzt wird."
