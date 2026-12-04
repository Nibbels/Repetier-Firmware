# Free-running Timer0 service during a pure-E stroke

The bounds apply to uninterrupted ordinary queued RF2000 motion with one nominal E microstep per base group, one direction, zero pressure lead during the stroke and regular ECMP with per-group magnitude at most 419430 / 8388608. Timer0 free-runs at CPU/64 with a fixed prescaler phase and an unchanged physical period of 36 ticks. The E owner remains eligible whenever its same-direction debt is positive. Retiming, inhibition, lease expiry, calibration changes and other independent E writers end the epoch. The previous gate proof covers entry with unknown direction, retained cooldown and signed material error of at most one. See the adjacent `gated-stroke.md`, the exact-image response and gate-spacing inputs, and the canonical advance-service report.

For RF2000 CI #1906 the ELF SHA-256 is `42afb5408ff48286cfe864538e4e039b09f41c91c632876a395319a5d8cf3596`. For RF2000 CI #1907 it is `8df15b9ae1cde1161d5fd3b3337431da3dcc240665d13459708da71d6ba9cc9f`. The independently checked 69-byte native candidate `957e8f378ca234cdc28f5b726185cfafcadce3243cbcc1cfd6b7200fb89e766b` has the same numerical E and gate contracts. Results for a subsequent build require its exact-image contracts.

## Service in a continuously busy window

H marks the end of the normal Timer1 pending-E gate, before the base. G is the following normal slot's sampled pending-E flag. A is the effective base publication or arm. The linked gate proof gives Hᵢ → Gᵢ₊₁ ≥ Pᵢ+401 and Aᵢ → Gᵢ₊₁ ≥ Pᵢ+134 CPU clocks for consecutive slots of one pure segment. Pᵢ is the earned nominal interval. Both application images give at least 2305 clocks in the two concrete 168-base strokes.

Let R be the upper bound from visible enabled OCF0A to E selection and C=283 the complete E invocation bound. The aligned, short-clock action consumes one physical E step. It samples TCNT0 after the rising edge and programs OCR0A for that sample plus 37 ticks, including the prescaler guard. The visible flag occurs no later than 38 grid ticks after the sampled counter tick. Thus W=2432 clocks. This bound also covers a short guard on a previously ready clock. A retained direction cooldown is dealt with in the five-group startup.

With the CPU clock origin placed on the prescaler grid, a scheduling sample at t yields a visible flag by 64⌊t/64⌋+W. The next E selection and its scheduling sample complete no later than this plus R+C under continuous aligned eligibility. The next sampled grid tick therefore increases by at most J=64⌊(W+R+C)/64⌋ clocks. This calculation allows a pending E carry-in and charges the complete servicing invocation again. After k free services, the following visible flag is bounded by start+kJ+W. If the last G is strictly later, k+1 physical pulses have occurred by the following H or the debt has emptied. A pending flag at G forces the final pulse through the gate. If that pulse was already selected, the nominal gate must wait until the E ISR has returned. This argument also applies from A for a post-base obligation. The aligned single-gap credit is max(0, 1+⌊(Pᵢ+134−W−1)/J⌋) pulses while needed.

## Long-stroke bounds

At most one regular extra occurs in any 20 consecutive same-direction groups. After a crossing the residual is below the per-group maximum Q, and 20Q<8388608. For the reverse sign use the reflected residual 8388607−r. Any aligned positive post-base debt is serviced at least once before the following H when Pᵢ+134>W.

For consecutive blocks of 20 groups, require Σ(Pᵢ+401)>20J+W. A continuously positive block receives at least 21 pulses by its last H against at most 21 arrivals. If it reaches zero, each remaining ordinary group earns one pulse and at most one further extra is possible. Its ending debt is therefore at most max(initial debt,1). A partial block can add only one accumulated extra plus the current nominal step, so the instantaneous bound is max(initial debt,1)+2 for the whole stroke. One long gap with Pᵢ+401>J+W and 19 ordinary gaps is an alternative certificate for a block. The long gap earns at least two when continuously busy.

A second class gives a two-step bound from settled, aligned entry. Start a 20-gap window at each extra that has 20 following gaps. Require Σ(Pᵢ+401)−267>20J+W. The 267 clocks account for using A → G on its first interval. The first batch supplies two steps, the next 19 supply one each and further extras can first occur in the next group. Continuous service supplies 21, preserving or reducing the debt that existed before the extra. If the motor reaches zero, the remaining ordinary groups can each be paid in full. Thus debt before successive extras cannot increase. The peak between them is at most initial debt+2, including the unfinished last window. For either class a zero-debt aligned entry must have a consumed cooldown remainder and a short outstanding wait. From arbitrary startup error within one or from settled opposite direction, require the first five Pᵢ+134>2688, then apply the qualified stable startup bounds. With at most one extra in five groups the two resulting whole-stroke caps are six and five steps, respectively.

| RF2000 response premise | R (clocks) | J (clocks) | Constant P for ≤3 from aligned rest | Constant P for ≤2 from aligned rest | Alternative single long P per 20, ≤3 | Final credits at P=17458 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original canonical charge | 5804 | 8512 | 8233 | 8246 | 10544 | 2 |
| General CFG | 4121 | 6784 | 6505 | 6518 | 8816 | 3 |
| Correlated PWM phase | 3933 | 6592 | 6313 | 6326 | 8624 | 3 |

At 16 MHz and 280 microsteps/mm the two-step general bound includes nominal E speeds up to 8.77 mm/s. The PWM-conditioned figure is 9.03 mm/s. Numerically lower bounds on each P may be substituted in the window sums. In all cases both end conventions are strict in the underlying time test.

## The two 168-group strokes

The pure-E profile has stationary endpoints, acceleration 1680000 steps/s², minimum requested interval 2305 and nominal segment duration at least 453392 clocks. Its 167 intervals after the first base start at 7232, end at 17458 and include the high-rate plateau. Enumerating every cap compatible with that plateau reproduces one identical sequence for both strokes. The last interval alone supplies two or three physical pulses if needed. Much of the plateau lies outside the slow 20-group class.

| Response premise | Last retract debt, no ECMP / regular | Last recovery debt, no ECMP / regular | Effective final drain clocks, no ECMP / regular |
| --- | ---: | ---: | ---: |
| R=5804 | 3 / 12 | 2 / 11 | 43108 / 119779 |
| R=4121 | 2 / 11 | 1 / 10 | 27857 / 89381 |
| R=3933 | 2 / 11 | 1 / 10 | 27105 / 86937 |

Across the complete eight-frame slice the signed pressure interval is [−4,+3] microsteps without regular compensation, or [−13,+12] with any normalized supported regular ratio. These include the initial positive group, reversal, intervening coast, recovery and final lead of at most one. The inherited 1491908-clock coast establishes full settlement before recovery under the original gate and eligibility assumptions. The original generic drain function `manifest_service.deadlines(max(1,last_recovery_debt),283,R)` gives the reported final durations, including its conservative direction allowance.

## Fast-profile control and reproduction

A fast abstract schedule with P=2305 has its nominal G at 3072i CPU clocks, the previous E scheduling sample at G+128, H at G+220, and the base at G+470. Its programmed compare can be visible at G+2560. Service at the next G is then 512 clocks later and both linked lower-bound inequalities hold. Starting aligned with two steps and zero ECMP remainder, one pulse per gate leaves 21 steps after 400 groups and 201 after 4000. This schedule demonstrates the limitation of the timing premises at the fast plateau. Exact-image scheduling of that interference sequence has not been shown. Separate integer admission caps still apply.

Run the two scripts with Python 3 from this directory.

```sh
python3 free_service.py | diff -u free-service.json -
python3 free_controls.py | diff -u free-controls.json -
```

The timer control independently steps a reduced-grid sticky flag, pending delays, in-service durations, prescaler phases, optional interrupts and mandatory terminal gates. For the two 20-group inductions, the independent ledger explores every permitted extra position, all zero crossings, optional physical pulses and all complete-block histories subject to the proved continuous service count. Neither control uses private G-code or a simulator trace.
