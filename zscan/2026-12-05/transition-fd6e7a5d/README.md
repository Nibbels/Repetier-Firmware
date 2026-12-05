# Guarded final validation -> stationary Timer1 (S3.145)
 
## Exact inputs and status

- Previous green production: `6777a02205dc4cdf0fde2efeea83deda0c2b92cd`, canonical #1929 run 47515869929, artifact 15932180868, ZIP SHA256 `8d3b7c8b617e75cc3d8ba51b022997bfc2394423edf9ba5b91d14c609a0d043e`.
- Changed production dispatcher: `fd6e7a5dd0414355903c4cb20d938c25202c7b7b`, canonical #1933 run 47518879643, artifact 15932937024, ZIP SHA256 `20b7eeb3f4caa6f6b92606a2c51676bc9469adc8267a86ff404d483eeb45c7c8`. All four firmware images present and verified; entire canonical workflow failed in joint peripheral replay. Native #369 and supplemental #889 passed. Do not equate this evidence with full qualification.
- At archive time latest integration: `f92f669bb8194ec1ef8c6edde355e3cec989eee9`, merge #136, changed production including HAL/DMS/heaters/display. Canonical #1939 and native #375 running, supplemental #895 passed; no new canonical artifact yet. **Not binary/source-equivalent to this proof.** Rebind on latest fully qualified integration, not on assumptions of identical code.
- Interpreter: actual source `tools/avr-motion-diagnostics/linked_motion.py` at fd6; Git blob `8728ea63b8cfac7ceceff04021787e742ac9b6dc`.

## Results and limitations

Both sets of four linked images: 5000 actual period-calculation calls per board for integer rates 1..5000 steps/s, minimum TOP=3200; selected complete final counted pulse/continuation/validation cases at rates 1,2,3,7,10,100,245,246,1000,5000. 176 sampled final-validation entry latencies (15..3040 clocks at TOP3200), and 36 sampled first-idle latency/resume combinations per board; 16 sticky continuations per board. All positive cases pass. Both deliberately late/short-old-period negative controls retain pending flag and remainder: TOP1000 entry900, TOP3200 entry3100. They are injected invalid histories, not demonstrated reachable firmware defects. Fixture executes linked AVR code with modeled CTC, not automatic nested-IRQ/full peripheral execution. ABI/layout validated from ELF/DWARF.

Restricted acyclic linked CFG bounds at fd6, equal across four boards:

| Path | Own cycles incl RETI | Max prefix to temporary TOP | Max counter read through RETI |
|---|---:|---:|---:|
| Final validation | 762 | 154 | 107 |
| Idle | 721 | 154 | 118 |
| Carry | 655 | 210 | 118 |

Validated instruction bytes, control targets, source-reviewed cuts and saved SREG ownership. Carry has explicit two lower-IRQ admission opportunities after temporary TOP; Timer1 remains self-masked. Composition checks 19 prepared source blob pins per board plus exact canonical A73/IRQ/tail identities.

| Board | Validation temp TOP slack | Sticky successor temp TOP slack | Steady idle temp TOP slack | Postvalidation normalization (clocks) |
|---|---:|---:|---:|---:|
| RF1000 | 750 | 975 | 550 | 8325 |
| RF2000 | 226 | 702 | 26 | 9624 |
| RF2000v2 | 226 | 702 | 26 | 9624 |
| RF2000-X44 | 576 | 901 | 376 | 8773 |

At 16 MHz, normalization from final validation RETI <0.602 ms. With clean healthy final guarded-validation equality (previous TOP>=3200, no old unaccounted pending event, zero remaining split wait, counted final pulse complete, valid reference/driver, direct owner retained, no other motion, compensation or Advance work), the completed validation followed by first idle and at most one service-only sticky continuation enters steady idle without another STEP pulse. Foreground nonterminal blackout and eligible nonnested IRQ bounds used as in the actual artifact; exclude terminal heater expiry/fault paths. This does **not** prove that arbitrary preceding moving phases establish the input premises. Nor does it prove Timer0 chronology/ADC continuity across the transition, thermal progress or general scan completion. Keep those obligations separate. The source-reviewed clearance window starts three fresh conversions after settling (default 100+15+2*125 = 365 software ms between arm and third conversion start); do not infer physical time without timebase proof.

## Reproduction / retained evidence

The five binary fragments (part01..part05) concatenate byte-for-byte, in ascending order, to the original 32796-byte xz archive. No base64 decoding required. Complete SHA256 `ed52abcb85277536e91a32a97f810c809d655bc452e2fedfffa5fcf2aa2d02b2`. Contains three executed scripts and four complete JSON reports. Retrieve the pinned interpreter alongside the scripts. Use exact canonical ZIPs above; each invocation also verifies the relevant image identities.
 
    cat proof.tar.xz.part{01,02,03,04,05} > proof.tar.xz
    tar -xJf proof.tar.xz
    python transition_replay.py OLD.zip 6777a02205dc4cdf0fde2efeea83deda0c2b92cd results-6777.json
    python transition_replay.py NEW.zip fd6e7a5dd0414355903c4cb20d938c25202c7b7b results-fd6.json
    python idle_carry_bound.py NEW.zip idle-carry-fd6.json
    python compose_transition.py NEW.zip idle-carry-fd6.json composed-fd6.json

Raw reports SHA256:
- results-6777.json: 39395fb26858d62ee007dce4bbc6e829cb9d29b1a2f11ab1dc600e3784c0d0a5
- results-fd6.json: a6906429fd6579d423f1f1cbf085f2229812a9d4884222d6259fe85d67cea135
- idle-carry-fd6.json: b6d26a3e61388864d6e69334a0834415bee2b1c85caa2f36bfc6928bef21935f
- composed-fd6.json: bd08b71549ce1d3a898ef5b9d726e020f0abc941a9519406ad030f2b1b7503e9

## Next obligations

After #136, rebind source pins and linked fit/ADC/Timer1 results from prior archive (adc-cadence-62893332, commit b9714a933d8867f4fa9ef57264f6d80698ba11f8) on the current qualified integrated images. Use actual changed ownership and peripheral paths; do not assume unchanged cycle budgets. Then close moving-phase entry prerequisites, Timer0 compare/overflow chronology across short-top transition, and fresh reservation-to-consumption/thermal/Watchdog progress including outer foreground service. Use Task0032's shared timing certificates. No new production edits, fit variants, flash/hardware or separate LCD investigation. Display ownership belongs to Astra; Task0032 is sole production integrator. releaseProof=false.
