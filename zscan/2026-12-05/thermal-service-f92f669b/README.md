# Z-scan thermal/ADC continuation on the #136 integration

## Fixed production identity

Owner-selected baseline f92f669bb8194ec1ef8c6edde355e3cec989eee9, Repetier tree 2028146ad51ed09c168a3e4a4c394c0505256ef7. Both were checked directly against the Git commit/tree objects. The complete pinned production blob inventory is [production-tree.json](production-tree.json). Task0032 remains sole integration writer. No production modification, no separate display/menu change and no hardware flashing.

Required exact canonical input: [#1939, run 47524745637](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47524745637). At inspection, four-build/linked replay job and Native #375 (47524745593) were still running; Supplemental #895 (47524745590) succeeded. The required canonical artifact was not yet published. **No new linked time, stack, instruction-equivalence or four-image qualification is claimed on f92f669b by this checkpoint.** Do not substitute #1936 results or PR merge artifacts for the owner-selected #1939 images.

Last full linked evidence: [4e40a7e5 / #1936](../transition-4e40a7e5/README.md), a different production tree. The prior 0.602 ms transition, 721-cycle idle path, 141-check ADC rotation and 12.344 ms residual were established only there. Full previous scripts and raw reports in conversation bundle zscan-transition-4e40a7e5-proof.tar.xz (SHA256 e0a5fe07383db19a2b9d877a6524f27d575620102839ed064487c0975df5924d). Review actual linked branch bytes, fixture DWARF layouts and all new IRQ/foreground reports before any transfer.

## Source review on the selected commit

- HAL.cpp blob 65c3543ab4065fb32dfb8c13b70893e4145c0281: serviceTemperatureAdc, 32-conversion publication, Timer3 timestamp/one-use reservation and Timer5 progress semantics survive the merge; the diagnostic ADC age predicate is now shared with TemperatureReading.h (blob 3eccd51c7aa68c34d1b70b4621383ad8b119bfa9). Source similarity is not linked cost identity.
- Commands.cpp blob 0a725adbc796f2c430e3a8d2cd6b615917ecf0fb: shared serviceTemperatureTick consumes the actual periodic flag then calls manageTemperatures; shared serviceStrainGauge retains scanPressure.conversionMode(now). The normal dispatcher calls temperature service before DMS, display and scan work. Printer::disableCMPnow(true) uses these restricted services during its wait, without recursive scan dispatch. The outer timing and linked foreground context must be re-established after #136.
- TemperatureControl.cpp blob 83542e4523785c5dca77f1953291277e6573f24a: sampleForControl now records the original ADC publication used for the converted temperature. This cached-reading validity is separate from the grant ticket: a diagnostic read may succeed even when a fresh lease reservation is unavailable. Positive duty still consumes the matching reserved batch, then publishes the Timer3 lease. A later healthy ADC publication preserves a reservation for the preceding batch; rail publication invalidates it. A regular pass may renew Timer5 only after grants for all currently powered channels. No cached temperature age can replace this handshake.
- The all-off case at Timer3 wrap is separate: heaterClockContinuity can conservatively invalidate tickets/batch when no live active heater establishes continuity. Do not promise every first post-wrap positive demand receives an immediate grant. This is intentional conservative authorization behavior, not a demonstrated heating fault. The conditional continuously active proof requires a live continuous clock witness and valid initial progress state.
- ScanProbe.cpp and Motion.cpp remain at 4f0f89bceed131341fffe6512b25568faadda969 and 99d85cc1d2e9b88998798f3b4a08678faf98716a. New linked proof still needed. Do not duplicate Astra's display fixes; incorporate the integrated display/foreground service costs when measuring the joint path.

## New independent timing contract

[thermal_contract.py](thermal_contract.py) is executable arithmetic for the remaining proof, not another firmware implementation. It rejects the predecessor tested SHA by default. Local execution of --historical-control on the exact #1936 skip report passed the boundary tests (all 256 timer-clock phases with wrap, strict distinct-publication inequality and all six endpoint budget negative controls). Archived script blob 1bf3fc43f0eb29e3416c2eee9d1557bc9d3e29b9 matches locally executed bytes; SHA256 a7451826253df39c2268283af94a5483e2bbaf4c348ebccf31b01e116469046f. Historical input skip.json SHA256 736668144c42ef17420be88c4a75265cfeb99b44bc5ffcfba6ba80c120fa1594. Historical output SHA256 5722ace2f4f3065d013fef006f04aa2f83a787a186af00d46a95a6d91a269ff0. Historical output is a conversation artifact, not new #1939 evidence.

In a healthy stationary epoch with one serviced temperature tick per 391 COMPB equalities, P=391*4096=1601536 CPU clocks. At 16MHz, Timer3/5 quantum Q=256. Maximum sample age Amax=6250*Q. Heater/progress deadline 12500*Q, guard4*Q. Denote G the proven max same-channel publication gap and A the proven max age from batch start at reservation. All times are relative to the nominal originating equality, including tick posting and interrupt response, not the moment foreground notices the tick.

Sufficient independent endpoints:
- clear actual temperature tick before P, to exclude coalesced/lost ticks;
- every reservation <= P-G-1 after its tick, hence successive reservations are strictly farther apart than G and there must be a new valid publication;
- consume reserved sample <= Amax-A-Q after the reservation clock reading;
- every positive grant Timer3 deadline snapshot, old-progress check during grant, and completed Timer5 progress snapshot <= 12500*Q-4*Q-Q-1-P = 1597183 cycles (99.8239375 ms) after their tick. This suffices for the strict inter-snapshot lease guard under arbitrary prior/current phase. Preserve existing independent snapshot-to-arm tail proof and sticky flag checks.
  
The endpoint budgets are simultaneous requirements, not additive allowances. Need actual caller/ISR upper bounds including all normal controller paths, shared services, display (Astra evidence), admitted host traffic and fit steps. Subtracting a conservative fit bound is useful only as an outer-path requirement, not established slack. Freshness/consume/lease/watchdog cannot be inferred merely from a green numeric fit. No new releaseProof.

Historical regression output (#1936 ONLY):
| Board | Reservation lateness budget ms | Consume budget ms | Remaining after full-RX fit ms |
| --- | ---: | ---: | ---: |
| RF1000 | 81.6735 | 72.8575625 | 30.922875 |
| RF2000 | 63.7205 | 54.9045625 | 12.34375 |
| RF2000v2 | 63.7205 | 54.9045625 | 12.34375 |
| X44 | 72.9589375 | 63.631 | 21.6524375 |

## Resumption

1. Download actual canonical #1939 archive; verify exact tested SHA, source/tree and four ELF/HEX/A73 hashes. Record artifact ID/hash and all three CI results. Do not change the pinned owner-selected baseline without explicit coordination.
2. Repeat last guarded-motion transition (source-conditioned CFG and phase/rate diagnostics), numerical fit, stationary rearm, OVF, ADC prefix/skip and thermal masks on these exact four images. Check all existing source and linked byte assumptions; any mismatch fails closed and needs review.
3. Establish clean Timer0 chronology through movement-to-idle transition and bound actual regular thermal pass endpoints against the new same-image ADC budgets with thermal_contract.py. Retain distinction from cached °C and all-off clock wrap. Compose integrated display/DMS/host/stack; use Astra's implementation/evidence, not a competing renderer.
4. Check live 0032 HEAD and tree before reporting. If moved, compare exact production/build differences, identify any remaining rebind. No hardware experiments or release authorization.
