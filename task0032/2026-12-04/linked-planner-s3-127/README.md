# S3.127 — checked G1 planner/refill retention

**Completed qualification:** exact push #1841/#277/#797, all successful on attempt 1. The final retained ZIP is 23,932,510 bytes, SHA256 `374e574186a4b1996a18c093adfdc60b3028bc935e5d020c0081cf4a80bdf874`. It contains 954 hashed members, 739 source files bound through 30 Git trees, and eight complete exact retained-source G1 reproductions. All forty reference image/recovery files were reread and are identical. The full old board objects remain exact after removing only `jointPlannerCases`.

The ZIP is stored as three ordered binary parts. `package-parts.json` records their exact identities; `reassemble.py` verifies each part and the resulting ZIP, refusing to replace a different existing ZIP. The scripts and provenance inside the reconstructed package are unchanged. This is selected retained evidence, distinct from either original GitHub artifact ZIP.


## Identity and status contract

The candidate is `2b028d46959d7bb91225b1bfb8d568a9c2476af3`, tree
`3c5f0d3341571b53ee6330981abb813e40f7fc0d`, with direct parent
`54202ab990b8ed54ae1b440774de795df60168f3` (qualified S3.126).
Expected exact-push runs are canonical **#1841 / 47224528650**, native/CMake/pair
**#277 / 47224528594**, and supplemental **#797 / 47224528626**, each attempt 1.
A script or source inventory alone does not establish successful CI. Original
completed run/job/step metadata and matching artifact digests are mandatory.

The qualified predecessor ZIP is `linked-commands-s3-126.zip`, SHA256
`f60b16bc76826e26cb095e26728ba386bdc59afde03337e9065ccbe13b600365`, retained
at archive commit `51b1f6083e3861b4e36f6597b1268b11a3eb5295`, path
`task0032/2026-12-03/linked-commands-s3-126`. Its source is exactly
`54202ab990b8ed54ae1b440774de795df60168f3`, runs #1837/#273/#793 attempt 1.

The actual Git source selection contains **739 files** and is bound through
**30 raw Git tree objects**, the complete commit object, every selected blob
SHA-1 and SHA256, file mode and byte count. These counts were derived from the
published commit, not a worktree estimate. All 113 locally reviewed replay
source fingerprints are checked against the captured Git blobs. Firmware,
`research`, and the instruction-interpreter subtree remain exact.

`build_retention.py` without finalization produces only
`STAGED_EXACT_CI_REPRODUCTION_REQUIRED`. A final ZIP is emitted only after all
eight complete new case objects reproduce from the retained exact source and
byte-identical canonical images. `verify_retained.py` rejects unfinished
packages unless the explicit `--allow-staged` mode is used; that mode returns a
STAGED status and cannot imply complete reproduction. The generated manifest
and verification records determine completion. `releaseProof` always remains
false; this is a finite software evidence increment, not a release.

## Exact comparison and independent audit

`compare_s3_127.py` requires both original canonical/native ZIP pairs, original
CI resources for the qualified predecessor and candidate, the predecessor
comparison, the actual expected run identities and both immutable image
reference ZIPs. It checks all 40 final image/recovery files by reading bytes
from the predecessor, candidate and references: 24 canonical and 16 native.

Only `jointPlannerCases` may be removed from a candidate Advance board. Every
older complete board object must then match exactly, including all eight
foreground, four peripheral, five DMS, two TX and two command/ACK cases and the
ECMP arithmetic proof. No timing, stack, scope or witness field is normalized.
Only already-declared temporary build paths in map/disassembly and native
provenance text receive the preserved comparison treatment. Each original raw
member digest remains recorded. A73/P0, IRQ, transport, native/CMake/library/pair
and resource/recovery reports remain part of the complete comparison.

The independent `comparison/audit_planner.py` reconstructs all 93 prepared
profile bytes and eight energy periods without importing the candidate model
or observer. It checks parser input, actual preflight return, queue publication,
activation, own versus inclusive CPU cycles, physical X steps, retirement,
logical E preservation and complete ACK wire frames on all four boards in
ASCII and Binary V2. Fifteen deliberate raw-report mutations must reject.
Its six semantic functions are AST-identical to the independently frozen
review. Only the command-line/path adapter differs. Original review files and
the original local report are retained unchanged in separate directories.

The actual append is one eight-step X-only G1 at observed queue occupancy one,
during a three-segment prepared X/E prefix. The new G1 steps occur after ACK
wire completion; concurrent prefix motion and ACK work are separate witnesses.
This does not prove sustained refill, host E-field admission, full or wrapped
queues, general planner arrivals, global stack bounds or global deadlines.

## Contents and provenance

- `provenance/` retains original CI responses, expected runs, commit/tree bytes,
  selected-source inventory and identities of locally supplied review inputs.
- `original-artifacts/` retains raw selected report members and both original
  supplemental ZIPs. This package itself is not an original GitHub artifact.
- `comparison/` retains the exact comparator, unchanged support helpers, the
  portable independent raw auditor and complete comparison output.
- `baseline/` retains the predecessor manifest, CI and comparison.
- `source/` and `source-pins.json` retain all 739 selected exact Git blobs.
- `local-diagnosis/` and `independent-review/prior/` preserve original local
  results and the frozen independent review. `ci-raw-audit.json` and
  `source-transfer.json` are separate freshly checked records.
- `reproduction/planner.json` exists only after the eight full retained-source
  case objects reproduce exactly; case-object hashes are insufficient alone
  and are recorded only after complete canonical JSON equality.
- `manifest.json` hashes every other package member, with its own hash
  explicitly excluded. Archive checksum and original artifact checksums refer
  to their respective actual byte containers, never a reconstructed stand-in.

## Portable workflow

The scripts take explicit filesystem paths. Their semantic checks do not use
the original scratch directory. Python assertions must be enabled. CPU replay
uses the captured interpreter and the same AVR ELF/DWARF inspection dependency
as the original linked suite; no firmware rebuild or device is involved.

The following describes the evidence workflow and its required inputs.
Supply actual downloaded original artifacts and completed CI metadata before
staging. No owner command is prescribed. The immutable
canonical image reference is the selected #1825 ZIP with SHA256
`220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`;
the native selected #261 reference SHA256 is
`e6977ffb0e3604945596b7d84c930a965038f216ba020eb0ab1040762d86563a`.
Every used canonical ELF is also bound to the exact source's raw reports;
matching an archive label alone is insufficient.

Für den Originalvergleich bekommt `compare_s3_127.py` die beiden alten und
beiden neuen Original-ZIPs, alte und neue CI-Metadaten, den alten Vergleich,
die gepinnten erwarteten Runs und beide dauerhaften Image-ZIPs. Die Ausgabe
ist `comparison.json`.

`build_retention.py` bekommt anschließend den exakten Git-Objektbestand, das
CI-Verzeichnis, den Vergleich, die erwarteten Runs, den qualifizierten
Vorgänger-ZIP, die lokalen Eingabeidentitäten sowie beide neuen Original-ZIPs.
Sein Stagingziel ist ein ausdrücklich angegebenes Paketverzeichnis.

Aus diesem Paket führt `replay_retained.py` die Fallmenge `planner` mit der
dauerhaften kanonischen Image-ZIP aus und schreibt `reproduction-planner.json`.
Erst danach verwendet der Builder zusätzlich dieses Reproduktionsergebnis
und seine explizite Finalisierungsoption für `linked-planner-s3-127.zip`.

`verify_retained.py` prüft abschließend diesen ZIP mit dem Vorgänger und beiden
Image-ZIPs erneut und schreibt `verification.json`. Alle Dateipfade werden
explizit über die im jeweiligen Skript beschriebenen Argumente übergeben.

The standalone raw auditor can also recheck the original local report against
the retained source with explicit paths. Its full output must equal the frozen
review result; this is a raw-data audit and does not replace CPU reproduction.

Für die unabhängige lokale Rohdatenwiederholung erhält
`comparison/audit_planner.py` den unveränderten Bericht unter
`local-diagnosis/planner-final-local.json`, das erfasste `source`-Verzeichnis
und einen separaten Ausgabepfad für `independent-local-audit.json`.

All replay source bytes and the pins file are checked before and after the
CPU run. Canonical and native reference image bytes are reread by the offline
verifier when the two optional image paths are supplied. Without them its
output distinguishes recorded original comparison identities from new image
reads. The retained predecessor ZIP enables another complete old-board and
native-report comparison; the output records whether that optional reread
actually occurred. The root integration worker alone publishes or pushes the
resulting archive.
