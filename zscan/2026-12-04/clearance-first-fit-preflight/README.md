# Clearance to first fit preflight

The numerical interference and Timer1 analyses below use the exact
[Canonical #1870 AVR inputs](https://github.com/Nibbels/Repetier-Firmware/tree/b601796cbefc1e30e3eff7c33d60e1141ef07ec5/zscan/2026-12-04/mesh-persistence-9c1a9fda).
The separate host witness uses the Homing draft source. The next software
qualification belongs on the verified development integration SHA of
[PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128).

## Last move and Timer1

The successful guarded scan path performs one settled Timer1 validation
after the last physical Z pulse. `finishMove` then publishes DIRECT_IDLE.
`runScanMove` waits for that state, checks the reach/driver/reference result
and clears scanInProgress before it returns. The clearance measurement is
armed after that return. The final validation requests a 1,000-cycle
Timer1 TOP. A sticky compare can create a service-only continuation.

On the exact #1870 binaries under the stated healthy queue, direct and
correction assumptions, partial-scan Timer1 recovery has these own costs
on all four boards.

| Path | Own cycles |
| --- | ---: |
| Idle entry with zero continuation | 729 |
| Entry through the temporary OCR1A=61000 write | 210 |
| Entry allowing a 16-bit continuation, excluding nested ISR execution | 785 |

The continuation can enter one linked SEI/NOP/NOP/CLI interval. Its own
cost leaves up to two nested admissions to charge. The conservative
RF2000v2 sum of 210 to the temporary write, 1,197 for the general returning
foreground mask, 1,592 for a phased PWM carry and two 15-cycle dispatch
allowances is 3,029 cycles. That sum is above a 3,001-cycle idle period.
It provides no counterexample. A correlated admission bound or a
tighter returning-mask bound for the actual clearance pump is needed to
prove retirement of a sticky continuation and admission to the idle model.

## Fit and heater service

OCR0B writes advance by +64 and preserve the 4,096-clock equality lattice.
Allowing an inherited sticky flag and arbitrary initial lattice phase
preserves the worst conditional elapsed fit bound of 1,078,867 cycles
(67.4291875 ms) once stationary Timer1 is established, with the other stated
admission conditions. A fresh COMPB flag reaches the next OCR0B write
within 3,980 cycles in the worst fit case against the strict 4,031-cycle
deadline. The numerical fit result therefore no longer requires a clean
COMPB history. It still needs idle Timer1 and a valid time budget for
heater renewal before and after the call.

The host witness instruments the actual pressure and ADS1100 scan source
with a modeled foreground and Z executor. It accepted settled conversion
reads at +254, +384 and +514 ms after modeled clearance return and entered
the first advance at +515 ms. The uninstrumented control matched the
result. A separate actual-HAL experiment supplies completed fresh thermal
grants every 100.096 ms across 6,256 timer phases. It admits five or six
grants before the fit. Omitting one scheduled grant yields a 200.192 ms
gap and triggers fail-off in the replay. The nominal service schedule is
an experiment input. The output supplies no hardware deadline guarantee.

The open lease condition is the age of the last successful OCR3 grant at
fit entry plus the surrounding work until the next successful grant.
The worst fit leaves 2,119,853 cycles (132.491 ms) for those terms under
the four-tick lease guard and an additional quantization tick. Timer5
progress requires its own successful renewal witness. A pending
temperature flag can arrive just after the periodic check. A temperature
pass can finish without a fresh consumable ADC sample, so pressure timing
or completion of a periodic pass alone establishes neither renewal age.
The WaitHeater command context can add temperature output and LCD work
around the scan. Use a powered bed with released keys and no outstanding
heat-wait command as the initial comparison case.

## Reproduction

The retained ZIP includes the Timer1 symbol and instruction analysis, the
arbitrary-phase composition, the actual-source host witness and each
result. Supply the archived exact #1870 input members to the two linked
analysis scripts. The source witness takes the pinned firmware checkout
listed in its result. Consult the entry proof for archive SHA and the
inputs and assumptions carried over from the stationary-fit analysis.

[Reproduction bundle](proof.zip) · SHA-256 `d51bc30fdc6d2b83be6dd445d7f374175193670b73edde8f27ef9830392e1bd0`.
