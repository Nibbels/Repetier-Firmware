# Qualified S3.126 archive — checked commands and ACK publication

Source `54202ab990b8ed54ae1b440774de795df60168f3` is fully qualified by exact push #1837/#273/#793, all attempt 1. This archive preserves 954 hashed members, 736 source files cryptographically bound to the exact Git tree, eight complete retained-source command reproductions and an independent raw-data audit with ten rejected corruptions. All 40 final image/recovery reference members were separately read and found byte-identical; complete older board objects remain exact.

The ordered binary parts reconstruct `linked-commands-s3-126.zip` (21,318,312 bytes), SHA256 `f60b16bc76826e26cb095e26728ba386bdc59afde03337e9065ccbe13b600365`.

Run `python3 reassemble.py` in this directory, extract the ZIP, then use its retained verification and reproduction tools as described below. `verification.json` reports the completed offline audit; `reproduction-commands.json` records actual fresh instruction execution from the retained exact source. They are distinct operations. `releaseProof=false` remains binding.

# S3.126 — retained actual command and ACK chronology

Source: `54202ab990b8ed54ae1b440774de795df60168f3` on `ai-firmware-review`.
Tree: `6bb89b146ec332a2014c90998095a044b0ea14f0`.
Qualified predecessor: `7c4f5c6064f1130f30f4ba297d42db8ba93c0558` (S3.125).
Production firmware and the selected instruction interpreter are unchanged.
This reconstruction retains selected original CI evidence and exact Git source;
it is not an original GitHub artifact ZIP. `releaseProof=false` remains binding.

## Qualification identities and completion rules

| Family | Actual run identity | Required coverage |
| --- | --- | --- |
| [Canonical](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47215329457) | #1837 | Host tests and four canonical AVR images with linked reports |
| [Native](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47215329718) | #273 | Four native recovery images, CMake and exact canonical/native pair |
| [Supplemental](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47215330120) | #793 | Existing linked-cost and compare-phase-clock checks |

The table identifies observed runs and does not by itself assert their success.
`provenance/ci.json` preserves the original exact-source push resources, jobs,
steps and artifact metadata. The separately captured `expected-runs.json`
pins the accepted run, number and attempt for all three families. Staging and
finalization reject missing, unsuccessful, mismatched or incomplete required
CI. Any supplied original logs and earlier attempt records remain in provenance.

The package has two explicit stages. A staged directory has
`finalSourceReproductionComplete=false` and cannot pass normal verification.
Only a finalized ZIP with that flag true and complete eight-case reproduction
records can pass. Neither stage establishes release or hardware qualification.

The qualified S3.125 package is retained at archive commit
[`10ba11b04485bff6089f9d6142f5b575414e5687`](https://github.com/Nibbels/Repetier-Firmware/blob/10ba11b04485bff6089f9d6142f5b575414e5687/task0032/2026-12-03/linked-tx-s3-125/README.md),
ZIP SHA256 `19aef3e5d864e02ea0aa91eb06c33082e52f27d017d213278e152660a657f893`.
Its source, three successful CI families, original artifact digests and complete
comparison are checked independently before being used as the new baseline.

## Finite result being qualified

Each of four linked images executes checked numbered G21 commands in both
ASCII and Binary V2. Each case observes twelve actual command lifecycles,
75 ACK bytes, queue admission, ACK intent, once-only complete span publication,
pending clearance, dispatch, return and retirement. The observer remains passive.
UDR acceptance, software ring retirement and completed wire frames are distinct
events. Exact original source and raw reports retain every timestamp and field.

The cases contain physical primary STEP, physical E STEP and actual RX read
completions strictly inside individual transmitting UART frames. This closes
the missing finite pulse/TX overlap in the earlier seeded TX drain. It does not
establish sustained throughput or a worst-case response bound.

ACK/UDRE execution also overlaps active TWI transaction spans, including
firmware-held waits. All eight cases have zero intersections between UART
frames and the recorded individual received-DMS-byte intervals. Transaction
overlap must not be relabeled as byte overlap. One completed thermal pass,
watchdog renewal, DMS publication and the actual later pressure consumer are
preserved. The reported totals of 432 primary slots and 640 E rises are not
independently recounted from absent complete global edge arrays; present
overlap windows are reconstructed directly.

The independent standard-library auditor imports no replay model. It rebuilds
the eight lifecycle/wire/overlap observations from raw fields and rejects ten
deliberate corruptions. Prior and takeover reviews, their exact source pins,
the pre-CI local report, and the independently repeated audit are retained
separately from original CI and exact retained-source reproduction.

## Preservation and integrity

The original-artifact comparator reads all 24 canonical and 16 native final
image/recovery members from old and new original ZIPs, then reads all 40
immutable reference members separately. All corresponding bytes must match.
It also preserves resource/recovery margins, IRQ, transport, A73/P0, native
pair, inventories and CMake evidence under the existing provenance/path rules.

Every complete older Advance board object remains exact after removing only
`jointCommandCases`. This preserves all older foreground, peripherals, DMS,
seeded TX, automatic-fade arithmetic and other fields. No observed timing or
result is normalized. The source tree and raw Git commit are pinned; all
selected sources are captured from immutable Git objects, including complete
firmware, tools, tests, research and required documentation. Retained raw Git
tree objects bind every selected source blob through the exact root tree.
The same selection rule as S3.125 is used; new command files increase its count.

All retained member names, byte lengths and SHA256 hashes are in
`manifest.json`. `original-members.json` maps selected evidence back to its
original CI artifact member. Original uploaded artifact sizes and digests
remain distinct from this reconstructed ZIP and from internal pre-audit ZIPs.
The manifest excludes only its own self-hash.

## Reproduction and verification interface

`compare_s3_126.py` requires the original old/new canonical/native artifacts,
both immutable reference-image ZIPs, exact-source original CI captures,
the qualified S3.125 comparison, and separately observed expected run IDs.
Its only added-board-field exemption is `jointCommandCases`.

`build_retention.py` defaults to its neighboring `comparison.json`,
`expected-runs.json`, `local-inputs.json`, the parent directory's
`Repetier-Firmware` and `ci-s3-126`, and its own `package` subdirectory.
The `--baseline-package` argument is always required. Explicit `--repo`,
`--ci-dir`, `--comparison`, `--expected-runs-json`, `--local-inputs-json`,
`--canonical-zip`, `--native-zip` and `--package` override the preparation
locations. Supplemental original ZIPs are resolved uniquely by the provider
artifact size and SHA256 within `--ci-dir`; names are not trusted as identity.
The `--finalize` flag additionally requires `--reproduction` (default
`reproduction-commands.json`) and creates `--out` (default
`linked-commands-s3-126.zip`). The source and CI checks run before a staged
package is replaced. Final ZIP member timestamps are fixed reconstruction
metadata, not original artifact timestamps.

`replay_retained.py` accepts the staged `--package`, the immutable canonical
ZIP via `--images`, and an `--out` record. It re-executes all eight complete
command cases from captured sources and requires exact equality to the
original canonical report, without removing fields. It validates source pins
before and after execution and records actual image/driver/report bindings.

`verify_retained.py` accepts a directory or ZIP via `--package`, optional
`--predecessor`, optional `--canonical-images` and `--native-images`, and
`--out`. With the pinned predecessor it rereads the complete old board and
native reports. With both reference ZIPs it actually reads all 40 image
members. Those checks are counted separately from recorded comparison claims.
The diagnostic `--allow-staged` option never reports a finalized package PASS.
Verification runs independent raw audits and all ten mutants but no new CPU
replay, firmware build, network operation or hardware test.

The immutable reference ZIPs remain:

- [Canonical #1825](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip), SHA256 `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.
- [Native #261](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/native-261/selected.zip), SHA256 `e6977ffb0e3604945596b7d84c930a965038f216ba020eb0ab1040762d86563a`.

## Remaining obligations

Actual planner admission/refill, sustained representative 20000 RX bytes/s,
queue/TX backpressure and recovery, independent FIFO/E arrival and service
envelopes, maximum signed backlog/age/mechanical lag, active compensation,
arbitrary sensor/electrical timing, global hardware-order coverage, final
rates/groups and all Task0032 C–H obligations remain open. The finite G21
cases do not add planned moves. Hardware acceptance and flashing remain
unauthorized; downstream task order and waiting state are unchanged.
