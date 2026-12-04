# Z-scan update — current checkpoint (2026-12-04)

## Authority and current state

The owner authorizes one beta scan, removal of superseded paths, small durable
commits and complete software qualification. This worker continues
`research/zscan-contact-witness` and `update/zscan` / [PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128).
Task0032/0039 remains the sole production integrator on `ai-firmware-review`.
The inspected target remains `2b028d46959d7bb91225b1bfb8d568a9c2476af3`.
No target merge, printer execution or flashing is performed here.

The selected scan has one shared point probe for HBS, its thermal correction,
and ZOS: unloaded drift admission, fresh local zero, one compression/unloading
trace, a continuous plateau/line fit, and physical clearance before publication.
The old fine reapproach and seven-point/weighted correction are removed,
including exclusive helpers and controls. ADS1100 stays at 8 SPS/PGA1;
scan XY requests remain capped at 40 mm/s and 500 mm/s² per axis.

Latest hosted candidate `e5a27ade14a45f4289fc020970804571b5ea122e` fixes the
C++ access issue and passes the host tests. Canonical #1843 and Native #279
still fail all four Flash budgets; Supplemental #799 passes. RF2000v2 needs
at least 7168 B saving including both recovery margins. Earlier 8808 B figures
belong to the first failed beta, not this source.

The exact-source local diagnostic exposed a 2,532,050-cycle / 158.253 ms
synchronous fit. [Cooperative checkpoint 66cfda51](https://github.com/Nibbels/Repetier-Firmware/commit/66cfda5129dd002c25e84d3708071ba62ce9fd0e)
replaces it with at most 43 bounded advances through the normal foreground.
Candidate order, arithmetic and all 376 numerical rows are unchanged. A
separate Fit phase keeps raw protection and cancellation active. New actual
caller tests interrupt cancellation, sensor fault, overload and reset after
several fit yields without publication or another move.

Ordinary/thermal recovery and X/Y neighborhood bodies are now shared. Together
these save 576 B in the RF2000v2 diagnostic. The complete cooperative source
at d3af35b5 uses 260220 B raw Flash and 6172 B globals. The subsequent
[024b4855 presentation checkpoint](https://github.com/Nibbels/Repetier-Firmware/commit/024b48551965609ac01bc946588afcd9bad16589)
replaces the scan-only countdown with a static thermal-soak hint and removes
one redundant startup line. Both 600-second waits are unchanged and verified
by elapsed-time assertions. The fresh local RF2000v2 probe uses **259994 B raw
Flash and 6172 B globals**: net **-614 B Flash, +44 B globals** versus e5. It
still needs at least **6554 B** Flash saving to admit both margins. This local
oversized probe is not a qualified firmware image.

The current actual-source HBS 32+11 and ZOS 28+2×100 reuse fixtures, cadence 144 pairs
and 46 dynamic cases pass. The current dynamic record publishes 696/1436
points, completes 15/46 selected runs and has no accepted force-free point;
maximum accepted absolute geometric error remains 1.171875 µm. Changed
foreground/aperture timing changes noisy sample sequences; the previous 697
point count remains historical, not relabeled. The quiet-range case completes
100/100. These selected synthetic cases establish no hardware accuracy or
population reliability estimate.

Current detailed evidence: [implementation](beta-scan-implementation.md),
[resource diagnosis](beta-resource-closure.md), [linked fit service](beta-fit-service.md),
[caller/dynamic comparison](beta-cooperative-callers.md),
[retirement map](beta-retired-paths.md). Preserve their refusal cases and limits.

## Qualified predecessor and preserved history

The previous qualified candidate is
`bc7f925f306b07f089607f56139d8043d3101ff7`, target
`f4e2f5566666cbe6bb83874c8d60dc592aaea031`.
Canonical [#1830](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47122726383),
Native/CMake/Pair [#266](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47122726475)
and Supplemental [#786](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47122726390)
passed on tested merge `c6989e52535cd021bd58a8f471a959b9b924f0d9`.
Head and tested merge had identical complete trees; actual image/artifact
bindings are in [the integration audit](evidence/scan-integration-bc7f925f.json).

Target synchronization `647b722f` carries exact nonoverlapping target
`7c4f5c6064f1130f30f4ba297d42db8ba93c0558` workflow/task/proof blobs.
It added no production source change. Refresh the live target before final
qualification and preserve the sole production owner's newer work.

The complete pre-beta checkpoint, branch dispositions, old resource table
and experiment index remain at
[f2c70a17/update-checkpoint.md](https://github.com/Nibbels/Repetier-Firmware/blob/f2c70a173cc5186cf20e2c9fce387f1e788d15aa/docs/z-offset/update-checkpoint.md).
The [hinge second opinion](hinge-fit-research.md), [Community comparison](community-scan-comparison.md),
[pressure-window evidence](pressure-window-research.md) and actual retained
archives are historical evidence, not tests of the new beta.
[Retirement decisions and coverage transfer](beta-retired-paths.md) pin rollback
and deleted source blobs. No branch deletion is implied.

## Remaining completion work

1. Finish the exact resulting-image cooperative slice/caller/IRQ stack and
   foreground service qualification. Complete local RF2000v2 fit replay and
   conditional stack/cycle evidence are retained, but the inspected images
   fail their Flash budget and cannot substitute for four-image qualification.
2. Resolve the measured Flash deficit without changing force/contact criteria,
   compiler flags or either recovery reserve. Scan-only sharing is already
   measured; the new pressure analysis contains no second solver or old probe.
3. Submit the coherent candidate to the existing canonical, native/CMake/pair
   and supplemental checks; inspect exact resulting source/image identities,
   resources and failures before marking the beta ready for integration.
4. The owner prioritizes a [bounded common UI resource investigation](ui-resource-handover.md)
   over further scan-message micro-cuts. Measure concrete formatter/menu
   savings; the large UI subtotal is not a promise of removable bytes.
5. Keep PR #128 and this checkpoint authoritative. Integration belongs to the
   sole Task0032/0039 production worker. No global CI redesign is part of zScan.

The owner's warm load pairs do not calibrate upward stiffness, nozzle residue,
mechanical bandwidth or thermal geometry. The [first-layer budget](first-layer-accuracy-budget.md)
remains an objective. Preserve spatial shape error and scan-to-scan movement
as distinct from a stable correctable common offset. Hardware acceptance is open.
