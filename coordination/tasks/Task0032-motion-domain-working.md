# Task0032/0039 — preliminary numerical operating domain

Status: working engineering contract, not final admission or release qualification.
Owner direction: [Task0032-motion-domain.md](Task0032-motion-domain.md).
The [earlier working record](https://github.com/Nibbels/Repetier-Firmware/blob/32208bbfc59bc8bbe969f8cae9f54385cf233ce6/coordination/tasks/Task0032-motion-domain-working.md) retains the floor decision and long-wait history. The original representation and pacing investigation used [#1621](Task0032-evidence-1621.md). The current stock calibration and nominal-rate table use the four S3.135 AVR images.

## RF2000-X44 on Arduino 3006 and Native 1442

The [selected 64cd6eef pair](Task0032-solo-audit.md#h3-für-rf2000-x44-auf-64cd6eef)
reproduces these executable images on #3007 and #1443.
[Source f37aed6b](https://github.com/Nibbels/Repetier-Firmware/commit/f37aed6bc53913fe7100cc0869e352e302e53b6a)
retains one physical primary step per productive invocation. Keep
the single-step energy update, constant-period reuse, existing
lookahead, short-queue pacing and checked numeric domain. Keep all
nine XY/E mode pairs and Z16. No speed tuning or grouping change.
The 512-clock floor and the 31,250 step/s ceiling constrain stored
nominal values. Twice the rate fits unsigned 16 bits and twice its
square fits signed 32 bits. Actual timer work also includes calls
without a primary step, including split waits.

[All 694 planner calls](https://github.com/Nibbels/Repetier-Firmware/blob/369b95775afe29a0e075dbd70b8b4e542c30eb9b/research/task0032-ports/parallel/a/reloc_speed.md) per executable
agree with the original table. At 98 mm/s requested the central
10,190 spacings of the 80 mm X+E probe take 18,327,822 clocks
at 16 MHz, giving **58.379 mm/s**. Timer1 exclusive work alone
takes 12,631,007 versus a nominal budget of 10,923,680. RX contributes
zero there. Over the [full ramp and plateau](https://github.com/Nibbels/Repetier-Firmware/blob/369b95775afe29a0e075dbd70b8b4e542c30eb9b/research/task0032-ports/parallel/a/reloc_math.md)
Timer1 itself takes 15,564,482 clocks. C27 and C28 take 70,265 and
189,612 within that work. Do not count those functions twice.

[Three 1,000-command diagonals](https://github.com/Nibbels/Repetier-Firmware/blob/369b95775afe29a0e075dbd70b8b4e542c30eb9b/research/task0032-ports/parallel/a/diagonal.md#wiederholung-auf-f37aed6b)
retain 512 net E pulses for each lead setting. The separate
[service conditions](https://github.com/Nibbels/Repetier-Firmware/blob/369b95775afe29a0e075dbd70b8b4e542c30eb9b/research/task0032-ports/parallel/a/reloc_debt.md) and [pure E interval
36 case](https://github.com/Nibbels/Repetier-Firmware/blob/369b95775afe29a0e075dbd70b8b4e542c30eb9b/research/task0032-ports/parallel/a/reloc_capacity.md) cover different demands.
For [six complete contours](https://github.com/Nibbels/Repetier-Firmware/blob/369b95775afe29a0e075dbd70b8b4e542c30eb9b/research/task0032-ports/parallel/a/reloc_cover.md) the last
of 100 delayed bookings is covered within 26,157 clocks from its own
booking, as are all the others. Each leaves at least 107,303 clocks
until the next booking. This observed delay does not extend to an
unbounded pause before a subsequent demand or access to draining.
The next section records the earlier measurement for comparison.

## RF2000-X44 on Arduino 3000 and Native 1436

On 2027-01-01 the [linked planner and 80 mm comparison](https://github.com/Nibbels/Repetier-Firmware/blob/1d46370b13dab51454a8eb7fe5d01e128ef60f9d/research/task0032-ports/joint/solo_speed_pair.md)
confirmed the [Solo single-axis table](Task0032-solo.md#einzelachsen-am-rf2000-solo)
on both current images. The 694 planner calls per image give the
same report as #2992. This includes all nine XY/E combinations
of 16, 32 and 64 microsteps. Z stays at 16. The host checks of
6,816 coupled DMS profiles and 156,250 rate cases also passed
on the current source.

The [planner](../../Repetier/MotionPlanner.cpp) applies one nominal
primary step/s to ordinary positive host requests after M220 and
integer geometry. A stricter axis limit cannot be raised to this floor.
The modal feed is unchanged. The retained 512-clock interval allows
at most 31,250 nominal steps/s. Measured execution can be slower.
For short moves below ten queued entries include the existing pacing
term. A valid supply estimate can also lower the rate for a continuing
short run without Z. The isolated pacing analysis below holds its
inputs fixed and does not model this feedback.

At XY32 and 98 mm/s, the pure X probes with sufficient supply give
14,939 nominal steps/s and a 1,072-clock period. The single 80 mm
X+E job reaches 58.457 mm/s centrally in both executables. Its
Timer1 work alone exceeds that period budget. Use the measured
single-step path for this assessment. The [grouping trials](Task0032-solo-groups.md)
do not establish an alternative operating limit. General mixed-axis,
flow and joint service bounds remain open.

## Separate domains

1. Calibration/geometry: mm, mm/s, mm/s², binary32 modal coordinates plus compensated residuals; exact signed integer axis deltas; primary N=max(abs(axis deltas)), ties E/Z/X/Y. Physical path metric L=max(abs(E mm), norm(XYZ mm)).
2. Nominal planner: positive primary steps/s, independent configured axis feed and acceleration caps; geometric path speed = f*L/N. M220 (25..500%) already applied by scaleFeedrate or rescaling the modal feed. It is not a second downstream reduction. M221 (33..300%) and DigitFlow extrusion (30..100%) change E geometry before selecting N.
3. Reduced execution: queued X/Y-primary DigitFlow Q10 reciprocal scale S=1024..20480, target floor(f*1024/S). Existing coupled DMS-only minimum extrusion throughput is 5%; no speed-increasing regulator. Reduced join transfer floors nextNominal*previousActual/previousNominal. Zero means genuine stationary boundary, not a permission to substitute a faster speed.
4. Timing/representation: separate exact physical pulse intervals, elapsed timer ticks, compare deadlines, energy bounds and IRQ rate. Preserve mechanical, thermal and process limits. CPU/service admission is still open; do not identify representation with sustainable speed.

## Ordinary-host nominal floor

The planner applies the selected 1 primary step/s floor after integer geometry and M220, before the independent axis caps. It preserves modal F. Direct and guarded moves have separate admission. Ordinary-host segment duration can exceed INT32_MAX clocks. The [long-wait qualification](Task0032-evidence-1634.md) includes pure-X gaps of 16,000,474 and 640,000,474 clocks, observed without early pulses under its declared loads. Brake-to-zero and reduced rest-to-rest execution can be slower than one step/s. Elapsed time between pulses does not determine stop responsiveness.

## Shipped calibration and pure-axis nominal rates

The panel offers 16, 32 and 64 microsteps for XY and E. The stock value for each is 32. Z uses a fixed 16 microsteps. Values below use the shipped calibration on each fitted tool. The X44 retrofit and RF1000 each have one fitted tool, RF2000 and RF2000v2 each have two. EEPROM calibration takes precedence on a configured machine.

| Axis and boards | Microsteps | Physical steps/mm | Pure-axis mm/s at 1 step/s | Maximum stored nominal vMax, steps/s |
|---|---|---|---|---|
| X or Y, all | 16 / 32 / 64 | 76.19 / 152.38 / 304.76 | 0.0131251 / 0.00656254 / 0.00328127 | 11,428 / 22,857 / 31,250 |
| Z, all | 16 | 1,280 | 0.00078125 | 11,527 |
| E, RF1000, RF2000, X44 | 16 / 32 / 64 | 140 / 280 / 560 | 0.00714286 / 0.00357143 / 0.00178571 | 3,472 / 6,947 / 13,900 |
| E, RF2000v2 | 16 / 32 / 64 | 128 / 256 / 512 | 0.0078125 / 0.00390625 / 0.001953125 | 3,164 / 6,252 / 12,509 |

Stock configured feed is 150 mm/s on X/Y, 9 mm/s on Z and 25 mm/s on E. Stock Z demand is 11,520 steps/s. The planner truncates the axis interval to 1,388 CPU clocks, then stores 11,527 in the rate field. The table gives maxima in the separately rounded binary32 pure-axis limiter model. Each maximum was reproduced in a linked planner call at saturated feed and queue depth 24. Actual pulses depend on the armed period, acceleration, direction, compare response and competing work.

The linked tool setup selected E cooldowns of 72 / 36 / 18 Timer0 ticks on RF1000, RF2000 and X44, and 79 / 40 / 20 ticks on RF2000v2. A cooldown of I ticks at this clock gives a physical upper limit of 16,000,000/(64I+1) rises/s. For a mixed move the physical speed corresponding to a primary rate f is f×L/N. The 54 calibration combinations, 506 linked planner probes, binary32 sweep and full-precision values are in the [four-board calibration and nominal-rate evidence](https://github.com/Nibbels/Repetier-Firmware/tree/57c0879b12e69b90c6328ab8a3c4ade0f0abbafb/task0032/2026-12-04/s3-135-qualified).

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

For the selected RF2000-X44 pair, H3 including strict P0 is complete.
The [linked Timer0 bound](Task0032-abschluss.md#gemeinsame-zeitachse-der-sechs-v1-aufträge)
applies under its stated service assumptions. The [M400 calculation](Task0032-abschluss.md#ende-der-bewegung-und-m400)
includes a stable residual correction and sustained drain permission.
For a changing target or interrupted demand, establish renewed access,
foreground progress and the joint deadlines on the same history.
The [current Solo decision](Task0032-abschluss.md#abnahmeentscheidung-für-solo)
keeps the existing grouping, cadence, pacing and factor domains. Qualification
of the other boards and physical acceptance remain separate.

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
