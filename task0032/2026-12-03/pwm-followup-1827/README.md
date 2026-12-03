# PWM follow-up #1827 / Native #263 — retained evidence

Source commit: `ab8eeb9e8eed3b7279deab52a5ff08c0d545579a` on
`Nibbels/Repetier-Firmware`, compared with qualified integration
`75b8538e3a94385f75a7a55375e0eec4e54f1fd5` (#1825 / #261).

## Result and retained scope

The independent comparison found all eight final ELFs and 32 image/recovery
files byte-identical **within each build family**. All 24 nested RX cases,
12 RX controls, all other movement board objects, old IRQ fields and substantive
A73/P0 results are unchanged. Only the additive PWM sample-state diagnostics
extend the IRQ report. Their conditional edge-cost body values are
1098 / 1221 / 1221 / 1155 cycles for RF1000 / RF2000 / RF2000v2 / X44.
This is development evidence, with `releaseProof=false`, no global admission
or hardware-loss claim, and no permission to flash.

The package contains exact selected report members from the original hosted
artifacts, the original independent comparison script and report, the decoded
canonical job log and exact PWM test excerpt, native/CMake/pair reports,
immutable diagnostic source files, a minimal diagnostic input archive, and a
portable hash/reference verifier. The manifest identifies each origin and hash.

The PWM host test was run inside the canonical A73 step; its output was not a
separate artifact member. The retained log is the connector's decoded GitHub job
log response for successful job 144266329050, and the excerpt preserves the
relevant original timestamped lines. It reports 42120 partial-bit checks,
23 branch/skip cases and 12 rejected-prerequisite mutations, PASS.

## Originals, subsets and the minimal diagnostic input

This ZIP is a **new retention package**, not an original GitHub Actions artifact.
Entries below `original-artifacts/` are byte-for-byte copies of the named original
artifact members. `provenance/` contains decoded API responses and a decoded log,
not an original artifact ZIP. `comparison/` is the independent local audit.

`diagnostic/pwm-input.zip` is a separately constructed subset, not the original
canonical ZIP or the original intermediate A73 input ZIP. It contains the exact
#1827 summary, verification, disassembly, symbols and complete captured sketch
source set for each board: 167 `.h`/`.cpp`/`.ino` members per board. Keeping the
complete captured source set preserves the diagnostic's negative writer and
ownership guards; it does not omit unrelated source names to make those guards
pass. No final ELF, firmware HEX or intermediate object is copied into this
minimal input.

The minimal input reproduces vector 22 using the retained diagnostic source and
the independent unrefined Timer3-wrap prerequisite. The reproduction entry point
is `reproduce-pwm.py`; it reruns the maintained self-test and the IRQ analyzer with
constant propagation plus the sample-state option, then compares the **entire
vector-22 object** against the hosted #1827 result. It deliberately omits the
Timer1-own-budget option, whose unrelated diagnostic needs ELF data. Its input ZIP
digest consequently differs from the original hosted analysis-input digest.
NetworkX 3.4.2 was the canonical CI dependency; local reproduction records its
actual version and whether it matches. This does not rebuild or qualify firmware.

`verify-retained.py` verifies all declared package/input hashes. Its optional
canonical/native reference arguments also verify the unchanged image mappings
against either the original #1825/#261 artifact ZIP or the selected retained ZIP.
The original full comparison script remains unchanged under `comparison/`.
It records its original local paths and requires all four original full ZIPs to
repeat that complete audit, including intermediate object-byte checks. Those
large objects are not duplicated here; their observed hash differences remain
in the report and the original native-input-audit members.

## Unchanged images reused from the prior immutable archive

Repository archive commit: `ff08330b064b40742c76e99fb52977b72a6799d5`.

| Family | Reference ZIP in that commit | Reference selected-ZIP SHA256 |
|---|---|---|
| Canonical #1825 | `task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip` | `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0` |
| Native #261 | `task0032/2026-12-03/push-evidence-1825/native-261/selected.zip` | `e6977ffb0e3604945596b7d84c930a965038f216ba020eb0ab1040762d86563a` |

The manifest maps every current unchanged ELF/image/recovery member to its exact
reference member and SHA256. These byte-identical images are intentionally not
stored twice. Canonical and native images are not claimed byte-identical to one
another; the native pair report retains the separately resolved relocation and
startup differences.

## Differences that remain visible

Raw map/disassembly hashes changed with temporary build paths and LTO object
names. The comparison proved equality after the three explicitly recorded path
normalizations. All eight final ELF files were compared **without normalization**.
Each native input audit records 50 differing intermediate `.o` hashes; their
source dependencies and toolchain fields are identical and final binaries match.
The package does not claim the intermediate objects are byte-identical.

Source/archive identity metadata changes are retained. The canonical original
download ZIP digest, intermediate A73 input digest, minimal diagnostic ZIP digest,
native original download digest and native pre-comparison input digest describe
different ZIPs. They must not be substituted for each other. In particular,
`build-comparison.json.nativeSha256` names the internal pre-comparison native ZIP,
not the final uploaded native artifact ZIP containing that report.

The retained manifest lists exact run URLs, artifact IDs, original archive hashes,
original-member provenance, input/source hashes, and the independent report hash.
The separate packaging manifest describes the newly constructed outer ZIP.
