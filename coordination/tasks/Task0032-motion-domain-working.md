# Task0032/0039 — preliminary numerical operating domain

Status: working engineering contract, not final admission or release qualification.
Owner direction: [Task0032-motion-domain.md](Task0032-motion-domain.md).
Reference image: 4a8771eb5591fe3bb32180bb664e5444cac663cf, tested merge 019e6515d83924d16b5b2cdf3217d779f591b1d1, [evidence](Task0032-evidence-1621.md).

## Separate domains

1. Calibration/geometry: mm, mm/s, mm/s², binary32 modal coordinates plus compensated residuals; exact signed integer axis deltas; primary N=max(abs(axis deltas)), ties E/Z/X/Y. Physical path metric L=max(abs(E mm), norm(XYZ mm)).
2. Nominal planner: positive primary steps/s, independent configured axis feed and acceleration caps; geometric path speed = f*L/N. M220 (25..500%) already applied by scaleFeedrate or rescaling the modal feed. It is not a second downstream reduction. M221 (33..300%) and DigitFlow extrusion (30..100%) change E geometry before selecting N.
3. Reduced execution: queued X/Y-primary DigitFlow Q10 reciprocal scale S=1024..20480, target floor(f*1024/S). Existing coupled DMS-only minimum extrusion throughput is 5%; no speed-increasing regulator. Reduced join transfer floors nextNominal*previousActual/previousNominal. Zero means genuine stationary boundary, not a permission to substitute a faster speed.
4. Timing/representation: separate exact physical pulse intervals, elapsed timer ticks, compare deadlines, energy bounds and IRQ rate. Preserve mechanical, thermal and process limits. CPU/service admission is still open; do not identify representation with sustainable speed.

## Lower bound investigation

Current nominal integer rate is 1..31250. Existing queue rest-to-rest arm uses max(ceil(32e6/sqrt(min(acceleration,ceiling))), ceil(31250*S/f)); at f=1, S=20480, interval is 640000000 cycles (40 s), effective 0.025 step/s; at S=1024 the rest-to-rest interval is 32000000 cycles (2 s). The positive continuous integer rate 1 step/s is distinct from a rest-to-rest average and zero-speed joins. Thus the arithmetic does not itself require a nominal floor of 20, 100 or 0.5 mm/s. Candidate: 1 step/s nominal ordinary-host floor, located after exact geometry and before reducing pace/axis caps. Prove long waits, multiple slots, low target quantization, cancellation, rest-to-rest and handoff before adoption. Keep direct/guarded/internal and all safety reductions exempt. Preserve original modal F. Reject unsupported input before mutation; never accelerate a safety-limited move. No new setting restriction selected.

Existing nominal timeInTicks is signed 32-bit, hence <134.217728 s (largest positive binary32 below 2^31 is 2147483520 ticks). The current planner rejects an otherwise legal long move if total nominal duration cannot fit, even if each step interval can fit. Source inventory: ordinary timeInTicks is stored for preparation; StepExecutor's getWaitTicks consumer is the warmup branch; MoveQueue estimates ordinary duration from step profiles. Investigate decoupling ordinary duration representation from rate calculation and retaining exact warmup semantics, rather than forcing long moves faster. A saturated diagnostic cannot be reused as a real duration for planning. Direct energy still rejects a period >0xffffff cycles (~1.048576 s); its separate guarded/time-domain path needs a distinct contract. Timer1 queue waits use signed stepperWait and CompareDeadline chunks of 32768 for requests >=65280, plus correction subevents and conservative sticky-flag handling. 640e6 plus a 16-bit edge anchor fits signed 32-bit, but full chronology and service proof remain required.

Illustrative stock pure-axis speed for candidate nominal 1 step/s (not yet a qualified minimum, actual EEPROM calibration takes precedence):

| Axis | Microsteps | steps/mm | mm/s |
|---|---:|---:|---:|
| XY | 16 / 32 / 64 | 76.19 / 152.38 / 304.76 | .013125 / .0065625 / .00328125 |
| Z | 16 / 32 | 1280 / 2560 | .00078125 / .000390625 |
| E (8.75 fullsteps/mm) | 16 / 32 / 64 / 128 | 140 / 280 / 560 / 1120 | .00714286 / .00357143 / .00178571 / .00089286 |
| E (8 fullsteps/mm, v2) | 16 / 32 / 64 / 128 | 128 / 256 / 512 / 1024 | .0078125 / .00390625 / .001953125 / .0009765625 |

A floor's upward physical effect is bounded by L/N for each actual geometry, not by the stock XY table. Existing broad calibration acceptance must be considered separately, including retrofit E. No minimum mode removal or Fine/Balanced/Fast profile yet justified.

## Upper representation investigation

Current 512-cycle ingress interval and 31250-step/s ceiling are historical performance policy, not the final service limit. Retain active fences until qualified replacements. For the existing exact energy kernel, two unsigned 16-bit boundary roots summed in uint16_t require each <=32767; 32767²=1073676289 and twice this is 2147352578 (<INT32_MAX). The signed-root input and existing sum-of-two-ceilings bound thus have a common conservative mathematical envelope. With integer ingress interval F_CPU/interval, interval >=ceil(16000000/32767)=489 gives max admitted integer rate 32719; 488 gives 32786 and violates that root-sum bound. This is a candidate representation envelope only; not a new selected production cap. Need verify guarded time-domain path, HAL period tables, every narrowing, actual compare/electrical guards, and service/CPU closure. The number 489 in ceilEnergyPeriod is independently a divisor threshold for fitting a 16-bit quotient; not a physical step interval limit.

Inventory of production policy dependencies in reference:
- MotionPlanner.cpp nominal interval 512 and corresponding integer vMax.
- StepExecutor.h minimumStepIntervalTicks; StepExecutor.cpp direct/guarded period floors, physical Z retry, initialization checks, and positive delay vs actual primaryEntryPrefix=51; do not remove real compare deadlines.
- motion.cpp direct profile maximum, PreparedQueuedProfile.h validation, StepExecutor.cpp queued initialization and energy bound, MoveQueue.cpp estimate.
- 31250 in reductionRestFloor and related static assertion is 2*F_CPU/1024, an exact conversion factor, not a policy limit.
- HAL period lookup indexing and unrelated 512/bit masks are not policy.
- Tests and linked fixture admission constants must be inventoried and changed with their actual contracts.

Existing MotionNumericDomain calibration checks include binary32 finite/positive values, signed axis delta <=INT32_MAX, Q18 acceleration step integer in [62,1024000000), XY max travel 2^29 steps and tool offset 2^27, Z steps/mm in [1,65536), overtravel steps [1,65536), travel+2*overtravel<2^31; tool calibration couples positive acceleration, jog/park representability. These are representation checks, not physical feed limits. Preserve TwoSum modal residuals and exact step ledger; test ASCII/Binary V2 and boundary neighbors including ULP by actual position. Do not narrow existing settings without a concrete benefit and compatibility review.

## Pacing and root direction

For T<250000 cycles, the existing law is P=T+3*(250000-T)/(q+1) for q<10. Slopes at q=0,1,2 are -2,-0.5,0; q>=3 is nonnegative. For relative metric increase d<=0.0003662109375, at fixed physical steps and feed, the largest continuous rate increase caused solely by the negative slope (before integer quantization and axis/other limits) is at T=250000/(1+d), and is <=2d/(1+d) at q=0 (~0.07322%) or 0.5d/(1+d) at q=1 (~0.01830%). This is not a bound on the quantized rate ratio; record positive integer-rate witnesses separately. The approximate metric is not a physical displacement change. For rate change Δf, exact physical axis speed change is abs(axis displacement)*Δf/N, and path change is L_exact*Δf/N.

Candidate monotone conservative majorant: for q=0/1 use max(T, 3*250000/(q+1)); q>=2 retain existing law. This never shortens existing paced nominal time, but can over-pace intermediate requests (and extends above the old threshold), so evaluate actual refill/throughput and transitions before adopting. A simpler clamp of the coefficient at 1 would shorten original worst refill budget and needs independent service justification. No production pacing change selected yet.

## Open qualification

Exact linked Timer0 wrap-to-ack, final P0, physical E consolidation and lag/thermal priority, profile grouping, finite-window joint service and minimum useful CPU headroom, all four board/mode numeric min/max tables and final exact-image gates remain open. No merge, hardware experiment, compiler upgrade or reserve change.

## Local deterministic pacing diagnostic (2026-11-30)

Independent local C++ reconstruction of the existing planner's binary32 nominal time/axis-cap arithmetic and FastRoot98 upper root, using the exact seeded 20000 geometry generator and host fixture calibration (160/160/1280/280 steps/mm; 200/200/9/25 mm/s caps), reproduces 51 queue positives and 8 direct positives, and the 1.25% maximum absolute rate error. This is diagnostic, not the actual-source/linked qualification. Actual-source measurement has been added in c37c068.

| Positive metric | Queue | Direct (every eighth geometry) |
|---|---:|---:|
| Count at depths 0/1 | 37/14 | 8/0 |
| Largest absolute rate delta | +8 (10759->10767, depth 1) | +1 (3592->3593, depth 0) |
| Largest relative rate delta | +0.07513148% (1331->1332, depth 0) | +0.07407407% (1350->1351, depth 0) |
| Largest physical path metric speed delta (mm/s) | +0.05235004 | +0.00696444 |
| Largest physical X/Y/Z/E axis magnitude delta (mm/s) | .01550802/.05000000/.00195471/.00714286 | .00625000/.00625000/.00073686/.00357143 |
| Largest ceil(F_CPU/rate) cruise interval reduction (cycles) | 9 | 8 |
| Largest nominal duration reduction | .03435411% | .01308786% |
| Largest pre-integer-interval rate increase among positive witnesses | .03415275% | .01313914% |

Every positive integer-rate witness also has a strictly smaller pre-quantization, axis-capped interval in this reconstruction: none are solely integer quantization artifacts. Integer rounding amplifies the small continuous pacing effect. These are nominal cruise limits, not measured physical pulse edges. Acceleration/reachability, actual time and transition safety remain independently qualified, not inferred from these magnitudes.

The conservative monotone majorant (q<2 floor 750000/(q+1) ticks, other depths unchanged) gives zero positive witnesses but changes 926 nominal segment times, with up to 196.45675% additional time. The less conservative clamp to max(T,250000) at q<3 also yields zero positive witnesses in this local sample, changes 872 times, but reduces the short-move refill budget at depths 0/1, by up to 2/3 in the limiting case. No adoption of either solely on the basis of this replay. The observed historical positive quality deviation is much smaller than the potential pacing-policy impact; reserve monotone policy selection for actual refill/service evidence, not merely forcing zero differences in a geometry approximation test.


## Owner-selected minimum / current implementation

a00a661 implements ordinary-host nominal minimum of 1 primary step/s after actual integer geometry and M220, no modal F modification, no uplift of subsequent axis/safety constraints; non-host admission unchanged. #1630/#66/#586 green with 864 host floor/adjacent cases. For N>=1 the threshold time at the floor is 16,000,000*N ticks, far above the 250,000-tick short-queue branch even for one primary step. Thus no pacing branch transition at this boundary. Binary32 neighboring requests can quantize to the same integer vMax=1, intentional. Ordinary-host total nominal duration no longer uses INT32_MAX; warmup field is constant-only and separately removable (96+4 bytes candidate). ac455e0 and new replays address actual long-arm lifetime; final linked #1634 and native #70 not yet complete at this checkpoint. Exact service envelope still open; 40-second reduced rest-to-rest interval is not a permitted 40-second stop latency. Keep the existing representation and electrical fences until qualified replacements.


### #1634 / #70 / #590 completed — exact linked minimum-rate evidence

All three now completed SUCCESS on head 9bae110f9aff806d21e49f79d548ee838ce40431, tested merge 405ca25f59f28bc0639c2d13ad949be91b581825. All four ZIPs checked SHA256/CRC, all 40 ELF/map/image member checksums recomputed. [Task0032-evidence-1634.md](Task0032-evidence-1634.md) records exact results. Each board: 3 nominal pure-X slots, minimum gap 16000474 cycles, max 32000474; 1462 service-only vectors out of 1465. Reduced pure-X 2 slots, gap 640000474 cycles; 19529 service-only out of 19531. Actual-source long-wait host replay PASS in archive. No early pulse; isolated chains, not simultaneous nested IRQ proof. Accept long-wait repair as next baseline, final service/P0 still open. b5fd817 is promoted on task branch (arithmetic header only, no E runtime switch); e897450/19fe59c and 6ca7b13 remain detached candidates to migrate, not active code.