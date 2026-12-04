# Z-scan update — current checkpoint (2026-12-04)

## Authority and current state

The owner authorizes one beta scan, removal of superseded paths, small durable
commits and complete software qualification. This worker continues
`research/zscan-contact-witness` and `update/zscan` / [PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128).
Task0032/0039 remains the sole production integrator on `ai-firmware-review`.
The previous tested merge includes target
`18f79ad84a78be750eadb2295366026fb4eeb90d`; its new CI parallelization changes
no production firmware and is preserved during task-branch synchronization.
No target merge, printer execution or flashing is performed here.

Current owner steering assigns this worker strictly to zScan and the shared
measurement/contact code; another chat owns common UI/general Flash work.
The [exact integer arithmetic candidate](beta-integer-math.md), code checkpoint
`3c859c2f66955235e5b74f04a79b46bbc6eba63b`, is locally verified: first-pass
integer sums in ProbeTrace/Drift and one stable-window mean calculation save
216 B on each of four pinned native probes, with unchanged global SRAM.
All 376 numerical rows, 46 dynamic observation rows and 73 linked Fit outputs
remain byte-identical. The RF2000v2 observed maximum total fit work decreases
23.734%, maximum slice 18.100%, and numerical stack 126 to 124 B. These are
finite observed diagnostic costs, not final-image real-time qualification.
The coherent candidate preserves target `46db48fa8dfacd26385158a315ecdb6a93f34361`
and its tool-motion/settings work. One standard hosted round follows; the
prior hosted result below remains the last completed CI evidence.

The selected scan has one shared point probe for HBS, its thermal correction,
and ZOS: unloaded drift admission, fresh local zero, one compression/unloading
trace, a continuous plateau/line fit, and physical clearance before publication.
The old fine reapproach and seven-point/weighted correction are removed,
including exclusive helpers and controls. ADS1100 stays at 8 SPS/PGA1;
scan XY requests remain capped at 40 mm/s and 500 mm/s² per axis.

Latest tested candidate is `fc5517e0cb3985889b7158346133e6713cd7b1a2`,
merge `9dab26e8c8531e38b1acac39a26a30e1947760b1` on target `18f79ad8`.
Canonical **#1845** and Native **#281** fail all four recovery-image budgets;
Supplemental **#801** passes. All requested canonical host tests pass, and the
46 hosted dynamic observation rows equal the retained cooperative rows.
No compiler integration error or source-cleanliness failure remains.

| Board | Raw probe Flash B | Globals B | Minimum further saving B |
| --- | ---: | ---: | ---: |
| RF1000 | 253596 | 6090 | 156 |
| RF2000 | 259990 | 6054 | 6550 |
| RF2000v2 | 259994 | 6172 | 6554 |
| RF2000-X44 | 255918 | 6069 | 2478 |

Canonical and native map sections agree. RF1000 cannot place the required
whole partitions with both 256-byte margins; the other three already exceed
the boot boundary in the raw probe. The values above are optimistic minima,
not usable recovery-image headroom. Subsequent linked, CMake and pair gates
were skipped because these builds failed, not qualified by local diagnostics.
The [exact current CI record](evidence/beta-fc5517e0-ci.json) and
[retained original artifacts](https://github.com/Nibbels/Repetier-Firmware/tree/0173577f148db0408ff5b0a01e668b959e7e4258/zscan/2026-12-04/beta-fc5517e0)
preserve source/run/artifact identities and hashes. The subsequent checkpoint
update changes documentation and imports only the already-tested target
CI/task files; the Repetier tree remains `5856f7b982e16a90ff82d066f4ca290b2e0335da`.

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

## Remaining completion work — blocked by resources

1. Resolve the measured Flash deficit without changing force/contact criteria,
   compiler flags or either recovery reserve. Scan-only sharing/presentation
   saves 614 B on RF2000v2; another 6554 B is still required at minimum.
2. Keep this worker on scan-local arithmetic and shared measurement costs.
   Complete the [selected exact integer candidate](beta-integer-math.md);
   common UI/general Flash investigation belongs to the separate owner-assigned
   chat. The earlier [UI handover](ui-resource-handover.md) is retained evidence,
   not an active implementation assignment for this worker.
3. Once a candidate fits, finish canonical/native/CMake/pair and exact four-image
   cooperative slice/caller/IRQ stack and foreground-service qualification.
   The current complete local RF2000v2 fit replay passes but its oversized image
   cannot substitute for these gates. Hardware acceptance remains open.
4. Keep PR #128 draft and this checkpoint authoritative. Integration belongs to
   the sole Task0032/0039 production worker. No global CI redesign or general UI
   production rewrite was made by the zScan worker.

The owner's warm load pairs do not calibrate upward stiffness, nozzle residue,
mechanical bandwidth or thermal geometry. The [first-layer budget](first-layer-accuracy-budget.md)
remains an objective. Preserve spatial shape error and scan-to-scan movement
as distinct from a stable correctable common offset. Hardware acceptance is open.
