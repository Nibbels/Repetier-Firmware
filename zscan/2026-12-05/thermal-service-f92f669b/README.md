# Z-scan thermal/ADC continuation on the #136 integration

## Fixed production identity

Owner-selected baseline f92f669bb8194ec1ef8c6edde355e3cec989eee9, Repetier tree 2028146ad51ed09c168a3e4a4c394c0505256ef7. Both were checked directly against the Git commit/tree objects. The complete pinned production blob inventory is [production-tree.json](production-tree.json). Task0032 remains sole integration writer. No production modification, no separate display/menu change and no hardware flashing.

Exact canonical input: [#1939, run 47524745637](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47524745637), artifact 15935388228, ZIP SHA256 2e02bd5350b560e31efb1cb41bbc6c2f491f5ed4f41b0f22dd36e43be7d4e0e8. Canonical #1939, Native #375 (47524745593), Supplemental #895 (47524745590) all succeeded. The four exact AVR images were downloaded and all 696 prepared source instances (174 per board) verified against the pinned Git blobs by [verify_sources.py](verify_sources.py). The #1936 comparison found 35 changed existing prepared sources plus TemperatureReading.h. Compiler version and normalized compiler/linker command inputs agree; build.options.json additionalFiles reflects the added header. The new image proofs do not assume production equivalence to #1936.

## Exact-image results

[Machine-readable results](linked-results-1939.json) and [bundle manifest](manifest.json). Four-image source verification and all fourteen additional analysis/replay scripts completed successfully on the pinned artifact. The new branch bytes, addresses and DWARF layouts were checked by their respective analyses. The mathematical fit remains relocation-equivalent to #1916 with 2290 reachable instructions per board and a conditional own bound of 373424 clocks. Each board passed 5000 linked periods, 10 final-pulse rate cases, 176 validation phases and 36 carry cases (16 sticky), including short-TOP and late-validation negative controls. These are finite linked fixtures and conditional stationary bounds, not an unrestricted phase/state proof.

| Board | Postvalidation normalization clocks | Idle own clocks | COMPB slack clocks | OVF slack clocks | ADC rotation checks / max gap clocks | Generic conditional SRAM free B |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| RF1000 | 8325 | 721 | 1397 | 4362 | 71 / 294759 | 1140 |
| RF2000 | 9624 | 721 | 866 | 3738 | 141 / 582007 | 1101 |
| RF2000v2 | 9624 | 721 | 866 | 3738 | 141 / 582007 | 983 |
| RF2000-X44 | 8773 | 721 | 1333 | 4085 | 105 / 434192 | 1094 |

The stationary ADC warm-ready restart margin is 295/11/11/225 clocks respectively. The 11-clock RF2000-family margin is narrow and must be rebound on any changed image. All canonical local renewal guards passed: Timer3 own bound 230/245/245/230, Timer5 80 clocks, progress-check-to-grant 660/828/828/718 and PWM progress-to-last-high 189/227/227/176 against the 1024-clock guard. No whole-pass foreground timing follows from those local bounds. The healthy final validation, idle and carry conditions remain required; clean Timer0 chronology from arbitrary preceding motion is not proven.

The full local conversation bundle `zscan-f92f669b-canonical1939-proof.tar.xz` (77500 bytes, SHA256 609e195e03a72675c1922e498a0f83f053480eb56d67eee9ba2a78b93d3c97c2) contains the executed scripts, raw JSON reports, manifest and a reproduction command wrapper. The scripts were executed individually; the wrapper is provided for reproducibility. The bundle itself is not a Git blob here. Reproduction inputs are #1939, #1916 (44dc8d50 numerical reference) and #1936 (4e40a7e5 predecessor). Previous evidence: [#1936](../transition-4e40a7e5/README.md).

## Source review on the selected commit

- HAL.cpp blob 65c3543ab4065fb32dfb8c13b70893e4145c0281: serviceTemperatureAdc, 32-conversion publication, Timer3 timestamp/one-use reservation and Timer5 progress semantics survive the merge; the diagnostic ADC age predicate is now shared with TemperatureReading.h (blob 3eccd51c7aa68c34d1b70b4621383ad8b119bfa9). Source similarity is not linked cost identity.
- Commands.cpp blob 0a725adbc796f2c430e3a8d2cd6b615917ecf0fb: shared serviceTemperatureTick consumes the actual periodic flag then calls manageTemperatures; shared serviceStrainGauge retains scanPressure.conversionMode(now). The normal dispatcher calls temperature service before DMS, display and scan work. Printer::disableCMPnow(true) uses these restricted services during its wait, without recursive scan dispatch. The outer timing and linked foreground context must be re-established after #136.
- TemperatureControl.cpp blob 83542e4523785c5dca77f1953291277e6573f24a: sampleForControl now records the original ADC publication used for the converted temperature. This cached-reading validity is separate from the grant ticket: a diagnostic read may succeed even when a fresh lease reservation is unavailable. Positive duty still consumes the matching reserved batch, then publishes the Timer3 lease. A later healthy ADC publication preserves a reservation for the preceding batch; rail publication invalidates it. A regular pass may renew Timer5 only after grants for all currently powered channels. No cached temperature age can replace this handshake.
- The all-off case at Timer3 wrap is separate: heaterClockContinuity can conservatively invalidate tickets/batch when no live active heater establishes continuity. Do not promise every first post-wrap positive demand receives an immediate grant. This is intentional conservative authorization behavior, not a demonstrated heating fault. The conditional continuously active proof requires a live continuous clock witness and valid initial progress state.
- ScanProbe.cpp and Motion.cpp remain at 4f0f89bceed131341fffe6512b25568faadda969 and 99d85cc1d2e9b88998798f3b4a08678faf98716a. The transition and stationary proofs have now been repeated. Do not duplicate Astra's display fixes; incorporate the integrated display/foreground service costs when measuring the joint path.

## New independent timing contract

[thermal_contract.py](thermal_contract.py) is executable arithmetic for the remaining proof, not another firmware implementation. It rejects the predecessor tested SHA by default. Local execution of --historical-control on the exact #1936 skip report passed the boundary tests (all 256 timer-clock phases with wrap, strict distinct-publication inequality and all six endpoint budget negative controls). Archived script blob 1bf3fc43f0eb29e3416c2eee9d1557bc9d3e29b9 matches locally executed bytes; SHA256 a7451826253df39c2268283af94a5483e2bbaf4c348ebccf31b01e116469046f. Historical input skip.json SHA256 736668144c42ef17420be88c4a75265cfeb99b44bc5ffcfba6ba80c120fa1594. Historical output SHA256 5722ace2f4f3065d013fef006f04aa2f83a787a186af00d46a95a6d91a269ff0. Historical output is a conversation artifact, not new #1939 evidence.

In a healthy stationary epoch with one serviced temperature tick per 391 COMPB equalities, P=391*4096=1601536 CPU clocks. At 16MHz, Timer3/5 quantum Q=256. Maximum sample age Amax=6250*Q. Heater/progress deadline 12500*Q, guard4*Q. Denote G the proven max same-channel publication gap and A the proven max age from batch start at reservation. All times are relative to the nominal originating equality, including tick posting and interrupt response, not the moment foreground notices the tick.

Sufficient independent endpoints:
- clear actual temperature tick before P, to exclude coalesced/lost ticks;
- every reservation <= P-G-1 after its tick, hence successive reservations are strictly farther apart than G and there must be a new valid publication;
- consume reserved sample <= Amax-A-Q after the reservation clock reading;
- every positive grant Timer3 deadline snapshot, old-progress check during grant, and completed Timer5 progress snapshot <= 12500*Q-4*Q-Q-1-P = 1597183 cycles (99.8239375 ms) after their tick. This suffices for the strict inter-snapshot lease guard under arbitrary prior/current phase. Preserve existing independent snapshot-to-arm tail proof and sticky flag checks.
  
The endpoint budgets are simultaneous requirements, not additive allowances. Need actual caller/ISR upper bounds including all normal controller paths, shared services, display (Astra evidence), admitted host traffic and fit steps. Subtracting a conservative fit bound is useful only as an outer-path requirement, not established slack. Freshness/consume/lease/watchdog cannot be inferred merely from a green numeric fit. No new releaseProof.

Exact #1939 contract arithmetic (matches the #1936 historical control numerically):
| Board | Reservation lateness budget ms | Consume budget ms | Remaining after full-RX fit ms |
| --- | ---: | ---: | ---: |
| RF1000 | 81.6735 | 72.8575625 | 30.922875 |
| RF2000 | 63.7205 | 54.9045625 | 12.34375 |
| RF2000v2 | 63.7205 | 54.9045625 | 12.34375 |
| X44 | 72.9589375 | 63.631 | 21.6524375 |

## Resumption

1. Retain the owner-pinned #1939 production and build basis. Final branch comparison: 7fc490f840bffd36d34bd84129995745a38d63c8 changed only Task0032 coordination and analysis scripts, no Repetier or build configuration files. Do not silently substitute newer report versions.
2. Establish clean Timer0 chronology through movement-to-idle transition and bound actual regular thermal pass endpoints against the #1939 ADC budgets with thermal_contract.py. The new thermal-contract.json has foreground_endpoint_checks=null: endpoint requirements, not proved end-to-end slack. Distinguish cached temperature validity, all-off clock wrap and first-grant liveness. Compose integrated display/DMS/host/stack; use Astra's implementation/evidence, not a competing renderer.
3. Rebind the linked results after any further production/build change. No hardware experiments or release authorization. releaseProof=false.
