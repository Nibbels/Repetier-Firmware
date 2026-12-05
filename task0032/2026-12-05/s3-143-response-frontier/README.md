# S3.143 — inverse Timer0 response ledger (offline research)

Executed on the SHA-verified canonical #1924 artifact 15928687196, integration revision d9424b515673128d2348cba3c93a5c1f74cc2044. This is diagnostic work while S3.142 qualifies, not a production change or a general workload certificate.

The script reproduces the existing full-wire interrupt charge and finds the smallest compatible strict normal horizon H using the same fixed costs and the same count premises. No arbitrary 20000-clock lower limit is necessary. For the *same* settled ready-clock pure-E two-group epoch, the normal-H and response restrictions imply these revised period ranges:

| Board | H | Nominal P (cycles) | Conditional nominal E microsteps/s max |
|---|---:|---:|---:|
| RF1000 | 15979 | 16108..49300 | 993.295 |
| RF2000 | 18875 | 19004..46404 | 841.928 |
| RF2000v2 | 18875 | 19004..46404 | 841.928 |
| RF2000-X44 | 17679 | 17808..47600 | 898.473 |

The unchanged wrap response upper limits remain 12688/13938/13938/12877 clocks. The no-lead-tag sensitivity is not used as a new certificate.

More importantly, invert the existing response charge to derive the available Timer1 own-cycle budget for independently bounded counts N1 and Ne of intersecting Timer1 and COMPA invocations. For each compatible response window, let n be the COMPB count envelope, k=2+N1+Ne+n. Subtract visibility, target entry, lower/equal carry, Ne complete COMPA costs, COMPB costs, D(k) cumulative foreground and 5k resumed-instruction allowance. The remaining cycles are a sufficient upper limit on total Timer1 own work, *conditional on those independently established counts and all existing premises*. This generalizes the arithmetic beyond one or two groups, without claiming their arrivals. For RF2000 at 16319 clocks, with three Timer1 and zero/two/four COMPA invocations, available total Timer1 budgets are respectively 10251/9671/9087 cycles. With four Timer1 and two COMPA they fall to 9661. Compare pure-E with lead-tag bound 3357 cycles per Timer1 invocation. Thus the useful next work is class-specific arrival/count and response tightening, not increasing a guessed grouping limit. Current representative mixed/transition report envelopes remain too loose for a general deadline proof. Do not equate this with a demonstrated deadline failure.

The 0..15 cumulative foreground table limits the diagnostic; a higher count is not considered unless separately composed or recomputed. The chosen window is one witness, not a bound for unproven counts. No production cap, motion packing decision, heater policy or hardware action. releaseProof=false.

Reproduction: execute response-frontier.py with the canonical ZIP and a destination JSON. Local output SHA256 5fcbf00b2a17c2707f98bd045075a1d33fa29256506b621a15647342063c6766. Script SHA256 7597effeabd26c5349891425163a53c6f100e8c1b7aff03ba2f83a4cc0398d3b.
