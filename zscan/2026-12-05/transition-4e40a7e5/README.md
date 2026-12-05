# Z-scan final guarded-motion retirement and stationary timing — 2026-12-05

## Resume and integration identity

Last tested exact production: 4e40a7e5491b2d8957f4816e7e7e4cb04401e89d. Canonical #1936 (47521575133), native #372 (47521575148), supplemental #892 (47521575139) all passed. Canonical artifact 15933683543, ZIP SHA256 a47ddfdf5e459f0472ec918be43ec06f1fa098fb98c510c6235fd88e9c3abf37.

The previous partial-build diagnostic fd6e7a5dd0414355903c4cb20d938c25202c7b7b (#1933, artifact 15932937024, ZIP SHA256 20b7eeb3f4caa6f6b92606a2c51676bc9469adc8267a86ff404d483eeb45c7c8) failed the joint peripheral fixture, not the four builds. Do not treat it as qualified. Compared both artifacts: all 173 prepared sources, 77 normalized compiler invocations per board and compiler/options/properties agree. ELF, application HEX, recovery HEX, EEPROM, generated linker script and symbols byte-identical on all four boards. Disassembly text metadata differs. Re-executed the analyses using actual #1936 artifact and its SHA. Task0032 remains sole integration writer.

**Current production moved during investigation:** merge #136 f92f669bb8194ec1ef8c6edde355e3cec989eee9 incorporates Astra's cooperative display and sensor/actuator ownership changes. This is a material source change, not identical production to #1936. Exact push Canonical #1939, native #375 still running, supplemental #895 green at last inspection. Old linked bounds are NOT new-image proofs. Rebind the actual images of the new common integration commit, including updated foreground and temperature paths, before making further current-image assertions. No separate display work or edits: use Astra's integrated implementation and qualification evidence. No production modification, flashing or hardware experiment by this worker.

## Repeated transition evidence

Previous numerical/ADC proof: [adc-cadence-62893332](../adc-cadence-62893332/README.md).
The S3.145 production change separates Direct and queue dispatch from idle CMP. On the new exact #1936 images:
- Replayed linked integer period calculation for all 5000 admitted integer rates per board; minimum 3200. Ten final counted pulse rate cases including slow split/threshold cases; 176 final-validation entry phases; 36 idle/carry scenarios including 16 sticky continuations per board. Last physical Z pulse and separate validation (direct task retirement) checked. DWARF confirms 69-byte PrintLine layout, other fixture types and relevant field offsets. Every fetched instruction checked against actual HEX. The invalid short prior TOP and late validation negative controls produce pending remainder as intended. No extra physical STEP in service-only continuation. These are finite phase/rate fixtures, not arbitrary asynchronous motion admission.
- New reviewed source-conditioned linked CFG bounds: validation 762, normal idle 721, carry 655 own CPU clocks on all four boards. Temporary TOP commit prefix 154/154/210 clocks (validation/idle/carry); final counter sample through RETI <=107/118/118. Saved SREG restores and explicit two carry admission opportunities retain self-masking; lower-vector demand charged.
- Conditional success path starts at final guarded validation equality with old TOP>=3200, stepperWait=0, no older unaccounted pending T1 event, last counted pulse complete, stepsRemaining=0, direct task running, valid Z reference/driver, healthy guard; empty inactive queue, E inhibited/no lead or nominal debt/COMPA, zero correction discrepancy, no other admitted motion/scan owner. Intact timers, nonterminal A73 ownership/ABI premises, exact canonical phased PWM and other nonnested IRQ cost bounds.
- Compose flag visibility <=2, max already-selected lower ISR incl entry L, foreground admission B, entry15. Validation equality to temp commit <3201. First idle may arrive late on validation's short TOP (>=1000), with sticky compare; the service-only continuation clears it. Bound one subsequent carry and two lower-vector admissions after temporary TOP, keeping final sample/commit protected by 128 clocks. The conservative normalization wall bound starts at validation RETI, not from arbitrary moving state.

| Board | Validation temp TOP bound | Steady idle temp TOP bound | Postvalidation normalization cycles | ms |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 2451 | 2451 | 8325 | 0.5203125 |
| RF2000 | 2975 | 2975 | 9624 | 0.6015 |
| RF2000v2 | 2975 | 2975 | 9624 | 0.6015 |
| X44 | 2625 | 2625 | 8773 | 0.5483125 |

At stock default final clearance, first eligible pressure conversion start follows 100ms settle +15ms spacing. This leaves ample nominal time for conditional Timer1 recovery. It does NOT prove Timer0 COMPB/OVF continuity through preceding moving phase, final validation and carry; clean initial timer chronology must still be established or bounded by actual transition recovery. Do not use the wall result as unrestricted end-to-end scan proof.

## Rebound stationary ADC / timer / fit

Reused all previous premises and exact-image reports; re-executed idle/rearm, ADC cadence, fit equivalence, finite-window composition, stationary COMPB/OVF, ADC prefix/skip and local thermal-mask analysis. New 721-cycle idle path reduces demand by 9 cycles. Fit 2290 reachable instructions per board relocation-equivalent to prior 44dc8d50, numerical own bound 373424. No modification of fit A.

| Board | COMPB rearm slack clocks | Timer0 wrap-to-ack upper clocks | Ordinary ADC warm-ready margin clocks | Max compares/channel rotation | Publication gap clocks | Fit full-RX elapsed upper clocks | Conditional residual reservation budget clocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 1397 | 12022 | 295 | 71 | 294759 | 812010 | 494766 |
| RF2000 | 866 | 12646 | 11 | 141 | 582007 | 822028 | 197500 |
| RF2000v2 | 866 | 12646 | 11 | 141 | 582007 | 822028 | 197500 |
| X44 | 1333 | 12299 | 225 | 105 | 434192 | 820904 | 346439 |

Four-channel reserve-to-consume allowance 878473 cycles, prior reservation lateness budget 1019528 cycles. No loss-free host claim from saturated RX demand, no assumption of simultaneous worst budgets proving successful full pass. Earlier local mask bounds remain unchanged. No general thermal liveness closure.

## Evidence retention

Full reproducible local bundle zscan-transition-4e40a7e5-proof.tar.xz SHA256 e0a5fe07383db19a2b9d877a6524f27d575620102839ed064487c0975df5924d (68248 bytes). It contains all executed source scripts and raw JSON reports, including the complete positive and negative replays and conservative linked path witnesses. This bundle was created in the conversation workspace; do not assume the full tar has already been copied into Git. The previous interrupted archive upload of fd6e7a5d was not completed. This checkpoint supersedes it and preserves actual qualified SHA and reproducible identities.

Raw JSON and script hashes: see manifest.json. Preserve old artifact inputs and preceding archive proofs. Reproduce from exact #1936 artifact using the scripts. For next current-image proof, re-review DWARF, source pins, branch-cut offsets and cost/admission assumptions; do not replace the SHA constant and accept a failing path.

## Next

1. Rebind on latest fully qualified integration push (including #136). Recheck source/build policy and actual images. Do not duplicate display fixes, ADC validity/UI or actuator-owner work.
2. Establish postmotion COMPB/OVF chronology (including possible prior carry) and the enclosing scan foreground reservation/consume/grant/watchdog timing. Source review confirms healthy ADC publication preserves an outstanding reservation across a newer valid batch, while rail or expired state can invalidate it; use this semantic distinction rather than require no publication between reservation and consume. Need concrete thermal path bounds and actual live-state induction.
3. Loss-free host admission and scan-specific stack, joint qualification after final integration. No fit A redesign. releaseProof=false.
