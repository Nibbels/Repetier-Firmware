# All-off wrap and restart: exact #1953 component evidence

Main acbca7e8a2a9438274995afefa1d8274ec37ad54, Repetier subtree 7512d86748562234ac07e8eb643c5f322fee8bad, artifact 15947925526 ZIP SHA256 154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0. All three canonical gates green. No production modification; sole production writer Task0032.

[Executed fixture](alloff-restart.py) at archive commit 8b4b28c52a4f6c2feecdfc7c3b7b90242c1ff341; [CI 47576054660](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47576054660), all four jobs green, 28/28 cases. Verify exact source tree and ELF/flash instruction identity; reuse pinned Task0032 interpreter, NormalTimer, WarmAdc, WarmPeripherals and real global/PID initialization. Restricted no-motion, no-UART component dispatcher executes actual PWM/OVF/ADC vectors and explicit regular serviceTemperatureTick calls at actual posted ticks; real return stack, I bit, SEI/RETI deferral and register-restoration checked. Warm declared all-off state with live Timer5 progress, plausible cached readings, valid pre-wrap tickets, conditional admitted tune and positive target but no positive duty. No claim that this initial state is established by boot or scan caller. Prior host heater-lease-integrated.py tests already cover logical wrap semantics; new witness executes linked production code with actual conversion/read chronology and real regular pass, not host extraction or synthetic ADC publication.

## Results

T3/T5 start at 65528, both physical wraps at cycle 2045. In held modes real HeaterSample::read reserves old ticket, then actual setHeaterDuty is called after wrap and denies any new duty. Old state 31 becomes Busy only (4); inactive compare flags remain sticky (14), only TOV3 cleared. Releasing old object, diagnostic read can return true but index remains 255 and positive duty remains refused. In held-newer cases the old object stays live across wrap and an actual newer eligible ADC publication for the same channel; state 7 retains valid+fresh+busy but no reservation, so old consume still fails. Release changes state to 3, retains fresh data. Then regular pass acquires new ticket.

First ADC batch started before wrap and completes via 32 actual ADC reads, publication has no valid/fresh ticket; the first coherent new batch start is retained. In publication modes actual ADC publication first processes wrap, no explicit old object operation. First regular pass sees no authorized selected channel, remains off, but real completed all-off pass renews T5 and feeds watchdog. Subsequent passes grant positive partial duty (64/128/192 depending on fitted channel), consume tickets and renew T5; actual GPIO rise/fall after fresh grants, never before. All selected channels together and individual channel cases. In held-newer first regular pass occurs after actual eligible publication and old object release; it can grant immediately. Three actual regular passes per case. No terminal expiry, no timer0 COMPB/OVF coalescing, no ADC locked-result loss. Inactive compare flags cleared only on actual first grant, no active compare W1C. Finite model, not global worst-case guarantee.

| Board | Cases | Max measured wrap to first complete selected-channel grant set (clocks) | Max observed stack in restricted fixture (bytes) | Max COMPB rearm delay (clocks) |
|---|---:|---:|---:|---:|
| RF1000 | 6 | 1753276 | 239 | 280 |
| RF2000 | 8 | 1766490 | 248 | 275 |
| RF2000v2 | 8 | 1769735 | 248 | 166 |
| RF2000-X44 | 6 | 1755982 | 247 | 96 |

Largest measured wrap-to-last-initial-grant 1769735 clocks =110.6084375ms (RF2000v2 publication-all), includes waiting for the actual next regular tick. Observed stack is not global stack qualification. Full raw reports preserved as gzip/base64 in [alloff-reports](alloff-reports/), with original byte counts and SHA256, reconstructed from every contiguous CI log chunk. Next independent archive decoder and exact per-grant reservation/retirement/stamp pairing; do not infer general entry delay or unconditional startup/all-off liveness from finite observations.

## Resume

Derive bounded recovery for a healthy stationary all-off wrap with already-live progress clock and established regular pass entry requirements. Verify initial invalidated batch + complete post-wrap ADC rotation, distinct publications between successive actual reads, matching ticket/consume/grant and all-off completed-pass progress without positive authorization. Keep arbitrary physical fault, missed service, initial boot and new wrap outside scope. Then close actual outer service interval with Task0032. releaseProof=false.

Independent archive decoder first attempt (47576822185) stopped on a report-schema mismatch: wrapClear is a singleton list, not a row. Correct only the decoder, no change to executed fixture or assertions. Rerun pending.
