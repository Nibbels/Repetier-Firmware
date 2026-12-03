# Retained DMS hardware component checkpoint #1833

[Download component-review-1833.zip](component-review-1833.zip) — 5,983,854 bytes; SHA-256 `627da5f9be81a4e7af3514e3bf5724112223bbeeb25eefbb1cfa56f2abd0e3af`.
The ZIP contains the review paths referenced below and its checked member manifest. This is the component predecessor of the later linked DMS integration.

# Task0032 component checkpoint: TWI/ADS hardware chronology

**Qualified source:** `fe7f67404f78cfec890e10c6156ca2c4e0f094cd`, tree
`8070c8cf9ba6566f60f0b0751c2947441eccea2a`, parent
`30a9a38a402eeb67c8ef6a609b6e3a14420a01b2`.

The exact push is green in all three existing workflows:

| Workflow | Number | Run | Result |
| --- | ---: | --- | --- |
| RFx000 firmware | 1833 | [47173744553](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47173744553) | success |
| RFx000 native AVR candidate | 269 | [47173744470](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47173744470) | success |
| Task0032 simulation checks | 789 | [47173744622](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47173744622) | success |

The two active supplemental jobs succeed; other optional supplemental jobs are
regularly skipped. `provenance/ci.json` preserves the exact queried source/event,
workflow runs, all jobs/steps and artifact metadata. The complete decoded
canonical job log returned by the connector is retained separately. The
unpushed same-tree local preparation commit is not a CI source or result.

## Executed independent comparison

`compare_components.py` compared the two unchanged original #1832/#268 artifact
ZIPs with the downloaded #1833/#269 ZIPs. Every ZIP digest, byte size and source
identity is retained. The result is `COMPONENT_BASELINE_COMPARISON_PASS` in
`comparison-1832-1833.json`:

- **All 40 final firmware/recovery members are byte-identical** within their
  respective canonical/native families. All four boards retain their Flash,
  static SRAM, recovery fields, final images and ELF digests.
- **Complete linked Advance and IRQ board objects are exactly equal.** No case
  field is removed or normalized. This includes all 32 existing foreground
  cases and all 16 existing joint-peripheral cases.
- Transport board fields remain equal after separating only the disassembly
  file hashes. All 16 canonical/native map and disassembly files compare equal
  after the same three explicit temporary-path normalizations already used by
  the predecessor retention. No timing/result data are normalized.
- A73 non-provenance fields, native pair board objects and all CMake
  non-provenance fields are unchanged. The new native pair report names this
  exact source and the actual new canonical artifact SHA256.
- Native input/toolchain audit fields remain equal after separating map and
  object digests. Actual new object bytes match the exported object digests;
  changed intermediate objects are recorded individually. Final images remain
  byte-identical.
- The new actual hosted `host/task0032-twi-peripheral.txt` reports PASS. Its
  unchanged bytes are retained under `original-artifacts/canonical-1833/host/`.

| Board | Flash bytes | Static SRAM bytes | Change from #1832 |
| --- | ---: | ---: | --- |
| RF1000 | 244030 | 5775 | none |
| RF2000 | 250408 | 5739 | none |
| RF2000v2 | 250412 | 5857 | none |
| RF2000-X44 | 246348 | 5754 | none |

The only changed top-level fields in the compared linked Advance/IRQ reports
are the source SHA, source/archive provenance hash and temporary-path-dependent
disassembly hashes. Their exact before/after values are recorded in the
comparison. No hardware acceptance or new firmware execution claim is derived
from an unchanged binary comparison.

## Artifact identity

| Family | Artifact ID | ZIP bytes | Original ZIP SHA256 |
| --- | ---: | ---: | --- |
| canonical | 15761996727 | 41095118 | `1df127a082f202217e85a32015c0873d356b0db53f2095088adb5a7c15bfe7a8` |
| native | 15760472387 | 26808760 | `b331798671e50481af31960c773f9dfea8a9236eee06e9137a462136576cc93f` |

The comparison pins predecessor original ZIP digests
`b5081e4b01a558eebb4e68199d24a2f8fd4f72a533ceb35c16cc088ba9417814`
(canonical #1832) and
`33bc4e17a544e269933fa824f384190e51d7dffd6490fa48f5a7e5b2f2971cf0`
(native #268). Their persistent predecessor retention is archive commit
`39fe575a1f97802bc30f04962a1858850d2e82ac`. The original two new ZIPs are present
beside this review directory's files for immediate reproduction; a compact
retention need not duplicate the unchanged binary members. The comparison
retains each of the 40 member paths, byte counts and SHA256 values.

`captured-artifacts.json` maps 20 retained original report/log/audit members to
their original ZIPs, paths, byte counts and SHA256 values. `source-commit.txt`
is the actual Git commit object; `source-pins.json` identifies all four changed
source files preserved under `source/` directly from that immutable object.

## Scope and next integration

This checkpoint adds the independently directed hardware component model and
its tests. It does **not** yet attach TWI to the continuing linked main/IRQ
replay. Existing foreground cases still stop before their first actual DMS
transaction. The component's timing parameters and strict coincidence guards
are explicit finite-model premises, not demonstrated silicon timing bounds.

The next integration must execute actual status transactions, a separate
result frame, genuine firmware publication and the actual later pressure
consumer on the shared CPU timeline. Existing C-H obligations and independent
arrival/service/E/ECMP bounds remain open. **`releaseProof=false`; FLASH
FORBIDDEN.**
