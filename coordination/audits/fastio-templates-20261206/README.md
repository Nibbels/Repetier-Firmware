# FastIO templates — current checkpoint

1. **Goal / remaining acceptance:** replace historical DIO token-pasting and GPIO macro interface with zero-runtime C++11 pin types. All production call sites are migrated; preserve each electrical operation, immediate STEP operands, register ownership, IRQ scope and linked timing. The complete candidate still requires the canonical four AVR builds, native/CMake/pair and supplemental gates, and a linked timing/resource comparison. No blanket masking or hardware action.
2. **Last qualified reference:** no qualified integration claim for this task yet. Branch started at integration 3ae48fca2840e1dd7b30f5824fa358820f119447, stacked on pin-identity PR #159 (initial 5fcc257c5d0e736101392c97cdb1966913e6bff5; reconciled 5b91f935e1586699ec205b5452c5427046b2d468). Intermediate core evidence: #2073 / #509 / #1029, tested merge ae88bb1747331ec461189e20483e740b996fd12e. Four AVR builds and linked vector audits passed; supplemental #1029 green. Canonical red solely because new host probe triggered GCC -Werror=int-in-bool-context; native pair gate red. Not full qualification.
3. **Secured source candidate:** bc77a21daa4e77979ff3707dbad9686d1af9d4ba. Removed all temporary adapters, migrated direct GPIO, STEP, guardedRise, LCD, DRV8711, EEPROM key input and corresponding host replays. Exact final FastIO blob a621bf08b7c62436e295b249f3b13b6a70d7cfc1: 175 physical lines (wc -l), 86 specializations, no DIO mapping macros. The warning in the new test is corrected in 8b2e8e82d7e041be842f3a8e5a788ca9316fd4e6. Independent local host replay using that exact header and the old map extracted from artifact 16012981786 passed 86 pins x 256 byte patterns x 8 operations = 176128 operations, including all 15 invalid pin numbers rejected at compile time. No production AVR-GCC linked claim for the final candidate.
4. **Next / blocker:** #155 advanced ai-firmware-review to 098b95d1238919071d9abb8734904c4ddfa607c9 during the work; #159 and stacked draft #160 are currently not mergeable. No new exact-candidate PR run was created. Task0032/0039 owns integration and #159 reconciliation; do not resolve those same write areas in parallel or merge the stacked predecessor twice. Once #159 lands, synchronize #160 against the actual integrated tree preserving #155/#157/#158/#151 changes, verify the resulting diff and source pins, run mandatory checks, inspect AVR instruction comparison (774 functions), assess linked ISR/STEP/serial/shared-port timing and compare resources. Only then qualify/offer #160 for integration. Optional PORTJ cooler concurrency issue is a separate ownership witness/repair, not silently changed here.

## Design

- ATmega2560 PIN/DDRx/PORTx consecutive data-space registers are represented by one port base and one bit, with no instantiated data table or runtime dispatch. Each GPIO primitive is always inlined. The immediate I/O address is calculated from data-space PORT address minus 0x20. Low-I/O bit instructions are possible for A–G; the extended ports H/J/K/L still require RMW for writes. No implied atomicity, no new mask or pin toggling semantics.
- Missing GPIO numbers (70–79, 87–89, -1) have no specialization. Configuration-only role selectors remain compile-time selections. ADC channel IDs are not GPIO IDs.
- STEP uses typed immediate operands with compile-time address-domain assertion; original assembly sequence remains unchanged. GuardedRise retains its pointer/mask implementation and receives the same register address and mask. LCD and DRV8711 retain explicit ownership guards; no global IRQ policy change. Instruction scheduling may change even if source behavior is preserved.
- The previous audit's Clang probe was only isolated evidence, not pinned AVR-GCC linked qualification. Retain the canonical AVR 7.3.0 compiler and LTO policy.
- Tests: tests/fastio-template.py independently specifies the physical mapping, exhaustive host MMIO operations, invalid pins, absence of legacy production GPIO macros, and actual avr-libc/GCC object-code probes. It is discovered by canonical CI. Existing behavioral assertions retained in adapted fixtures. The historical docs/gpio-audit marker inventory was not rewritten; if reused for this architecture, it needs to recognize the typed register access rather than old PINx macro expansion.
- Source proof bindings: bc77a21 updates three full SHA256 bindings in refill-arrival, five Git blob bindings in slow-E and two full ZMotion SHA256 bindings in joint-chain. Eight narrow StepExecutor/HAL proof spans checked byte-identical. Linked timing results are not reused.

## Reproducible intermediate resource evidence

Compare #159 tested merge 41044ebe3330529e74d99361ab9d10d60e66371e (run [#2071](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47708607941), artifact 16012981786) against initial template-core tested merge ae88bb1747331ec461189e20483e740b996fd12e (run [#2073](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47708971401), artifact 16013075222). Both artifacts' summary.json contain four linked target builds; this is a comparison of two unqualified PR images, not the final migration.

| Board | Flash before | Flash core | Delta | SRAM before / core |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 219626 | 219624 | -2 | 4599 / 4599 |
| RF2000 | 226446 | 226444 | -2 | 4713 / 4713 |
| RF2000v2 | 226438 | 226436 | -2 | 4733 / 4733 |
| RF2000-X44 | 222166 | 222164 | -2 | 4604 / 4604 |

The core comparison still included forwarding macros. The final candidate has none. Local MMIO replay checks the exact final header against old DIO pin/port/DDR register identities and all 256 register patterns; it is not a measurement of linked AVR instruction cycles, nor a claim that the full revised host suite passes.

## Commit trail

- edd5a5ee92ccfcb967877dc8d9759f92415022bb: typed mapping/core and staged adapters.
- 77ef488b4fcee512da18bed89273f40e73af6829: independent host/AVR probe.
- f756aed95740b0f083638c69773cfd0bda1f6268: reconcile #159 updates.
- 924ebae1b2d61c6c092dc12aa95c8949dbe3c81c: migrate production callers and host fixtures; remove adapters.
- 8b2e8e82d7e041be842f3a8e5a788ca9316fd4e6: migrate remaining EEPROM GPIO and fix probe warning.
- bc77a21daa4e77979ff3707dbad9686d1af9d4ba: reconcile source proof bindings.
