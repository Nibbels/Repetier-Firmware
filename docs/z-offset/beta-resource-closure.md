# Beta scan: resource diagnosis and cooperative fit correction

The later [exact integer arithmetic change](beta-integer-math.md) saves another
216 B on each of four controlled native probes, without changing global SRAM.
That source comparison and its linked timing evidence are retained separately;
the [current checkpoint](update-checkpoint.md) owns the latest hosted status.
The original integer candidate (`9c5f23cd`) exceeded all four recovery-image
budgets in [Canonical #1848 and Native #284](evidence/beta-f8487a0-ci.json).
The latest composition with the UI changes and the approved command retirements
fits RF1000 and X44. See the [four-stage comparison](evidence/beta-ui-retirements-comparison.json)
for the RF2000 and RF2000v2 deficits and the individual savings on all boards.

## Hosted result of the preceding round

Candidate `fc5517e0cb3985889b7158346133e6713cd7b1a2`, tested merge
`9dab26e8c8531e38b1acac39a26a30e1947760b1` on target `18f79ad8`, has passing
canonical host checks and Supplemental #801. Canonical #1845 and Native #281
fail the four recovery-image resource gates. The exact
[CI/resource record](evidence/beta-fc5517e0-ci.json) and
[original archived artifacts](https://github.com/Nibbels/Repetier-Firmware/tree/0173577f148db0408ff5b0a01e668b959e7e4258/zscan/2026-12-04/beta-fc5517e0)
are retained. Canonical/native map sections agree:

| Board | Raw Flash B | Globals B | Minimum remaining saving B |
| --- | ---: | ---: | ---: |
| RF1000 | 253596 | 6090 | 156 |
| RF2000 | 259990 | 6054 | 6550 |
| RF2000v2 | 259994 | 6172 | 6554 |
| RF2000-X44 | 255918 | 6069 | 2478 |

The RF1000 raw probe is below the boot boundary, but no whole-partition layout
with both recovery margins fits. The other three raw probes already exceed
the boot boundary. Linked/CMake/pair follow-ups are skipped, not passed. The
following local attribution explains the selected repairs and remaining cost;
it does not override the hosted failure.

## Inspected predecessor

The e5a27ade candidate still failed the canonical #1843 and native #279 Flash gates.
The retained native hole-free probes require at least these savings before the
same two 256-byte recovery margins can fit:

| Board | Raw probe Flash B | Minimum saving B |
| --- | ---: | ---: |
| RF1000 | 254234 | 794 |
| RF2000 | 260604 | 7164 |
| RF2000v2 | 260608 | 7168 |
| RF2000-X44 | 256558 | 3118 |

These failed probes are not deployable images. Linked recovery partition
placement may need more than the optimistic minimum. Compiler flags, reserve
sizes, physical acceptance and protection thresholds are unchanged.

A preserved local diagnostic ELF of the same e5a27ade source was built with
the pinned AVR 7.3 compiler and native LTO16 hole-free probe. The ordinary size
guard still failed; the diagnostic retained the resulting ELF only for symbol
and instruction analysis. Its RF2000v2 ELF SHA256 is
`bf26b11d72600637ffcc0d1f1de541b7328eb63c8c21e20220980b58ac3a2e39`.
It is not a successful canonical qualification.

The actual new pressure-analysis symbols total 5884 bytes: fit 2100,
regression 602, residual loss 316, candidate comparison 462, coordinate readers 188,
drift record/evaluate 1732, trace append 484. The required 7168-byte saving exceeds
all of those symbols together. The already-shared code contains no duplicated
complete fitter or unretired previous probing executor; another noinline-only
pressure patch cannot credibly close the whole deficit. A broader justified
resource disposition remains necessary.

## Shared caller bodies and complete cooperative diagnostic

The ordinary/thermal HBS retry homing, baseline and two thermal-clearance
steps now share their identical bodies with an explicit next phase. ZOS X/Y
neighborhood selection shares one axis-aware body of the unchanged support
algorithm. No phase, movement, parameter, limit or acquisition rule is removed.
Existing HBS/ZOS caller and geometry tests pass on the combined source.

On the same RF2000v2 probe link, neighborhood sharing saves 324 B and HBS
sharing saves 252 B, for 576 B together. Broad phase outlining was measured
and rejected: +796 B for all phases, +38 B for temperature checks, and only
40 B saved for the two tick functions. These are not shipping alternatives.

The complete cooperative source plus selected sharing uses 260220 B raw
Flash and 6172 B globals in the local RF2000v2 probe. This is a net 388 B
Flash saving and +44 B globals against e5. Cooperative continuation costs
188 B Flash and 44 B globals in this comparison. The optimistic remaining
Flash deficit including both recovery margins is still **6780 B**.
This retained probe remains oversized and is not a successful firmware build.

Exact linked attribution on this d3af35b5 diagnostic is:

| Group | d3 bytes | e5 bytes |
| --- | ---: | ---: |
| Numerical fit, including begin/advance and shared kernels | 3778 | 3668 |
| Drift record/evaluate | 1732 | 1732 |
| Trace admission | 476 | 484 |
| Isolated pressure-analysis subtotal | 5986 | 5884 |
| Named ScanProbe methods | 3730 | 3666 |
| ScanPressure measurement/wait wrappers | 1094 | 1094 |
| Raw-reading service and pressure-failure report | 756 | 756 |
| Dispatcher plus newly outlined HBS/neighborhood helpers | 9542 | 10102 |

These are linked symbol groups, not independently measured causal feature
deltas. The dispatcher includes existing scan lifecycle work. Its own symbol
shrinks by 1856 B, but the extracted helpers occupy 1296 B; attributing all
1856 B as a saving would double-count the outlining. Shared soft-float runtime
is used elsewhere and is not charged wholesale to zScan.

## Reduced scan presentation

The owner requested fewer scan display messages. The two thermal-soak phases
now show one fixed `Heat soak; wait` message instead of the previous
`Heating...%3u[s]` countdown. The old renderer and its tests are recoverable
from parent d3af35b5; checkpoint 024b4855 pins the exact presentation change. Both existing 600-second timing gates remain unchanged. The redundant
serial `Z-offset scan started` line is removed; the initial free-hotend hint,
drift/heater waits, fault reasons, final correction, screw advice and explicit
`mesh not saved` outcome remain.

A fresh RF2000v2 native LTO16 probe of source
`024b48551965609ac01bc946588afcd9bad16589` uses **259994 B raw Flash and 6172 B globals**. This saves another **226 B**
without a static SRAM change: **614 B total saved against e5**. The remaining
optimistic deficit including both recovery reserves is **6554 B**. ELF SHA256:
`38352e9bdc7f05dac0f8d81a9217f67d5bbc4abd82ba4018741e82490c84a768`.
The [compact resource record](evidence/beta-message-resources.json) binds the
changed source hashes. The size guard still fails. This is diagnostic evidence,
not a deployable image.

The current scope cannot recover the remaining deficit through scan wording
alone. The [UI resource handover](ui-resource-handover.md) records the larger
measured renderer/menu block and the bounded next investigation.

## Selected correction for foreground service

The previous complete fit is one uninterrupted foreground interval. Linked
execution and the final exact-image service/stack evidence are owned by the
companion linked-fit report. The mathematical search is now cooperative:

1. `beginFit(epoch)` seals an eligible trace and returns Pending.
2. The first `advanceFit(epoch, result)` performs normalization and affine/null
   competitor setup.
3. Each subsequent advance evaluates exactly one interior candidate, followed
   by exactly one boundary candidate per advance. Candidate order is unchanged.
4. A final advance performs ambiguity, strict support, range and publication
   checks. Pending or failure leaves the caller's result untouched.

There is one solver. No callback pumps services from inside its arithmetic,
and no ISR executes fit arithmetic. The caller must return through the normal
foreground dispatcher between advances and retain independent cancellation,
freshness and overload checks. Physical clearance still precedes fitting.

The trace is sealed once analysis starts. Appending after sealing invalidates
it. Reset/new begin invalidate the old epoch and discard analysis. A repeated
begin on the same pending epoch does not restart progress. A stale advance
returns Invalid without changing the new epoch's state. A repeated advance
after Ready deterministically republishes the same final fit; failed fits stay
failed. Capture status Incomplete through OutOfRange keep their existing
numeric values 0..7; the new internal Pending status is 8.

Explicit work storage is 43 AVR bytes: one 16-byte best candidate, six 4-byte
scalars and three control bytes. No union overlays capture state. The host
ProbeTrace object grows 112→156 bytes due to host padding. Actual AVR globals,
call frames, admitted IRQ nesting and complete-image reserve still require
the resulting firmware qualification.

At n=24, at most 43 advances are required: one setup, 20 interior candidates,
21 boundaries and one final publication. At n=5 the corresponding count is 5.
This bound is a source-work bound, not an asserted CPU deadline.

## Executed numerical and invalidation checks

The existing 376 independent-reference cases still identify 364 and reject 12.
The complete textual fit rows are byte-identical to the preceding synchronous
source, including every reported unrounded coordinate, baseline, slope and
SSE. Row SHA256:
`5b8d04325593f35cc24a8d60b1b5261e3a704a5adbdbc5bfa514eae1f775f56a`.
Input payload SHA256:
`8fa57e5719012682d67f6f910a9a56be93eaf377b1598744b0caacc4df70d745`.

The source-bound header comparison is against predecessor SHA256
`9acd35e9bb14aab1496eef1dc1b46fb811d9561140a8a820cd885bb8d1dd990b`.
The cooperative header at this test point has SHA256
`797aae09bb7dbd13b68dd250444934976cfc268743a04b8f296064a5d6dcb2f5`.

The C++ test interrupts every one of 43 possible pending slice boundaries.
It checks unchanged output, idempotent start, stale epoch, append invalidation,
reset/new capture, and terminal republishing. Existing averaging extrema,
drift/chronology/range/overflow and constant/affine/tensile rejection checks
continue to pass. The test-only synchronous driver uses the same begin/advance
API and has no separate numerical path.

These are local diagnostics. Full caller/dynamic tests, exact four-image
Flash/SRAM/recovery/native-pair qualification and final linked service/stack
measurements remain separate gates; no hardware accuracy or acceptance is
claimed here.
