# Maintained transcript assertion proposal (review only, 2026-12-08)

[CU-065 task](../../CU-065.md). The source literals remain those in [mesh-text-proposal.diff](mesh-text-proposal.diff) (+357 nominal bytes). This additional diff targets existing maintained test fixtures; it is **not applied to Repetier or tests**. The private 71+71-case handler replay is already saved separately and remains useful for proposed-reference/overflow/no-support branches. Do not replace existing motion, storage, pressure, boot, recovery, or admission assertions with the transcript witness.

## Exact hunk preflight

Main `00f266028ca7b6709f8cacea373ffa5442799df5`; active CU-051 #224 `c2dffce686df4802bac78b7c510eb060a3dc31ae` (still exclusive production). Every one of the 23 old blocks occurs exactly once in both actual source files. Generated ordinary unified diff against Main, independently reconstructed both outputs from its old/new hunk text, compared against direct literal/anchor application, then reversed direct edits byte-for-byte. No CU-051 admission or shared fixture change is overwritten. This is a source comparison, not a compilation of the full modified maintained tests.

| File | Main Git blob | CU-051 Git blob | Exact edited blocks | Diff hunks | Added lines net |
|---|---|---|---:|---:|---:|
| tests/z-offset-scan.cpp | `59673eb840be701976c341a52b0375d9441fe5ac` | `ec4842ecf359da43e7922dad8631c3c0699f1201` | 13 | 8 | 89 |
| tests/bed-mesh.cpp | `0143fff7b8176cb4a76457453266dc83dc82fbd0` | `0143fff7b8176cb4a76457453266dc83dc82fbd0` | 10 | 6 | 38 |

### Local helper check, not full replay

Compiled the exact proposed Com capture helper in isolation using local GCC 14.2.0, C++11/O2/Wall/Wextra/Werror/UBSan and float-cast-overflow, with six directed checks: uint8 mesh indices and 0.75 rate, signed16 force values, signed32 scan travel value, Error: spacing, signed correction with precision 4 and completion ordering, zero correction. PASS. Negative control duplicate completion rejected with assertion / exit 134. Local network access to GitHub unavailable (DNS); the full existing test files and dependencies were not compiled. Retain the canonical actual-source and linked tests after production window; do not infer whole-test success from helper compilation.

### Specific maintained oracle deltas

- ZOS: frozen exact strings for invalid X/Y, rejected legacy P/R, missing profile (including Error: spacing), accepted resolved X/Y and fractional S, both invalid rate boundaries (-1, 101) and M3900-only skipped status. Check typed LCD line identities/order, exactly one preparation hint on valid entry, no correction/success on unsuccessful completion, signed reported correction and four decimals when actual successful scan finishes. Numerical expectation uses the known fixture geometry/seed, not the new message or BedMesh result itself. The modeled numeric formatter is not a byte-accurate AVR replacement; existing communication-format and wire contracts stay.
- Bed mesh: count relevant completed human lines and last line in real format-10 profile lifecycle. Erased selector with legacy bytes present, valid Off, first selection of empty measured slot, corrupt CRC reload/boot and selector corruption, transport failure injected at selector and profile header (must take terminal path without false recommissioning hint), exact M3902 OK/ERROR and rejection. Existing byte preservation, no-write, CRC, state and admission assertions unchanged. The stub of meshTransferFault is deliberately silent; this asserts absence of a false *profile* hint, not absence of production terminal diagnostics.
- The unchanged runner still covers the established scan variants, profile power cuts, pressure and timing scenarios; after actual integration run canonical host tests and all four linked AVR/Native/CMake/pair/supplemental gates. Both patches are review artifacts only. Re-evaluate current CU-027/CU-059/Task0043 and CU-051 state before applying.

### One shared wording consistency question

Read-only check found the identical old load/filament hint in HeatBedScan::initialize, Main blob `b9ec46d99471b7b4e0b5f3eb2456e9b376e156fb`, active CU-051 blob `492d2e15c803b67eb1c0e9f767c0421e9403bbb6`; both have the same literal. The user asked for consistent English. Propose the same existing-line-only replacement there: "Scan: Keep the hotend unloaded. Relieve filament tension; allow DMS readings to settle." No new call, no changes to HBS admission or pressure algorithm. This is **not** included in the 11 currently staged production literal occurrences or the maintained transcript patch. Requires separate narrow scope confirmation by 0032 because #224 also owns HBS admission and its replay. If selected, add a corresponding HBS hint witness without altering existing assertions, and remeasure rather than assuming linker pooling.
