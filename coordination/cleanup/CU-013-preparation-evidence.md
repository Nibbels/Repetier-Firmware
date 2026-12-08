# CU-013 — pre-release preparation, complete source-domain witnesses

Source pinned at Main `ef1fe29a51518072480585c8613679a1d354cea8` (production/test inputs identical to previous investigation `9d9b001c`; compare to later live Main `512b1bfc0efa3b8e2c986429c8383472c94f9c2d` shows only coordination Markdown). No production files or tools changed, no PR/CI launched. This is a review/preflight record, **not an executable build or test input**, not a qualified AVR image.

## Whole production domain and test consumers

Recursive tree nontruncated. Fetched all 189 Repetier C/C++/header/sketch files by the exact ref, checked each returned blob SHA against its tree entry; no failed/missing fetch. Searched for 4092..4096, 32736, 1023, hex 0xFFC..0xFFF/0x1000, ADC register names ADCW/ADCL/ADCH/ADLAR/ADCSRA/ADMUX, temperatureAdc* names, publishHeaterSample/heaterSampleLive/serviceTemperatureAdc/updateSensorReading/currentTemperature. Also inspected remaining four Repetier build/metadata files (CMakeLists, configure, configure.bat, .gitignore); none is a separate ADC implementation. 
- Exactly three live direct rail predicates: HAL.cpp:194 and 549; TemperatureSensors.cpp:247. Both host inversions Commands.cpp:276,295. HAL.cpp owns batch count, accumulator, scale, publication, lease and ADC registers. FirmwareMain.cpp:41 only startup ADCSRA initialization; no alternate sample acquisition. HAL.h channel order and snapshot declarations unchanged. Extruder.h currentTemperature signed int16_t.
- TemperatureSensors.cpp:25 (4094 table tail), :106 (`1023 * 4` = 4092 at Honeywell curve 0°C endpoint), :136 (4095 PT100 tail), :235 (4095 unsupported sentinel), :277/280 (4096.0f nominal linear conversion denominator) are deliberately not rail predicates. Do not deduplicate table coordinates into physical ADC constants. Other numeric hits: EEPROM host access bit masks, ExactEnergyRoot table, ExactQueuedPeriod comment, HAL::CPUDivU2 width, RampArithmetic comment, Ui.h action ID 1023, UsbSerial budget; all unrelated.
- All 200 maintained source-like test files scanned at same ref (matching returned Git blob IDs); four remaining fixtures/inc/tsv inspected separately. Search terms: rail/ADC names plus HAL.cpp, Commands.cpp (exclude GCodeCommands.cpp), TemperatureSensors.cpp and current source blob prefixes. Direct affected extractors: task0013-adc, heater-lease-integrated, temperature-control-replay, temperature-sensors-replay; own new communication-format extracts actual RAW lines. thermal-adc-publication extracts only diagnostic bool accessor before HeaterSample destructor, unchanged. Other file readers (e-clock-owner, eeprom-storage, feedrate-multiplier, host-messages, part-fan-panel, pause-sense-offset, serial-protocol, start-line-motion, task0025-period-table, task0027-timer-wait, task0032-long-wait, task0034-direct-enable, event-log-integrated, fast-key-ownership, mechanical-emergency, terminal-stop, cu025 inventory) use unaffected owner sections, existing negative/structural checks, or dynamic identity reports. Reviewed principal source spans; retain assertions. Remaining active tools/CI source pins must be grep-checked once on actual composed candidate. No claim to exhaustive scan of all 255 tools or historical research.
- CMake source glob covers new .h, no manual manifest needed. Canonical baseline automatically discovers tests/*.py. Do not add a separate CI workflow or parallel maintained implementation.

## Exact proposal identity and source-pin gate

Pure text transformations computed against the fetched source; independently recomputed all starting Git blob SHA1 values from UTF-8 bytes and verified against API. No detached production blobs written to Git. Proposed new header exactly as in CU-013.md (678 bytes, SHA256 `1469962e67334b42d859e5d06991192e09c8b9daad36abdbb30f37f0d7be9a48`). Use exact hunk boundaries described there. In HAL insert include immediately after TemperatureReading.h, in TemperatureSensors after TemperatureSensorCatalog.h, in Commands after Repetier.h.

| Source | Current base Git blob | Proposed Git blob |
|---|---|---|
| TemperatureAdcDomain.h | new | e6c1498c1249c751817b5c994aba365e408165a1 |
| HAL.cpp | 567920473290235fcf4aea2cbc92f12cb91b47a8 | eeb91bc6832adbbfd78f2cbeb6fc0b106facbdd1 (one raw) |
| HAL.cpp alternate only if linked need | same | 25f605106766bb40dd84a21f61b333194960603a (two scale(sum) expressions) |
| TemperatureSensors.cpp | 02b41a5bf08b6255cc3f178df784104aefe3c8aa | ae9ac0832d757aee7f87a3cbb873c8b379feff8e |
| Commands.cpp on audited Main | 4749f5be77c158ac3dd710752c5bba03995d75c4 | 8083e31b7f62aa045830a15beeb95cd3c8b76faa |
| Commands.cpp on original detached CU-051 4c4570a1 | 0e5285fe221c8f188b9e733de93363579a511b73 | d102aa4b9a1b76114251e492a3ad0f6edb3842bc |

Actual Main canonical workflow at lines 83–84 runs `tools/task0032/slow-e-overflow.py`. It asserts exact source blob PINS and all symbolic OCR0B/PWM_OCR references. Current tool blob 129569a3725dda95ebc88bedfc4e189acae1e47c, HAL.cpp pin 567920473290235fcf4aea2cbc92f12cb91b47a8. **Required coordinated tool hunk:** replace only HAL.cpp identity with actually reviewed candidate identity above (recompute if base changes) and add new TemperatureAdcDomain.h identity to the PINS dictionary. Keep all other pins, source_identity's verified generated #line prefix stripping and OCR0B ownership checks unchanged. Document why reviewed operating epoch unchanged: no timer registers, compare phase, clock/IRQ admission, E pulse, queue or service permission semantics changed; full linked timing recomputation mandatory. Add header pin, not a bypass or blanket hash regeneration. Current active irq-mask-cfg, foreground-irq-masks, pwm_sample_state, A73, renew/progress bound source inspection uses different unaffected spans or recomputes linked results; do not relax linked shape guards if candidate fails.

Four exact test adapter changes only after release:
1. task0013-adc.py HARNESS include after TemperatureReading.h.
2. heater-lease-integrated.py prelude include after cstdint, add `-I` and `str(root/"Repetier")` to existing compiler args (no previous include path).
3. temperature-control-replay.py HARNESS include after ThermalEmergency.h, before ADC-state and report extracted fragments. Applies disjointly to detached CU-051 phase B.
4. communication-format.py HARNESS include new header and type_traits, assert `std::is_same<decltype(TemperatureAdcDomain::RailMax),const int>::value` to reject unsigned AVR promotion. Keep both RAW source lines and independent byte oracle. temperature-sensors-replay.py already extracts include following Repetier.h with correct -I. Do not change golden hashes or old historical --firmware path.

## Actual-source local evidence (host, not linked AVR)

All tests ran locally in scratch without editing repository production. Native g++ C++11, -O2 -Wall -Wextra -Werror; sensor replay also -ffp-contract=off. Baseline/candidate are old source and exact small proposed source substitutions, not executable linked firmware. Existing full integrated setHeaterDuty replay and AVR qualification remain open.

| Diagnostic | Baseline | Scratch candidate |
|---|---:|---:|
| Actual ADC startup, ADIF/ADSC, mux, wrap/expiry + all physical sums, four (extruders,chamber) configurations (1,0),(1,1),(2,0),(2,1) | PASS 130948 complete enumerated batches + priming | PASS same |
| Actual publishHeaterSample / HeaterSample::read/consume (caller lock modeled), direct synthetic full uint16_t range, all channels in four topologies | PASS 1572864 cases | PASS same |
| Sensor actual conversion/harness, 256 IDs x 4096 values x 2 read paths x 2 calibrations; all 14 measuring IDs x 4096 stale values x 2 paths x 2 calibrations, optional chamber all values fresh/stale | PASS golden transcripts, observations and stale checks | PASS same |
| Actual Com::printF/print/printNumber/DecimalDigits and both RAW call expressions for all 4096 values, single and dual tool prefix, separate int16_t forwarding | PASS 24576 fields | PASS same |

ADC reproduction: prior evidence exact extracted baseline adc.inc SHA256 13e3c95b489407029b8de9c66d4916d723cfac8b386722d78578ff60229182f2 and proposed adc.inc 36315f98d45bbdfff0fbf61420a8366dc44b7b2043127ffef0baa3d4ffef4bbd; original committed HARNESS replay.cpp a061428142e6a11765da079b3ca002c7f237ae22e7f98d1dc991643aa51744af. The extra reservation diagnostic below extends this exact HARNESS in scratch; SHA256 915dd90ac6e7ba11076df942500e81559b69c8cba44b973ea53d9a34bcdd67d8. No additional permanent maintained test duplicating full grant replay. Run all four channel topologies; per variant case counts 262144 (2 channels), 393216 each (3 channels), 524288 (4 channels). First direct publication is modeled fresh and exact; every uint16_t injected value 0..65535 uses independent interior oracle 1..4091. A direct fresh ticket grants consume iff interior, cannot consume twice and a new read of same used publication cannot consume. A previous reserved valid ticket followed by candidate raw then valid 1234 consumes iff intermediate value interior; after releasing old ticket the latest valid batch still consumes. Raw-known and diagnostic return remain independent. Chamber ticket exercised as defensive numeric model, **not** a heater grant or authorization for chamber.

Reproduce the supplemental scratch witness from test-only commit 4a324c60 HARNESS: inside struct HAL after ticket.inc add consumeForReplay wrapper acquiring InterruptProtectedBlock before calling private ticket.consume (friend HAL); add directPublication/resetForDirect/exhaustiveReservation functions before main, then call exhaustiveReservation after exhaustiveBatches. The exact added function bodies are preserved below.

```cpp
// HAL fixture member:
    static bool consumeForReplay(HeaterSample& ticket,uint8_t channel) {
        InterruptProtectedBlock lock;
        return ticket.consume(channel);
    }

// Standalone scratch functions:
static void directPublication(uint8_t channel,uint16_t raw) {
    // Real publish/consume routines, modeled timer/register and ADC snapshot.
    // No physical grant here: synthetic out-of-domain values test defensive behavior.
    InterruptProtectedBlock lock;
    ++now;
    ++TCNT3;
    publishHeaterSample(channel,raw);
    temperatureAdcValues[channel]=raw;
    temperatureAdcPublishedAt[channel]=now;
    temperatureAdcReady[channel]=true;
}
static void resetForDirect() {
    TCNT3=0; TIFR3.bits=0; now=100;
    start();
    batch(0,100); // establishes valid subsequent batch clock
}
static void exhaustiveReservation() {
    uint32_t cases=0;
    for (uint8_t channel=0;channel<TemperatureAdcCount;++channel) {
        for (uint32_t value=0;value<=UINT16_MAX;++value) {
            const uint16_t raw=uint16_t(value);
            const bool interior=value>=1 && value<=4091;
            resetForDirect();
            directPublication(channel,raw);
            {
                HAL::HeaterSample ticket;
                uint16_t seen=0;uint32_t stamp=UINT32_MAX;
                assert(ticket.read(channel,seen,&stamp));
                assert(seen==raw && stamp==now);
                assert(bool(heaterSampleState[channel]&SampleReserved)==interior);
                assert(HAL::consumeForReplay(ticket,channel)==interior);
                assert(!HAL::consumeForReplay(ticket,channel));
            }
            {
                HAL::HeaterSample same;
                uint16_t seen=0;
                assert(same.read(channel,seen)&&seen==raw);
                assert(!HAL::consumeForReplay(same,channel));
            }
            assert(!lockActive);
            ++cases;
            resetForDirect();
            directPublication(channel,1234);
            {
                HAL::HeaterSample old;
                uint16_t seen=0;
                assert(old.read(channel,seen)&&seen==1234);
                assert(heaterSampleState[channel]&SampleReserved);
                directPublication(channel,raw);
                assert(bool(heaterSampleState[channel]&SampleReserved)==interior);
                directPublication(channel,1234);
                // A later plausible sample must not resurrect a revoked ticket.
                assert(HAL::consumeForReplay(old,channel)==interior);
                assert(!HAL::consumeForReplay(old,channel));
            }
            {
                HAL::HeaterSample latest;
                uint16_t seen=0;
                assert(latest.read(channel,seen)&&seen==1234);
                assert(HAL::consumeForReplay(latest,channel));
            }
            assert(!lockActive);
            ++cases;
        }
    }
    std::printf("PASS %u channels %lu full-domain reservation/consume scenarios\n",TemperatureAdcCount,(unsigned long)cases);
}
```

Sensor reproduction: actual committed HARNESS (expanded stale loop, SHA256 60b0003fc7a33987812939046ba245c7683518ccf7602888c219284f31253c84, 6434 chars/FNV-1a 118a9a28); TemperatureSensorCatalog.h, ThermalEmergency.h, ThermalFaultCatalog.h locally rehashed to exact Git blobs 8c76a6bd97a3d1a94fabfe3bf4fa29162a8d5cd3, a27371ea855d9148a8695c312e7f3988a9a975ea, f6041dfe56cae93c5cef2881a208ec64015be4d8. Transferred the lookup tables as signed 16-bit pair values after exact evaluation of literal products and removal of comments/formatting; no numeric change. 12 tables (28,21,28,20,34,58,20,31,31,61,103,19 rows). Non-table conversion code copied byte-for-byte, 7277 chars FNV-1a 9196a819; concatenated normalized source 12811 chars FNV-1a f9e20935, SHA256 50cb44a0f6de90c469b3abb6274686342125b866b4ffd9609f54060282395433. Scratch proposed predicate/include version SHA256 1aacb08ab854aab63b771f9158d51c592564817059895f2a30baf0c2b61860f7. RF1000 offsets 0,0,0,0,0,0; RF2000 -2,-4,-6,-8,-10,-10, X35 index 12, reserve sensor type 14; common limits -10/300. These are pinned board definitions. Actual HARNESS without new golden capture. Each 8,388,608 byte transcript passed frozen golden and baseline/candidate byte comparison:
- RF1000 both `2fe65dbd5e680f0235a484cad5c511c2d17ccdbf830ff2092477ef4cf4a187ed`
- RF2000 both `793c4a4d06bac3ca88142ada1ff373c342f7fdf95e9bcece272d77b96df8ac6e`
Only normalized local transport, not claim to full checkout Python driver/AVR execution; tracked original tables and independent oracle reproduce it in canonical CI.

RAW reproduction: actual Communication.cpp lines 65–66, 249–253, 260–272, 305–325; extracted actual inline print(char) in Communication.h and exact DecimalDigits.h (Git blob 5cfacf51508ea900812f6866569be69de214a85d). Verified excerpt FNV-1a and hashes: Com excerpt 1031 chars d71dfa55, SHA256 69c724589a01de45e5f659f678445fef5f7e15828f3857c06c4843c61fa890c0; bed actual two calls 121 chars 85bcebf3, 341f11c1c707cbcc6138509a8a485921c13ecf9a8f95bf2d06261287a9c3b84f; tool 95 chars 3b21034e, 7786cb9f5246a007b8a609694dd9cded0d3d05ce7d528773a5ae6a5ad7b85df9. Host stub captures HAL::serialWriteByte and reads literal flash chars. Map only int overload signature to int16_t as existing communication-format test does. Execute exact bed/tool calls for raw 0..4095 in NUM_EXTRUDER=1 and 2, tool loop only in dual. Independent expected string " RAW"+decimal channel+":"+signed decimal(4092-raw). Also explicitly execute bed field with int16_t mapped overload and assert expression is in signed 16-bit range; assert RailMax type const int on candidate. RAW fixture initial unused single-tool variable warning repaired by defining/assigning tool only inside dual conditional. Fixture SHA256 c42065d1fed8e39d1a5c247c17f57a5fa0a733fa448ba751e05f2bf30b186bcf. One tool 8192 fields; two tools 16384 fields; actual previous output freshness and complete communication inventory remain canonical checks. This tests exact RAW byte formatting, not full Commands::printTemperatures freshness flow or real AVR ABI.

Negative controls in scratch candidate: allowing zero, allowing upper rail, wrong 4095 fence, rejecting only exact upper rail (accepting above it), narrowing raw to uint8_t, 31-sample batch, wrong >>4 scaling all rejected by actual ADC/reservation harness assertions. Unsigned RailMax rejected at compilation by signed type static_assert. Restore verified original header SHA after mutations. No hardware runs.

## Latest coordination / precise release request

FastIO #160/#185 merged, prior initial disjoint PR check recorded. Main advanced only prose. Latest actual Task0032 checkpoint at `512b1bfc` says `98c703ab` fully push-qualified, exact artifact verification in #235 comment 7510065119. Canonical artifact 16145398506 (GitHub-reported digest fab484ea34956fbd0995a5814e4a6451df0ad383dfaefa1fa9dd05452e9352ad), Native 16144261956 (e810d1cf6824b8f08ecb352c38dd9f41e846d77e139c0301cc958f21ae1e2be0), supplemental 16143533322 and 16143503382; these metadata read live, actual ZIP byte verification is 0032's referenced acceptance, not repeated here. All three runs completed SUCCESS. #176 current takeover diff no overlap with CU-013 files. CU-051 current detached `10d0706aea06b4b2f4e43b36099859084e3c8ede` actual compare: Commands.cpp hunks L25,79,103,141 concern panel/outer loop/periodic arbitration; RAW lines unchanged; temperature-control-replay changes only new stop-target-admission scenario and list, header include anchor intact. No HAL, TemperatureSensors, other CU-013 tests or slow-e-overflow overlap. Keep those hunks and recheck when phase B advances. CU-028 #238 preparation-only filenames unrelated.

**Separate 0032 preflight finding (not CU-013 production responsibility):** both prior detached 4c4570a1 and latest 10d0706a Commands.cpp contain 3 literal DiagnosticHistory::service() calls; their unchanged tests/task0034-event-log-integrated.py still asserts exact count 2. Thus that assertion will fail on that detached tree before its replay; inspect/adjust the independent fixture for each intended outer-loop service path in CU-051, do not blindly weaken count. This is source-level deterministic assertion witness, no CI launched. No foreign file changed.

Required release: new header, three HAL functions, one sensor predicate, two signed RAW expressions, direct includes, four fixture adapters and exact HAL/header pin hunk in slow-e-overflow.py. No ISR/lease-state, timer, EEPROM, PID, UI, unrelated source or tool changes. Release and synchronize exact current inputs before production. Run existing standard qualification once after coherent candidate; actual full integrated setHeaterDuty test, full thermal/communication replay and four-board linked comparison remain. No guessed cycle equivalence or final release/flash claim.

## Follow-up: complete tool inventory and PWM event anchor (2026-12-08)

**Acceptance question:** can the prepared typed ADC change pass all source identity / event-premise guards without weakening them or losing historical artifact reproducibility? The production release remains blocked; this is a read-only source-level preflight.

### Inventory closure and Main drift

- At exact pre-Mesh Main `4fbfce4d0c10df300ddf4a6ba1248a07390e8fb8`, all 256 tracked non-Markdown/non-JSON files under tools/ were fetched in consecutive sorted-tree ranges [0,19), [19,38), ..., [247,256). Each returned Git blob matched its exact tree identity; no missing fetch. Scanned ADC register and publication names, 4092/32736, HAL.cpp/Commands.cpp/TemperatureSensors.cpp references and their exact current blob prefixes. Documentation/JSON outputs are not executable source inputs for the investigated anchors.
- Main moved to `63ca0e6d2be1d40fec968f0d4e604f328125a330` (Mesh #176 integrated, exact production push d2a217df; push qualification remains 0032's responsibility). Read the complete compare and every nonremoved production/test/tool delta: 83 paths, all fetched with matching current tree blob IDs in ranges [0,18), [18,36), [36,54), [54,72), [72,83). Relevant hits limited to existing linked `peripheral_fixture.py` ADC state/32-sample independent checks and recovery-link comments. Retain all these independent 32, 512, 2048 expectations; do not derive them from candidate. Current tree counts: 196 Repetier files, 209 tests files, 266 non-Markdown/non-JSON tool files. Together with preceding full production/test scans and changed-path checks, the source-token inventory is complete for those scopes. Three actual workflow files inspected; unchanged. No additional direct rail predicate or source extraction adapter found. Historical research inputs outside these scopes remain pinned, not rewritten.
- Exact production core blobs remain HAL.cpp 567920473290235fcf4aea2cbc92f12cb91b47a8; TemperatureSensors.cpp 02b41a5bf08b6255cc3f178df784104aefe3c8aa; Commands.cpp 4749f5be77c158ac3dd710752c5bba03995d75c4. `slow-e-overflow.py` unchanged 129569a3725dda95ebc88bedfc4e189acae1e47c. Prepared candidate blob IDs above remain applicable to these unchanged base files.
- Other matched active tools: `advance_service.py` and `joint-chain-window.py` pin narrow E and Timer1 spans; both exact scratch variants leave E bookkeeping through next conditional, Timer1 setTimer through PWM comment, ExtrusionOutput::serviceTimerCompare through next comment, and PWM vector through closing marker byte-identical. `pwm_sample_state.py` and `foreground-irq-masks.py` use synchronizeHeaterSamples before heaterAgeLive, outside the edited region; retain all sample-shape/linked proofs. `timer1_own_budget.py` records actual source hashes and checks independent anchors; `task0032-refill-arrival.py` full source pins do not include CU-013 files. `contextual-stack-diagnostic.py` whole-source fingerprint will change; do not simply add a new reviewed hash or reuse ownership/lifetime exclusions. Current A73 without --reviewed-owners reports unreviewed ownership conservatively and recomputes linked results. Preserve historical hashes; fresh exact image review only if needed. No pin changes merely because code appears equivalent.

### Second mandatory CI source gate

`tools/task0034/pwm_event_cost.py` blob 03fec8fa1d7715ade05c4bd90c9110df7729e192, event_costs() L135–142 contains nine literal HAL anchors including `if (count >= 32)`. It independently fixes candidate event spacing at (128,62,32,2), so dropping this anchor or deriving the oracle from the candidate would weaken the current event-rate premise. `irq-mask-cfg.py` L662–663 calls it for vector 22 with constant_pwm and no timer3_wrap; both active canonical paths execute it: global-a73-evidence.py L96 via inventory(z, board, True), and firmware-check.yml L77 --constant-pwm --timer1-own-budget --pwm-sample-state initial inventory. Consequently the original check would fail for either prepared typed HAL even before any linked comparison. This is separate from the already identified exact HAL/header pin in slow-e-overflow.py.

**Minimal proposed tool hunk, review only, not applied.** Immediately after event_costs reads HAL, select the exact old or typed anchor. Preserve the independent fixed value and the historical source path. Replace only the seventh anchor (literal old condition) with adc_batch_anchor. All eight other anchors, linked markers/dominance/counter proofs, fixed spacing, unrestricted CFG/IRQ envelope and historical PWM-vector digests remain unchanged. Candidate header is independently pinned in slow-e-overflow.py. No blanket pin reset.

```python
    adc_batch_anchor = "if (count >= 32)"
    if '#include "TemperatureAdcDomain.h"' in hal.splitlines():
        domain = z.read(prefix+"build/sketch/TemperatureAdcDomain.h").decode()
        assert "constexpr uint8_t SamplesPerBatch = 32;" in domain.splitlines(), (
            prefix, "changed ADC batch contract")
        adc_batch_anchor = "if (count >= TemperatureAdcDomain::SamplesPerBatch)"
    # In the existing for anchor in (...) tuple, replace only
    # "if (count >= 32)" with adc_batch_anchor.
```

Actual source-string preflight: fetched current HAL and current tool; extracted the nine real anchors directly from the Python tuple. Reconstructed both review-only HAL variants by unique text replacements of the exact current source; extracted proposed header from prior task record. Evaluated old check and proposed equivalent string-check logic in JavaScript (not Python linked-analysis execution). Nine cases:

| Source case | Original guard | Proposed guard |
|---|---|---|
| Original HAL | accept | accept |
| Typed, shared raw | reject | accept |
| Typed, two scale calls | reject | accept |
| Typed, 31 samples | reject | reject |
| Typed, 33 samples | reject | reject |
| Typed, missing header | reject | reject |
| Typed, strict > instead of >= | reject | reject |
| Typed, all count resets changed to 1 | reject | reject |
| Historical HAL, threshold 31 | reject | reject |

All expected results matched; source-level witness only. After release apply the tiny adapter with the real header and run the canonical Python linked analysis unchanged otherwise. A changed binary shape can still fail actual linked guards, which must be reviewed rather than relaxed. Four verified source spans exact equality is not cycle equality.

### Updated narrow coordination

Live open PRs #238/#237/#232/#230/#229/#227/#226/#224/#221/#220/#216/#189 actual file lists: only #224 and #227 share `tests/temperature-control-replay.py`; the actual #227 patch adds scenario include after L1407 and scenario list after L1826; neither touches CU-013 proposed header include near L43. Latest CU-051 detached `32a043210d2bebccf943fa36bd472ed443665eca`: Commands.cpp changes admission/outer loop/periodic service, not RAW expressions/include hunk; thermal fixture changes job admission mock/scenarios, not proposed header include. No open PR/detached overlap with HAL, TemperatureSensors, new header, either tool hunk, or other CU-013 tests. Current detached Commands.cpp blob 35487e442d5f5506d27cd997a3330adc7b399fd1: recompute its composed candidate blob if this is the chosen integration base, not the older detached identity above.

**Release request amendment:** add only the exact `tools/task0034/pwm_event_cost.py::event_costs` guard hunk to the earlier scope. Preserve actual prior qualifications; no edit to foreign production or tool files before explicit 0032 release. The source-consumer and source-pin investigation is finished on this pinned tree. Further work needs approved actual candidate, full integrated regressions and four linked images. Recheck deltas immediately before implementation, not entire unchanged inventories. No separate firmware CI, PR, or production mutation performed.
