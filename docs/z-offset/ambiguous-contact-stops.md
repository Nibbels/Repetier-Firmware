# Ambiguous coarse contact stops: confirmation, retreat and one retry

Host research on the PR #127 point fixture at firmware reference 052d68f.
A contact decision, a measured height, and clearance for XY are three
different endpoints. This experiment runs at fixed XY. It neither writes
a mesh nor authorizes lateral travel. [Previous grid and release evidence](scan-release-and-grid-results.md).

## Paired experiment

[Decision replay](../../tools/scan-ambiguous-stop.py) instruments the actual
ADC, pressure preparation, coarse approach and mandatory slow-settled
sample. A stop is ambiguous if fewer than two readings (the trigger and
the mandatory fresh reading at the same Z) show a signed drop from the
preceding approach position beyond 22 + 0.005 × elapsed_ms. This models
±10 digits of sample noise, 2 digits of rounding and ±5 digits/s drift.
The known plant root is used only for scoring. Firmware motion admission,
the absolute/relative force limits and fresh local zero are retained.

The matched-matrix and grazing-matrix inputs are the same as the previous
study, respectively 1,920 and 576 trials per noise amplitude. On 0/±5/±10
noise, 192/444/1,068 and 44/55/188 initial stops were ambiguous. Policies
start with the identical seed, sample history and initial position. The
runner asserts agreement on the first stop and vote count. Within a retry,
time, ADC sequence, noise generator and remaining retry budget continue.
There is one point restart at most. A restart returns to the original
known clear position, consumes a retry, resets point state, takes a fresh
settled local zero and uses guarded approach admission again. This is a
same-XY point experiment. It does not simulate full HBS retry homing.

All decision comparisons finish by returning to the same original
clearance and taking a stable three-reading window (including bounded
repeats). Reported total ms include baseline, approach, unsuccessful
classifications and final window. The host mock executes movement
instantaneously; actual travel, acceleration and homing time must be
added for printer time. The CSV also reports extra round-trip Z steps.
No policy deliberately loads the nozzle during stationary confirmation.

| Action after an ambiguous stop | Shallow-geometry ±10: supported and cleared /188 | Of 39 initially ≤1 step deep, supported at the same Z | Mean total ms over all 188 | Maximum simulated compression (digits) |
| --- | ---: | ---: | ---: | ---: |
| Stop and clear | 0 | 0 | 1,883 | 32 |
| Third fresh sample, require two of three | 6 | 4 | 2,169 | 32 |
| One normal restart | 55 | 7 | 3,494 | 7,463 |
| Restart capped at the original stop | 9 | 7 | 3,301 | 32 |
| Third sample then normal restart if unresolved | 102 | 9 | 4,411 | 7,488 |
| Strongest previous approach observation | 15 | 11 | 1,883 | 32 |
| Strongest observation, third read only with one vote | 18 | 14 | 1,904 | 32 |
| Strongest observation then fine-capped restart | 22 | 18 | 3,283 | 32 |

The maxima refer to compression in the linear plant through the common
clearance endpoint, before any fine height measurement. They are not force
or positioning bounds for real hardware. In the baseline all 188 comprise
144 free stops and 44 already loaded, including 39 shallow. The normal
restart found actual contact after 46 of the 144 free stops; a useful
second attempt need not confirm the original stop. The capped retry can
never recover a truly free stop by moving to its original depth. The
fine-capped retry may advance at most five further steps (3.91 µm at
1,280 steps/mm), only on a fresh attempt and after landing exactly at the
old depth and passing the ordinary checks there. In the ±5 grazing matrix
both the normal and fine-capped restart recovered 33/55 ambiguities,
but the maximum load was 7,488 vs 525 digits respectively. At ±10 on
the matched matrix, all 1,068 ambiguities were still free. A third
sample supported none; the normal restart recovered 252. Under noiseless
drift the same false trigger could recur after a fresh zero: the normal
restart recovered none of 192 matched ambiguities. A change in waiting
time also changes subsequent noise phase; do not generalize a win for
one strategy on one seed grid.

## Why an earlier reading can help

For a previous reading q_i at conversion start t_i and a stopped reading
q_j consumed at T, the signed evidence is

    q_i − q_j − 22 − 0.005 × (T − t_i).

An entirely free signal satisfying the envelope cannot make this strictly
positive. Over completed downward moves, the most informative prior
observation maximizes q_i + 0.005 × t_i. Retain one prior reading and its
start time, compare using bounded unsigned time differences and widened
signed arithmetic, and discard it at point reset. The host experiment
also keeps the immediate predecessor for the paired comparison. Raw
timestamps are never ordered across rollover. With zero supported stop
samples a third cannot produce two votes; with two, no extra read is
needed. Both comparisons refer to a common prior and are correlated.

There is an identifiability limit even with perfect timestamps. With
unknown bounded error ±N, a free tip and a tip loaded by F ≤ 2N can give
identical repeated stationary readings: assign −F/2 error to the free tip
and +F/2 to the loaded one. Repeating that reading cannot distinguish the
two without further assumptions about noise. At 25.6 digits/step and N=10
this example covers up to 0.78125 step (0.61 µm). A single additional
sample was useful on some seeds but grants no deterministic existence or
height proof at that scale.

## Follow the contact into the existing height measurement

[Outcome replay](../../tools/scan-ambiguous-outcomes.py) at fd3aa7b lets
a supported stop continue with a fresh conversion into the existing coarse
release, fine reapproach, fine release and settled inter-point retreat.
Retry depth caps apply only to the researched coarse retry. This endpoint
requires both measurePoint and retreat to complete. Full HBS coordination
and a later retry after failed release are outside this run. The acceptance
precision below is the previous research criterion of one Z step.

| ±10 fixture / policy | Ambiguous | Supported | Completed point + retreat | Completed error >1 step | Largest completed error (steps) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Grazing / third sample | 188 | 6 | 4 | 0 | 0.625 |
| Grazing / normal restart | 188 | 55 | 16 | 9 | 11.625 |
| Grazing / strongest prior + conditional third | 188 | 18 | 9 | 3 | 1.875 |
| Grazing / strongest prior + fine-capped restart | 188 | 22 | 14 | 10 | 11.625 |
| Matched / normal restart | 1,068 | 252 | 136 | 74 | 24.125 |

For matched ±10 the other three tested policies supported zero stops.
The normal restart's 24.125 steps equal 18.85 µm in this fixture. On all
1,068 cases the simulated elapsed time averaged 8.578 s, including failures.
A genuine contact does not resolve height drift in the existing release
sequence. Contact counts alone would materially overstate progress.

## Disturbances and failure semantics

On 48 continuously free traces within the assumed bounds, the strongest
prior plus conditional third accepted none. An imposed −50 digit offset
on the first downward movement that persisted while the tip stayed free
yielded 48/48 false contacts. It violates the additive drift bound and
survives waiting at the same Z. In a separate 48-case bus challenge, 32
ambiguous stops requested a third reading; all 32 injected bus faults
terminated without another approach or classification success. Sixteen
already-supported stops never requested this reading. Conversion jitter
and four-read correlated bounded noise produced no free-space acceptance
in the tested 48-case matrices apiece.

[Retrospective unload witness](../../tools/scan-stop-unload-witness.py)
at c28dbf9 reuses the mean at the known clear position after retraction.
For the same stopped reading, require both a prior downward-move witness
and a subsequent rise exceeding the time-adjusted noise/drift bound.
Use the end of the stable window for a conservative interval. This is
available only after retreat. The matched cases gave the same decisions
as the original paired approach witness. At grazing ±10, 395/576 stops
were supported versus 388/576 originally: 13 gained and six lost. All
48 persistent free-space offsets were rejected. If the same −50 digit
disturbance instead disappears on withdrawal, it imitates real loading
AND unloading: all 48 free-space traces then pass. The fixture models
a deliberately aligned disturbance, not its frequency on a printer.

## Decision and handover

Keep the ordinary stop, existing travel/overload protections and clearance.
The strongest previous approach reading and a third conversion only for
one vote are worthwhile **diagnostic** candidates. A single strongest
anchor avoids a general history filter; stable clearance can provide a
second independent movement direction, but shares the same DMS hardware.
Neither observation proves a precise height. Reject a universal rule
to wait longer, relax the trigger, or automatically drive deeper on an
ambiguous stop. The capped fresh retry has lower possible penetration
but poor recovery of truly premature stops. A normal restart can find
contact at substantial load, and even completed fine releases can return
inaccurate heights. Select no firmware replacement from these results.

The next discriminating host experiment is to carry signed approach and
withdrawal constraints into one height interval on the **same** trace and
score completed heights and mesh publication. Keep the nominal 1-step
criterion explicit. Report the yield at other error tolerances in µm so
the owner can choose the physical requirement. Include correlated
force pulses, reversal play and a shifted/relaxing root as counterexamples.
If a nuisance is motion-synchronous and indistinguishable from contact,
record that limit and require independent physical evidence before relying
on it. HBS and ZOS host suites passed. No hardware run or production change.
