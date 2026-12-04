# Second UI candidate failure: d92034ea

This separate evidence package leaves the four previously frozen archives
unchanged. Its original canonical upload is artifact 15801540610 from run
47248185570, tested merge `d92034eae9309ce9757d10b96847bebfa9afcf35`, PR source
`474f4ba409894b92f9ae784516b9a78a0e101ce8`. Canonical and native workflows failed;
this candidate is not qualified.

## Primary failure and consequences

`foreground-irq-masks.py` searched for the exact demangled
`heaterClockSnapshot(unsigned int&)` name without admitting the compiler's LTO
clone suffix. The original symbols are:

| Board | Address | Size | Suffix |
| --- | --- | ---: | --- |
| RF1000 | 0x1a198 | 68 bytes | `[clone .lto_priv.626]` |
| RF2000 | 0x2b794 | 68 bytes | none |
| RF2000v2 | 0x2b796 | 68 bytes | none |
| RF2000-X44 | 0x2ea62 | 68 bytes | `[clone .lto_priv.635]` |

The original canonical log records `ValueError: not enough values to unpack`
at that exact-name lookup. The A73 output is empty. Later `advance_service.py`
and `joint-chain-window.py` fail while reading that empty JSON. The native job
completes its native/CMake builds and actual pair check; its later
`task0039-overflow-readiness.py` step fails at the same empty A73 input.

## Successful checks retained separately from the failed job outcome

The original host/four-AVR summary has no build failures. The
`tool-motion-linked.json` report is bound to the same four original ELF,
symbol-table and disassembly digests and contains ten C1/Direct-start cases
(2/3/3/2 per board) plus four reset cases. Its log records success for each board.
Its finite regression scope and `releaseProof=false` are retained.

The native job log contains the complete successful pair report: all four
boards resolve every application difference, and all six negative controls
are present. The derived JSON removes only the per-line job timestamps; it is
explicitly a log extraction, not a purported downloaded native artifact member.
The native artifact itself need not be downloaded solely to preserve this
secondary empty-A73 failure. Original artifact/run metadata are retained.

## Minimum retention and pending image identity

The small solid tar.xz contains both original job logs, original summary and
empty A73, all four original symbol tables and verification files, selected UI
host logs, original completed linked logs, the original tool-motion report,
artifact/job metadata and derived clock-function excerpts. Every one of the
four 68-byte clock-function instruction sequences is checked against its
original ELF before the excerpt is accepted.

The original ELF/HEX/recovery images and complete disassemblies are not duplicated
in this package. **That omission remains conditional** until the final qualified
canonical reference is available. `bind-final` checks all 40 recorded image,
map, symbol, disassembly, recovery and compiled HAL-source members against it.
The comparison produces a separate exact-identity report; it never changes the
small failure archive. If any member differs, `bind-final` can read the original
failed upload and preserve only those differing files in a separate tar.xz.
Thus temporary build paths in a map do not trigger duplicate ELF/HEX images.
No path normalization, hash rewriting or blanket exception is applied: identical
members come from the final reference; every differing original member remains
byte-exact in the supplement. The report distinguishes full-member identity,
binary-image identity and complete reconstruction of the original member set.
Do not discard the original failed upload until reconstruction is complete. No
failed image is declared qualified simply because the analyzer repair changes
only test code.

`select.py` uses the adjacent archive-preparation helper and the existing UI
resource comparator. Its `pack` operation is reproducible and refuses changed
bytes in an already-created tar.xz. `bind-final` requires the final SHA, uploaded
ZIP digest and run/artifact IDs. The final reference's completed CI metadata
still supplies the qualification outcome; byte equality alone does not.

Original ZIP/member hashes and the selected tar.xz hashes are distinguished in
`retained/manifest.json`. The source of the failed analyzer remains pinned to
the tested Git merge. No firmware source or test was modified by this archival
work, and no existing frozen archive was rewritten.
