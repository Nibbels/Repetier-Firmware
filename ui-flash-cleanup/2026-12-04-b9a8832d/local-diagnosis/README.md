# Local A73 repair diagnosis — not hosted CI qualification

These are local software diagnoses on the unchanged downloaded d92034ea images.
They are not results of the pending b9a8832d CI run, a new firmware build or a
release qualification. The original failed artifact and its empty A73 member
remain unchanged.

## Identities and actual results

- Tested image merge: `d92034eae9309ce9757d10b96847bebfa9afcf35`.
- Original downloaded upload SHA256:
  `4acf3894fede97542068d27e8eb7142bb5316498f490da7b2937ee1d87a8a7bf`.
- Completed local A73 report SHA256:
  `12f8f8b929e878e16c1261fd448385544c03ef01d68fded17840a81d1d0c2099`.
- Repair source head supplied by the owner:
  `2e3c9b2dc202211f52132e3a39612c922e0d0a3a`.

The two owned A73 analyzer files have the SHA256/Git-blob identities recorded in
`analyzer-file-hashes.json`. Their copied generator bytes are checked against
those hashes. The complete generated report has zero unresolved mask contexts,
zero changed-return-I contexts, closed masked callees and a verified progress
diagnostic on all four boards. The baseline comparison records no loss or
regression of previously true checks and no new diagnostic errors.

The nine following CLIs completed with exit code zero on all four boards. Their
recorded report hashes, byte lengths and actual tool snapshot hashes are checked
before selection. Their original README and manifests retain the exact scope,
input-container distinctions and the successful FIFO retry after a local disk
space failure. `releaseProof` is not promoted.

## Tool provenance

The A73-generation snapshot and the downstream gate snapshot are separate.
Some copied downstream generator files predate the final two analyzer edits;
the following gates consume the completed A73 JSON rather than regenerating it.
Specifically, the copied mask analyzer is an early local alias-fix intermediate,
and the copied progress analyzer is still the d920 version; neither is executed
by the nine following gate CLIs. The other 37 task0034 copies match the original
owner-fetched snapshot.

Eleven directly fetched follow-up scripts/dependencies have one additional
final LF byte in their actual local copies. The stored d920 Git-blob SHA1 is
reproduced after removing exactly that one byte in memory. Those eleven
relationships are independently rechecked during selection; the actual source
files and their SHA256 are preserved unchanged. The supplementary
`provenance-clarification.json` records every file and comparison result.

All actual copied files are retained with their original hashes. An inventory
of copied tools does not imply that every tool was executed or that every copy
matches the new repair commit. No source hash is rewritten to conceal this.

The local runs used NetworkX 3.4.2, as documented by their owners and matching
the canonical dependency. The source snapshots and original manifests remain
available for reproducing the bounded diagnostics with that dependency.

## Compact retention

The full approximately 1.2-MB A73 report and its downstream copy are retained
at their actual paths; their byte identity is checked, and solid compression
shares the repeated content. The baseline comparison, source patches, tool
snapshots, input manifests, eight smaller/full follow-up JSON reports, empty
successful stderr/stdout files and source-prerequisite reports are preserved.

The 12,682,378-byte detailed joint-chain output and the 305,299,955-byte original
advance-debt input are not duplicated for this UI archive. Their complete hashes,
lengths, successful CLI status and the independently hash-verified FIFO input
remain in `validation-summary.json` and `joint-stream-proof.json`. This package
does not claim to be a complete motion-trace archive.

No linked image payload is duplicated. The input/member manifests bind the
original image and source bytes, and those identities are verified against the
original downloaded ZIP during selection. The [separate exact-member comparison](../failure-d920/final-binding.json) now confirms that all binary image payloads match the qualified final reference. The eight differing original maps/listings are retained separately.

The tar.xz is immutable after creation. Its manifest distinguishes the original
upload identity, local report hashes and retained container/member hashes.
