# Z-scan update — current checkpoint (2026-12-04)

## Authority and current state

The owner assigns this worker to zScan, the bed-mesh scan and shared
pressure/contact calculations. Another chat owns common UI/general Flash
optimization. Continue `research/zscan-contact-witness` and `update/zscan` /
[PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128).
Task0032/0039 remains the sole production integrator on `ai-firmware-review`.
No target merge, printer execution or flashing is performed here.

The selected scan-local optimization is complete in code checkpoint
`3c859c2f66955235e5b74f04a79b46bbc6eba63b`. The current tested candidate
`f8487a0b397c6981b037661c7bde835914862282` preserves target
`46db48fa8dfacd26385158a315ecdb6a93f34361` and its tool-motion/settings work.
Production and test inputs are identical to `7fdea0ae` / `b749a018`;
the production tree is `4d56d8d65a72a1adbca0da427ad006708711103b`.

**Resource qualification remains blocked.** Canonical #1848 and Native #284
agree with the clean synchronized-source local probes:

| Board | Raw Flash B | Globals B | Minimum further saving B |
| --- | ---: | ---: | ---: |
| RF1000 | 253918 | 6094 | 478 |
| RF2000 | 260314 | 6058 | 6874 |
| RF2000v2 | 260318 | 6176 | 6878 |
| RF2000-X44 | 256242 | 6073 | 2802 |

The [hosted CI record](evidence/beta-f8487a0-ci.json) binds these failed raw
probes to tested merge `9c5f23cd603193350962782979e24016fbfb18f2`.
Both 256-byte recovery margins and the 253952-byte
boot boundary remain mandatory. The table gives optimistic minimum savings;
partition placement can require more. RF1000 passes only the raw boundary
guard; all four lack the two margins and the other three already exceed the
raw boundary.

All requested canonical host scripts and the unchanged-source guard pass.
Supplemental #804 succeeds: two jobs passed, with 46 skipped by their existing
conditions. Canonical and native builds fail only the four Flash/recovery
layout budgets; subsequent linked/CMake/pair gates were skipped, not passed.
The [original hosted artifacts and job log](https://github.com/Nibbels/Repetier-Firmware/tree/5e657af1831fd8fd5363eb756c23f9d899b98967/zscan/2026-12-04/beta-integer-7fdea0ae/hosted-f8487a0)
are preserved with exact hashes. All 46 complete hosted dynamic observation
rows match the retained cooperative reference byte for byte.

Initial missing-run discovery was a historical observation: these runs were
created at 2026-12-04 01:15:26 UTC. No current GitHub-wide outage cause was
established. PR #130's parallel replay changes are already present; all five
affected files match the newer target `651183640c70504711ed20f7461d340f3c19f332`.
Its linked parallel step was not reached after the resource failure.
The newer target's EEPROM persistence change is not part of this tested
merge and requires later synchronization and qualification before integration.

## Completed scan work and exact arithmetic evidence

HBS, its thermal correction and ZOS share one point probe: unloaded drift
admission, fresh local zero, one compression/unloading trace, a continuous
plateau/line fit, and physical clearance before publication. The old fine
reapproach and seven-point/weighted correction are removed, including their
exclusive helpers and controls. ADS1100 stays at 8 SPS/PGA1; scan XY requests
remain capped at 40 mm/s and 500 mm/s² per axis.

The selected [exact integer arithmetic change](beta-integer-math.md) touches
only `PressureMeasurement.h` and the successful-window branch of
`ScanProbe.cpp`. ProbeTrace and Drift retain bounded integer sums until
their float use; the stable-window mean is calculated once. No approximation,
persistent cache or changed force/contact criterion is introduced.

Controlled before/after native probes on the prior integrated scan source
save **216 Flash bytes on each of four boards**, with unchanged global SRAM.
RF2000v2 attribution is fit -98 B, Drift evaluation -84 B and duplicate mean
division removal -34 B. The newer target independently adds 538/540 raw Flash
bytes and four global SRAM bytes; keep that separate from the scan saving.

All 376 numerical rows and 46 dynamic observation rows remain byte-identical.
All 73 fresh actual-ELF Fit results and cooperative phase/index/status traces
also match. The observed RF2000v2 maximum total numerical demand decreases
23.734%, largest slice 18.100% (7.648375 to 6.264 ms), and numerical stack
126 to 124 B. These are finite diagnostic observations, not an all-input WCET,
whole-foreground stack proof or final-image real-time qualification.

The supplemental actual-header Drift comparison passes 2524314 direct
evaluations and 526034 public records, with 2086664 bit-identical regression
traces, full signed ranges, wrapping, chronology faults and slope-threshold
controls. Normal pressure, probe/landing, HBS/traverse, ZOS/reuse and cadence
tests pass. Current dynamic cases retain 696/1436 accepted requested points,
15/46 complete selected runs, zero force-free acceptances and maximum
accepted geometric error 1.171875 micrometres. These selected synthetic
cases establish no population reliability or hardware accuracy claim.

The [compact evidence record](evidence/beta-integer-math-local.json), linked
replay/Drift archives and
[original controlled ELF pair](https://github.com/Nibbels/Repetier-Firmware/tree/40db9af0954640131b2fe9fb9d39bdb6127e417f/zscan/2026-12-04/beta-integer-7fdea0ae)
retain code/image/tool identities and reproduction inputs. The old one-image
conditional fit bound is not relabeled as a bound for the new ELF.

## Earlier hosted round and qualified predecessor

The preceding candidate `fc5517e0cb3985889b7158346133e6713cd7b1a2` was tested
as merge `9dab26e8c8531e38b1acac39a26a30e1947760b1` on target `18f79ad8`.
Canonical #1845 and Native #281 fail all four recovery-image budgets;
Supplemental #801 and all canonical host tests pass. No compiler integration
or source-cleanliness failure remained. Subsequent linked/CMake/pair gates
were skipped, not passed. Its [CI record](evidence/beta-fc5517e0-ci.json) and
[original artifacts](https://github.com/Nibbels/Repetier-Firmware/tree/0173577f148db0408ff5b0a01e668b959e7e4258/zscan/2026-12-04/beta-fc5517e0)
remain historical evidence, not tests of the new arithmetic candidate.

Qualified rollback remains `bc7f925f306b07f089607f56139d8043d3101ff7`,
target `f4e2f5566666cbe6bb83874c8d60dc592aaea031`, tested merge
`c6989e52535cd021bd58a8f471a959b9b924f0d9`: Canonical #1830,
Native/CMake/Pair #266 and Supplemental #786 passed.
[Exact bindings](evidence/scan-integration-bc7f925f.json) are retained.
The [pre-beta checkpoint](https://github.com/Nibbels/Repetier-Firmware/blob/f2c70a173cc5186cf20e2c9fce387f1e788d15aa/docs/z-offset/update-checkpoint.md)
and [retirement map](beta-retired-paths.md) preserve previous source and coverage.

## Remaining integration obligations

1. Preserve the completed exact scan optimization while the separately
   assigned Flash worker resolves the measured current deficit. No UI
   implementation is assigned to this worker.
2. The [requested G-code assessment](gcode-retirement-candidates.md) is
   complete: private RF2000v2 removal of M360 plus M3902 R/E saves 2308 B,
   leaving at least 4570 B of its current deficit. M3013 alone saves 984 B
   but is recommended for retention during beta diagnosis. M3028 remains
   explicitly protected. No assessed feature removal is selected or
   committed to production; the command set and UI remain unchanged.
3. Once a candidate fits, finish canonical/native/CMake/pair and exact
   four-image cooperative slice/caller/IRQ stack and foreground-service
   qualification. Current oversized local links cannot replace those gates.
4. Keep PR #128 draft; production integration belongs to Task0032/0039.
   Hardware acceptance remains separately authorized and open.

Current mechanism/evidence links:
[implementation](beta-scan-implementation.md),
[resource diagnosis](beta-resource-closure.md),
[cooperative fit service](beta-fit-service.md),
[pressure service](beta-pressure-service.md),
[caller/dynamic comparison](beta-cooperative-callers.md),
[first-layer objective](first-layer-accuracy-budget.md).
Preserve refusal cases, spatial shape versus common-offset distinctions, and
the separation between software diagnostic evidence and physical calibration.
