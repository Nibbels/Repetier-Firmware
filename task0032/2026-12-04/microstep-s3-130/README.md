# S3.130 — qualified field-only microstep persistence

Exact firmware commit `651183640c70504711ed20f7461d340f3c19f332` passed push
[Canonical #1849](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242095722),
[Native/CMake/pair #285](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242095792)
and [Supplemental #805](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47242095783),
all attempt 1. The complete canonical and native jobs took 17:45 and 18:04.
Canonical discovery was initially empty during an independently reported Actions
incident; its run was created at 01:17:10Z. Empty discovery was never classified
as a failed test. The later documentation-only `ac939aee` revision requires its
own explicit qualification/transfer record; this package does not relabel 651.

The repair persists only changed steps/mm, physical driver mode and Z manual jog
fields against complete committed blocks. It preserves unrelated temporary
Advance and other live overrides. Complete actual-source UI/owner/Session tests
passed **306 executed cases plus 38 explicit absent-tool cases**: 174 retained
tool-motion cases and 132 additional microstep cases. Driver programming and
external mesh transport remain explicit host-fixture adapters, not hardware tests.

## Exact artifact and source retention

Original canonical ZIP SHA256 is
`7e8e48543ef912b447003dccb21ed304932e9539405ed926c6610e13551e4a2e`
(52,756,770 bytes); original native ZIP SHA256 is
`8b0b0a3e0b11d108e3d8288b0e07f8b9b277a1e594136f57cbbdffeaf66e4e26`
(26,924,447 bytes). Their sizes/digests match GitHub artifact metadata. Both
summaries use the exact 651 SHA, include all four boards and have empty failure
arrays. The native pair report names the exact canonical ZIP and resolves all
four board differences; Arduino-core extracted members are zero.

Every original ZIP member has its byte size and SHA256 in
`original-artifact-members.json`. Selected bytes retain all final ELF/HEX/recovery
images, maps, symbols, disassembly, host logs, complete linked reports, verification,
resource, P0/IRQ, CMake and pair results. Full canonical/native job logs and whole
Supplemental ZIPs are preserved. This is a selected evidence package, not either
original ZIP container. The complete **807-file source tree** is bound to the
actual Git commit plus 30 raw tree objects; every source blob is checked.

`verify_retained.py` checks member/source identities and complete reproduction.
`reproduce_direct.py` reconstructs only local Git metadata and repeats the linked
Direct/cache test without compiling firmware. **The full original report was
reproduced exactly: ten Direct cases and four cache/reset cases total across the
four boards.** No report fields were removed or normalized. The independent
`linked-followups/verify_followups.py` binds every reported ELF/map/image hash,
126 linked source inputs and the added proof-report inputs to retained bytes.

## Resource and stack costs against qualified S3.129

Reference is `46db48fa8dfacd26385158a315ecdb6a93f34361`,
[retained S3.129 evidence](https://github.com/Nibbels/Repetier-Firmware/blob/9436d1a14f8945ed1bfce6667856c09220a84606/task0032/2026-12-04/tool-motion-s3-129/README.md).

| Board | Raw Flash | Delta | Static SRAM | Delta | Recovery padding | Boot-boundary free | UI microstep local stack |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 244662 | +360 | 5779 | 0 | 256 | 9034 | 49 -> 78 |
| RF2000 | 251116 | +420 | 5743 | 0 | 256 | 2580 | 54 -> 85 |
| RF2000v2 | 251120 | +420 | 5861 | 0 | 256 | 2576 | 54 -> 85 |
| RF2000-X44 | 246982 | +360 | 5758 | 0 | 256 | 6714 | 49 -> 78 |

All values are bytes. The linked UI frame includes the inlined microstep owner;
`persist` remains 11 bytes. Both required 256-byte recovery gates pass. The full
existing foreground diagnostic peaks stay 1427/1501/1501/1495 bytes and conditional
interrupt allowance stays 131 bytes. Conditional free bytes remain
855/817/699/808. Reviewed global free bytes remain null. The increased cold UI
frame therefore does not increase that existing diagnostic worst chain; this is
not a global stack or hardware safety proof. Full old/new numeric fields and
conditional IRQ changes are retained in `audit.json`, with original raw reports.

## Narrow linked follow-ups

`linked-followups/` retains the exact vector21 checker, positive reports on both
S3.129 and S3.130 images, and the three already executed negative controls.
Deleting a mandatory POP, enabling interrupts inside the body, and bypassing the
first epilogue POP are all rejected. The unmodified original negative-control
script records its original scratch paths; reproduction must point those paths
at the retained checker, parser source and S3.129 reference images linked above.
Its claim is only a universal **65-cycle E-vector entry separation** under the
recorded linked premises, independent of OCR freshness. It is not a calibrated
cooldown/service claim.

The separate `fresh-epoch-rearm-651` script, JSON and reasoning establish only
the stated induction step **after an already fresh compare**, within a
continuously eligible epoch. Its linked `L+C` values are
5508/6087/6087/5642, all below 16320; sample-through-W1C is at most 7 cycles,
below the new equality's earliest 65 cycles. All original admission and epoch
premises are retained. First arming, reset, reactivation and earlier latent
matches remain unproved. Its `qualifiedArchiveSha256` is the internal A73 input
archive identity from the qualified reports, not the downloadable canonical ZIP
container digest above.

The patch, tests and narrow follow-ups do not close general E arrivals/service/
mechanical lag, workload admission, global stack or Task0032 C-H obligations.
`releaseProof=false`; no flashing or release authorization.
