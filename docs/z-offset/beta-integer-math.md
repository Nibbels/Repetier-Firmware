# Exact integer arithmetic in the shared scan measurement

## Scope and selected change

The owner assigns this worker to zScan, the bed-mesh scan and their shared
measurement/contact implementation. Common UI and general Flash work belong
to a separate worker. This change touches only `PressureMeasurement.h` and
the successful-window branch of `ScanProbe.cpp`.

The selected beta already uses a shared point probe for HBS, its thermal
correction and ZOS. It contains no square root or trigonometric operation.
The retained RF2000v2 reference ELF has one 140-byte `sqrt`/`sqrtf` section,
required by geometry/settings callers outside the scan. Its soft-float
arithmetic sections likewise have other live callers. Removing a scan call
therefore saves its callsite/work, not an entire mathematics library.

Three exact changes are selected:

1. `ProbeTrace` retains coordinate differences, measured knots, pressure
   differences and the first regression sums as integers. It converts each
   completed sum once, while preserving the original division and
   normalization order. Both regression passes clamp the measured-knot hinge
   in integer arithmetic. Setup chooses the pressure scale as an integer.
2. `Drift` accumulates eight relative times and raw bin means as integers.
   Their means are converted once. The pressure anchor is unnecessary;
   the centered second pass, slope calculation and threshold stay unchanged.
3. `ScanPressure::measure` obtains the stable window once and reuses its
   stored mean. It previously computed the same integer division twice.

No alternate fitter, persistent cache, state field, approximation or new
acceptance threshold is introduced. Loss evaluation, continuous interior
knots, candidate order, ambiguity rejection, support, physical clearance,
cooperative yields and fault/cancellation handling retain their contracts.

## Why the arithmetic is exact

An admitted trace contains at most 24 strictly ordered signed-16 Z positions.
The reversed coordinate differences and measured-knot hinge values lie in
`[0, 65535]`; pressure differences lie in `[-65535, 65535]`. Every first-pass
partial sum is therefore bounded by `24 * 65535 = 1572840 < 2^21`.
Those integers and all original integer-valued binary32 additions are exact.
Converting the completed integer sum gives the same floating-point value.
The existing separate mean divisions and pressure normalization retain their
order. The signed-32 coordinate subtraction precedes the unsigned-16 cast;
`depth > knot` guards the unsigned subtraction on AVR. Continuous interior
knots remain floating-point in the candidate/loss path.

For Drift, eight unsigned-16 relative times sum to at most 524280. Eight raw
signed-16 bin means sum to `[-262144, 262136]`. Both are exact in binary32,
as are the previous anchor-relative sums. Division by eight produces exact
multiples of one eighth. Thus `(y - anchor) - (mean - anchor)` and `y - mean`
give the same centered values throughout the complete signed-16 domain.
The original published `anchor + centeredMean` is the same raw mean before
the unchanged signed-16 truncation. Timestamp modulo arithmetic, second-pass
products/accumulation, final division and floating slope threshold retain
their order and values. This proof covers arbitrary unsigned-16 offsets;
it does not assume every bin offset passes the newest-span guard.

## Controlled comparison on the prior integrated scan source

Baseline source is `272159530a4e9060f2f0b7e3ae3b37b8f595136c`, whose
production tree is identical to tested candidate `fc5517e0` / merge `9dab26e8`.
The local candidate changes only the two scan files above. Both builds use
the pinned AVR GCC 7.3.0, unchanged native build/link settings, 16 recovery
LTO partitions and a fixed source epoch. The raw size guard still fails;
these are diagnostic links, not qualified recovery images.

| RF2000v2 measurement | Before | After | Change |
| --- | ---: | ---: | ---: |
| Raw Flash bytes | 259994 | 259778 | -216 |
| Global SRAM bytes | 6172 | 6172 | 0 |
| SRAM before stack bytes | 2020 | 2020 | 0 |

The integer-sum changes alone save 182 Flash bytes. Reusing the stable-window
mean saves a further 34 bytes in this comparison. The candidate still needs
at least 6338 bytes below its raw size to admit both required 256-byte
recovery margins; actual partition placement can need more. This number
belongs to the pinned comparison baseline, before later target changes.

The same controlled native probe saves exactly 216 Flash bytes on each of
the other boards, with unchanged global SRAM:

| Board | Before raw Flash B | After raw Flash B | Globals B |
| --- | ---: | ---: | ---: |
| RF1000 | 253596 | 253380 | 6090 |
| RF2000 | 259990 | 259774 | 6054 |
| RF2000v2 | 259994 | 259778 | 6172 |
| RF2000-X44 | 255918 | 255702 | 6069 |

RF1000 passes only the raw boot-boundary guard in this diagnostic; partition
placement and both recovery margins still require the normal verifier.
The other three raw images remain oversized. Fresh standard CI on the later
integration target is a separate measurement, not a relabeling of this table.

Reference ELF SHA256:
`38352e9bdc7f05dac0f8d81a9217f67d5bbc4abd82ba4018741e82490c84a768`.
Candidate ELF SHA256:
`efc83c57b432c9d14b930a346132ffd069f1d7e335ee32edd076c263007e0575`.
The candidate's 177-file production manifest SHA256 is
`29a8c7ce8c313748a9b274d9dd905273a4f956f635a022827680c224adb7312a`.

## Numerical and caller evidence

The 376 complete numerical oracle rows are byte-identical to the pinned
baseline: SHA256
`5b8d04325593f35cc24a8d60b1b5261e3a704a5adbdbc5bfa514eae1f775f56a`.
The cases already include full coordinate spans, signed pressure deltas
above 65000, capacity 24 and clustered suffixes with small variance.

The supplemental actual-header Drift comparison passes 2524314 direct
evaluations and 526034 public record calls. All 2086664 reached regression
traces have bit-identical timestamp mean, centered coordinates/pressures,
running covariance/variance, raw mean and float slope. It covers all signed
bin anchors, ring positions, full extrema, wrapping, stale/gapped/invalid
chronology and the inclusive +/-500 threshold. A value just above 500 is
still rejected even if the exposed integer slope truncates to 500. Undefined
behavior and float-cast-overflow sanitizers report no fault. This is finite
host evidence supporting the domain proof, not an AVR or hardware claim.

The normal pressure suite, 21 beta probe cases plus 96 landing/preload
controls, HBS 32 cases plus 11 traverse controls, ZOS 28 cases plus two
100-point reuse runs, and 144 cadence pairs pass. All 46 complete dynamic
observation rows match the retained cooperative run byte for byte:
`ade5e74558b45a2b0c7e5b4b85ffbded527f778789d63586eaff24e625072e4e`.
They retain 696 accepted of 1436 requested diagnostic points, 15 completed
runs, zero force-free accepted points and 1.171875 micrometres maximum
accepted geometric error. These selected synthetic cases establish no
printer-population reliability or hardware accuracy claim.

The [compact comparison record](evidence/beta-integer-math-local.json) and
[reproducible Drift comparison archive](../../research/scan-integer-equivalence.zip)
retain hashes and the independent checks. The archive is research evidence;
it does not add another shipping implementation or a mandatory CI matrix.

## Fresh linked fitter comparison

All 73 finite fixtures pass on the actual candidate ELF after fresh DWARF,
entry-digest and production-callsite review. The complete 22-byte published
Fit result, status, and every cooperative phase/index/status trace match the
reference. Existing register/zero-register, capture/global immutability and
pending/rejected-output checks also pass.

| Observed RF2000v2 numerical cost | Before | After | Change |
| --- | ---: | ---: | ---: |
| Maximum total cycles | 2536025 | 1934116 | -23.734% |
| Maximum single advance cycles | 122374 | 100224 | -18.100% |
| Maximum single advance at 16 MHz | 7.648375 ms | 6.264 ms | -1.384375 ms |
| Stack bytes including numerical entry return | 126 | 124 | -2 |
| Longest compiler SP-update mask | 2 cycles | 2 cycles | 0 |

These are maxima among the 73 observed inputs, not an all-input WCET bound,
whole-foreground stack claim, or interrupt/peripheral service qualification.
The old one-image conditional bound is not transferred to this image.

The routine sizes explain the entire 216-byte image delta: the fit functions
shrink from 3778 to 3680 bytes (-98), Drift evaluation from 874 to 790 (-84),
and stable measurement from 584 to 550 (-34). The latter now contains exactly
one signed division call. ProbeTrace/Drift object sizes and persistent fields
are unchanged. The retained linked result/ABI/comparison are in
[the detailed evidence record](evidence/beta-integer-math-local.json).
The [linked replay reproduction archive](../../research/scan-integer-linked-replay.zip)
contains the reviewed DWARF/callsite inventory and portable replay/comparison
drivers; their path-selection adaptation was made after the successful run
and does not change the execution algorithm. Its SHA256 is
`b4eb442a8bf6f97030bf8ee01dcfb1b0a91d71a6cb266a1e723d0107a187df3e`.

## Qualification still required

The synchronized candidate `7fdea0ae6319c55da97736986eab6fe8cda74ed0` includes
target `46db48fa8dfacd26385158a315ecdb6a93f34361`. A separate exact-source
local native probe of that clean tree records the following current sizes:

| Board | Raw Flash B | Globals B | Minimum further saving B |
| --- | ---: | ---: | ---: |
| RF1000 | 253918 | 6094 | 478 |
| RF2000 | 260314 | 6058 | 6874 |
| RF2000v2 | 260318 | 6176 | 6878 |
| RF2000-X44 | 256242 | 6073 | 2802 |

These [local raw-probe observations](evidence/beta-integer-integrated-local.json)
are now confirmed by Canonical #1848 and Native #284 on tested merge
`9c5f23cd603193350962782979e24016fbfb18f2`, candidate
`f8487a0b397c6981b037661c7bde835914862282`; both hosted builds fail the
recovery-image budgets. The newer target contributes 538/540 raw Flash
bytes and four global SRAM bytes relative to the controlled comparison source;
the scan-only saving remains the independently measured 216 bytes per board.
All four remain short of the raw ceiling after both required margins; the
other three also exceed the boot boundary before adding margins.

The controlled ELF pair, maps and source/compile records are retained at
[archive checkpoint 40db9af0](https://github.com/Nibbels/Repetier-Firmware/tree/40db9af0954640131b2fe9fb9d39bdb6127e417f/zscan/2026-12-04/beta-integer-7fdea0ae).
Their archive SHA256 is
`16c77950ea332b8c093d256722bbf5ad801a68ac6727a26eb7246ebda138ac6b`.
They retain the controlled pre-synchronization image identities explicitly.

The [hosted record](evidence/beta-f8487a0-ci.json) preserves exact sources,
runs and artifact hashes. All requested canonical host tests and source
cleanliness pass; all 46 dynamic rows retain the hash above. Supplemental
#804 succeeds with two passed jobs and 46 conditional skips. The post-build
linked/CMake/pair gates were not run after the resource failure.

PR #130's parallel replay changes are already in this candidate and match
the corresponding files on newer target `6511836`; this is not a missing
workflow integration. The [current combined candidate](update-checkpoint.md) incorporates this
EEPROM change and the qualified UI cleanup on target `58d3cee7`.
The Flash deficit and final-image service/IRQ/stack qualification remain open.
No target merge or printer execution is authorized by this diagnostic.
