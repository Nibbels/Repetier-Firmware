# RFx000 UI Flash/SRAM cleanup — PR #131 evidence

The final PR source `2e3c9b2dc202211f52132e3a39612c922e0d0a3a`, tested merge
`b9a8832d3b3c13336c20958748b9a6a11ad848a3`, passed the three hosted workflows
against target `58d3cee774b2fbb86f8279124ae70f1d27a68e18`. This is software
qualification for the UI change, not release/hardware qualification or flash
authorization. The original A73 `releaseProof` remains false.

| Hosted workflow | Outcome | Distinct expiring evidence |
| --- | --- | --- |
| [Canonical #1856](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253283010) | Success; host suite and four AVR/recovery builds | Artifact 15803738495; original ZIP SHA256 `b1694474f5b4ed146683f3818b1497d5ddcc25b1243daa7398505ce8c7091cdd` |
| [Native #292](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253283094) | Success; native, CMake and exact-image pair | Artifact 15802644801; original ZIP SHA256 `116b058deb570d0e227549f14b4be3db696e4789e52d2b86980eac65112026f3` |
| [Supplemental #812](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47253282976) | Success; active jobs `archived-linked-costs` and `current-compare-phase-clock` passed | [Captured run and job metadata](canonical/reproduce/ui-final-ci-metadata.json); captured job page has two success and 28 skipped rows. Historical guarded jobs are not counted as executed. |

## What was measured

The comparison uses the matching `ac939aee` reference, which already contains
the independent microstep persistence repair. It verifies linked resource totals
and tool/build inputs, separates raw from recovery-padded Flash, and preserves
the full [original resource comparison](canonical/comparison.json). All boards
retain 256 bytes of layout padding, so raw and padded deltas coincide here.

| Configuration | Raw Flash baseline → final | Change | Static SRAM baseline → final | Change |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 244,662 → 241,296 | −3,366 B | 5,779 → 5,741 | −38 B |
| RF2000 | 251,116 → 247,836 | −3,280 B | 5,743 → 5,709 | −34 B |
| RF2000v2 | 251,120 → 247,838 | −3,282 B | 5,861 → 5,827 | −34 B |
| RF2000-X44 | 246,982 → 243,638 | −3,344 B | 5,758 → 5,724 | −34 B |

These are whole-image differences between exact builds. Named UI symbol groups
can move under LTO; they do not establish additive savings for each feature.
The SRAM measure is static storage before stack use, not a proven global stack
reserve.

## Package map

- [Canonical/native manifest](canonical/manifest.json): original run, source and tested merge, artifact ID, upload SHA256/bytes, selected tar.xz and individual member hashes. Contains the four-board baseline/final sets, both final native/CMake/pair inputs, the first failed candidate's RF1000 linked evidence, and its original failure logs. The baseline native subset retains reports only; final native retains all 200 audited LTO objects.
- [First failure context](canonical/failure-context.tar.xz): the first candidate's unresolved parser interrupt-mask context and stale UID-size fixture, identified separately from its successful host/AVR build summary. Original RF1000 linked inputs are in [the matching subset](canonical/failed-canonical-rf1000.tar.xz).
- [Second failure, d920](failure-d920/README.md): original logs, source-bound identity failure, completed C1/Direct checks, successfully completed native pair and downstream empty-A73 consequences. The [40-member identity binding](failure-d920/final-binding.json) preserves the eight different original maps/listings, while final retained images supply the identical binary bytes. [Independent source/image inventory](reports/final-image-source-identity.json) checks 169 copied sketch members per board, plus firmware and diagnostic members, without treating normalized text as raw equality.
- [Local analyzer repair diagnosis](local-diagnosis/README.md): completed local four-image A73, compared against the baseline, and nine downstream preflights. Clearly separate from hosted CI. Actual source snapshots and their byte-level provenance are included.
- [Final restoration verification](reports/final-restoration-verification.json): original and restored pair report bindings, checker source hashes, resource identities and the successful independent repeat. [Restored pair report](reports/final-restored-native-pair.json) matches the original CI report except for the two expected new ZIP-container digest fields.

## Reproduction and limits

The solid tar.xz files keep the exact original selected member paths and bytes.
The included [preparation and restore tool](canonical/reproduce/prepare.py)
verifies each package and reconstructs selected ZIP inputs for the original
analyzers. Restored containers intentionally have new ZIP hashes; the original
artifact digests remain separately recorded and are never overwritten. Exact
firmware and test source revisions are linked in the canonical manifest.

The restored final Canonical/native selections were actually processed by the
[unchanged six-file pair checker](canonical/reproduce/pair-tools/tools/task0039-compare-builds.py).
It checked four boards, all 200 native object hashes and six negative controls.
The resource comparator independently read the restored final selection: all
124 required members and the four boards' resource/UI-symbol results matched
the original upload. Large unrelated Task0032 motion traces are identified by
hash where relevant and are not duplicated as a general motion evidence archive.

The [package manifest](manifest.json) records every payload's size, SHA256 and
Git blob SHA1. To avoid self-reference, the manifest does not list itself; its
own checksum is recorded in the external upload inventory and task/audit. The
archive commit is assigned by the publisher and linked from the versioned task
record. No PR merge, hardware operation or firmware flash is performed by the
archival tooling.
