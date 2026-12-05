# Exact-image stationary rearm induction and overflow service — 2d3b1643

Reproduced on canonical commit 2d3b164321a34e41ec2d3a1ee325ec5fda55a82e (#1920),
artifact 15908960699, SHA256 69049d27e2d053f6418c48c578d7f27b36601dfcb3b8b6f695f0a2e0d77369e6.
[Successful archive-only run 47469276471](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47469276471).
Full prefix and response report plus aggregate foreground witnesses for
N=0..20: rearm-2d3b1643/manifest.json (decoded lengths and SHA256).
Source: rearm-induction.py, pending-mask-work.py. No production modification.

## Premises and distinct endpoints

Continuous healthy stationary ownership: empty queue, direct idle, correction
zero, no carried motion remainder, E compare disabled, valid clock and object
ownership, no additional enabled source or individual masking of the modeled
vectors, all modeled ISRs nonnested. A terminal safety transition is not a
healthy cadence obligation. Initially ordered COMPB/OVF chronology; one
Timer1 release every >=3001 cycles. The induction below preserves these
properties after establishment; it is NOT a general initialization proof
from arbitrary overdue compare flags after motion.

Timer1 own full body <=729 cycles; temporary OCR1A=61000 write prefix <=152
cycles on all four images. Both bind to actual ELF DWARF state offsets,
including scanInProgress_=false at stationary fit, and all 108 disjoint
healthy Timer3 compare/mask patterns on each image. Prefix uses the older
verified linked branch-edge cycle accounting. Compare-tail report from the
same image is <128 cycles. The lower COMPB carry bound uses the checked
nonstoppable idle/direct guard, not a generic unqualified motion path.

Let H=729+15, T=3001, Q=4096, F=64, E=15, P=phase-restricted nonstoppable
PWM body peak, L=max lower ISR body+15, A=body-through-OCR0B write bound.
Let B_n be the aggregate foreground cycle bound with at most n eligible
instructions during a continuously visible/enabled pending request. This is
computed from the actual interprocedural SREG.I and delayed-enable graph,
not n times the maximum continuous mask. The timer3WrapCorrelated variant
reuses the existing clock snapshot proof (initial sticky flag arbitrary,
at most one wrap inside the fully masked bounded snapshot). Closed masked
callees are charged in full; return to any actual caller continuation is
a conservative overapproximation. Unknown/changed I returns or unclosed
masked contexts reject the analysis. Starting inside a masked macro charges
the entire macro conservatively. Initial/in-flight and mandatory resumed
instructions after RETI are covered by the eligible allowance.

Timer1, highest eligible source in this state: temporary TOP write response
<=2+max(P+E,L)+B_2+E+152 < T. The temporary TOP then prevents another old
equality while the nonnested bounded body completes. The final TOP is at
least 3000 and the linked tail fits the TCNT1+128 guard. Thus no extra
Timer1 flag/overlap in the established idle sequence.

For a pending COMPB in a Q-cycle horizon, distinguish three carry cases:
A: no lower ISR running at visibility, at most one old T1 job plus two
releases; B: a carried other lower handler; C: the previous COMPB body.
At selection of a lower vector there is no visible pending T1. Include
two cycles of T1 flag phase. In B/C, Q+L+2 < 2T and Q+P+E+2 < 2T
respectively, so at most two T1 jobs interfere. No other lower IRQ may
be selected while COMPB remains pending. With the conservative allowance
B_4 (initial plus up to three post-RETI instructions), define

S = max(F+3H+B_4+E, F+L+2H+B_4+E).

This bounds equality-to-body-entry in A/B. In C, the preceding equality
was Q earlier. By induction the delay from this equality until the
previous body returns is at most S+P-Q (includes flag visibility in this
case; do not charge it again). C therefore preserves S when

P + 2H + B_4 + E <= Q.

Check S+A < Q, so actual OCR0B+=64 occurs before the next equality;
S+P < 2Q, so at most the immediately preceding body can carry into
the next equality. A body can return AFTER the next equality; that
is not itself a missed OCR rearm deadline. The proof deliberately does
not assert return <Q.

| Board | T1 temporary write response | OCR0B write response | Rearm slack | COMPB return response | Carry-induction slack |
|---|---:|---:|---:|---:|---:|
| RF1000 | 2269 | 3189 | 907 | 4400 | 504 |
| RF2000 | 2723 | 3399 | 697 | 4857 | 47 |
| RF2000v2 | 2723 | 3399 | 697 | 4857 | 47 |
| X44 | 2417 | 3232 | 864 | 4548 | 356 |

All units cycles at 16MHz. Four-channel carry induction does NOT close with
the unrestricted foreground bound; it uses the checked Timer3 wrap refinement.
Rebind after every relevant binary/layout/IRQ/foreground change.

## Timer0 overflow and ADC

From ordered COMPB chronology, a PWM job can intersect an interval W only if
its equality lies between start-(S+P) and end. Count floor((W+S+P)/Q)+1 jobs;
T1 <= floor(W/T)+2, one other lower carry, plus B_n for initial/resumed
instructions. Consecutive PWM invocation event frequencies use the actual
private counters (frame128, compensation62, publication>=32, key two of
four). Use minimum of peak and proven additive event envelope. The computed
sufficient horizon to acknowledge an OVF is 5732/7007/7007/5901 cycles,
strictly below 16384; the horizon includes the conservative flag phase.
This is an established stationary continuity bound, not an arbitrary
clock initialization or all-motion wrap proof.

Even with COMPB carry, the second subsequent equality occurs >=8192-(S+P)
cycles after the preceding ADC restart, >1792 warm conversion clocks.
Thus at most two COMPB periods per successful conversion in this scope.

| Board | Per-channel publication gap upper (ms) | Prior reservation lateness allowance (ms) | Reservation-to-consume allowance (ms) |
|---|---:|---:|---:|
| RF1000 | 33.043 | 67.053 | 50.557 |
| RF2000 | 65.840 | 34.256 | 17.760 |
| RF2000v2 | 65.840 | 34.256 | 17.760 |
| X44 | 49.436 | 50.660 | 34.164 |

These are sufficient conditions for distinct sample ownership and <=100ms
sample age using 32 conversions per batch, channel cycle length, 391-COMPB
temperature period and timer3 /256 quantization. They are NOT proved caller
service latencies. In particular 4-channel worst prior-reservation lateness
allowance 34.256ms is still smaller than the conservative numerical wall
bound before other foreground. No release sign-off. The more favorable
33-comparison-per-batch proof in adc-cadence.py requires a short foreground
mask throughout the entire publication interval, not merely inside fit.

## Open

Establish chronology (or bound re-acquisition) through the actual motion
retirement and pressure settle; tighten joint thermal scheduler reservations,
consumption, lease/progress grants including all foreground/allowed host
paths. No blanket loss-free UART guarantee from OVF admission. A separate
finite phase probe is prepared. Rebind on later qualified integration images;
the changed 85-byte motion slot/ramp layout must not inherit 93-byte
transition fixture offsets. Physical hardware and full system release gates
remain with their assigned owners.
