# UI cleanup: selected CI evidence

## Scope and publication state

This package preserves the matching baseline, the failed intermediate parser
candidate, and—once available—the exact qualified PR #131 merge. It supports the
UI Flash/SRAM acceptance decision, retained renderer tests, source-bound A73
analysis, and the final native/CMake/Arduino pair check. It is not a general
firmware release or hardware qualification. The existing release-proof limits
remain in each original report.

**Template: final qualified artifact identities, final comparison and immutable
archive link must still be filled.** Do not call the failed intermediate image a
qualified candidate, or reuse a cancelled older PR run. Source SHA, tested merge
SHA and original uploaded ZIP digest are separate identities.

The governing archival rule is pinned in `archive-rules.md` and linked from the
manifest. After publishing to `archive/ci-evidence`, the task/audit must link the
exact new archive commit. The preparation script performs no remote writes.

## Selection policy

| Profile | Bytes retained | Reproduction scope |
| --- | --- | --- |
| Canonical pass | Four ELF/HEX/recovery images, maps, symbols, disassemblies, resource/layout evidence, compiler/version/command records, actual copied sketch sources and dependencies, A73, all host text logs and small linked reports | Repeat resource comparison and source-bound A73/linked analyses from their exact Git tools; all required canonical inputs for the final native pair |
| Canonical failure RF1000 | Original summary and empty A73, RF1000 linked/source/layout inputs, host logs, distinct partial linked reports | Reproduce the first unresolved foreground mask and stale UID-size fixture assertion; other failed-board images are deliberately outside scope |
| Baseline native reports | Original summary, CMake summaries, pair/library/readiness reports, native input audits, versions and commands | Preserve existing result and provenance; no claim that discarded baseline object payloads can be recovered |
| Final native pair | All four native images/maps/disassemblies, all audited LTO object and dependency bytes, input audits, CMake summaries and pair/version/build reports | Run the unchanged pair checker, including object-hash validation and negative controls, against the retained final canonical selection |

The canonical build objects and caches are unnecessary for these replays. Actual
copied sketch sources are retained because A73 binds its source reasoning to
those bytes. Git-tracked firmware, test fixtures and analyzer code are linked at
the tested merge. Toolchain/version and input hashes are retained; compiling the
entire firmware again still requires that pinned toolchain and source checkout.

Three very large Task0032 motion traces (`linked-advance-debt.json`,
`linked-z-chain.json`, `joint-chain-window.json`) are excluded from this UI-scoped
package. The manifest records their original member hashes and lengths. Their
absence is not described as retention of a complete motion qualification input
archive. All remaining small original linked reports/logs are retained.

No superseded 46db48fa or 65118364 full reference upload is duplicated. The
matching ac939aee canonical baseline already includes the unrelated microstep
persistence repair. Final target 58d3cee changes proof/tests only relative to that
production baseline; the final source/merge identity is still recorded exactly.

## Original bytes and solid compression

Every selected file retains its original path and exact bytes. Deterministic
tar.xz uses sorted board-related groups, fixed timestamps/permissions and solid
compression. It avoids keeping redundant full original ZIP uploads while
compressing common object/source/disassembly content together.

`manifest.json` distinguishes the original uploaded ZIP's SHA256/length and
artifact/run IDs from the retained tar.xz SHA256/length and every member's
SHA256/length. The original ZIP CRC, exact summary SHA, all original image hashes,
and native object audits are checked before selection. The selected tar.xz bytes
and every retained member are verified again after creation.

Original artifact metadata must match its configured run, source SHA, name, size
and upload digest. The captured job metadata must show the declared completed
outcome. A successful build summary alone cannot promote a later failed,
cancelled or pending workflow into a qualified reference.

The native pair report contains the digest of an intermediate native input ZIP
created before the report itself was bundled. That digest is **not** the uploaded
native artifact's digest. Both are retained without trying to equate them.

## Local operations and final completion

The Python standard-library script has three operations. `pack` reads the pinned
configuration and original downloaded uploads, writes selected tar.xz packages,
copies the reproduction scripts/metadata, and checks their contents. `verify`
repeats all selected-container/member/support-file hash checks. `restore` produces
a ZIP containing the selected original member paths, so the existing analyzers
can read it without modification. The restored ZIP has a new container digest;
its selected members are byte-identical to the originals.

Existing tar.xz files are immutable: `pack` verifies that their complete member
sets and bytes match the requested selection and reuses them without writing.
A changed selection is rejected and needs a different output directory.

The saved input configuration retains the preparation machine's relative paths.
When repacking elsewhere, relocate only input paths (including the comparator
path) to the preserved/downloaded files. `verify` and `restore` need neither the
original uploads nor the old staging directory.

The existing resource comparator runs on the original verified uploads before
selection. Its final JSON is generated only when both configured baseline and
qualified candidate inputs are present. It explicitly separates unpadded Flash,
recovery padding, final Flash and static SRAM; no per-feature additive gain or
global safe-stack reserve is inferred. Repeating it on restored selections gives
the same measurements, while its container provenance fields necessarily name
the newly restored ZIPs.

Once the final successful canonical/native downloads exist, replace their pending
configuration entries with their exact artifact metadata, paths, digests and
success outcomes, retaining `native-pair` for the final native input. Update the
metadata snapshot with final job conclusions and the supplemental run evidence.
Generate the final selection and comparator result, verify every retained byte,
and rerun the unchanged native pair checker on restored final selections. Keep
the new pair report alongside the original report with the new container hashes
clearly distinguished. Source Git SHA and every checked member must remain the
same. Publish the verified selection and record the immutable archive link in
the task/audit only after those checks succeed.

The failure package additionally retains the original canonical and native job
logs, the mask dictionary extracted by `ast.literal_eval` from the exact original
assertion, and a short derived index. An empty failed A73 report stays empty; the
preparation never changes a failed report to success or relaxes an analyzer gate.
