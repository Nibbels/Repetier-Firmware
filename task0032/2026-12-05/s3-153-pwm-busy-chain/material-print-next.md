# Next material-print obligation: first PWM busy window

Source/image basis: exact #1941 report and S3.153 fresh-flag formula. The first 4031-clock window has no older PWM carry, but still includes one lower non-PWM carry, all T1/E intersections, the shared open-credit convolution, extra resumed reserve and the OCR0B endpoint. With one Timer1 and 1/2/3 COMPA invocations:

| Board | 1 E | 2 E | 3 E | Deficit for 2 E |
|---|---:|---:|---:|---:|
| RF1000 | 3767 | 4039 | 4311 | 8 |
| RF2000 | 4077 | 4367 | 4657 | 336 |
| RF2000v2 | 4077 | 4367 | 4657 | 336 |
| RF2000-X44 | 3798 | 4067 | 4336 | 36 |

These are failed sufficient inequalities where above 4031, not physical misses. For one T1 and two E invocations, the unrestricted D1(u) at u=0..4 is RF1000 2054/2314/2326/2327/2329, RF2000-family 2060/2325/2337/2338/2340, X44 2035/2284/2296/2297/2299. To close by class-specific D1 alone (same other terms), upper caps required for every respective open allocation are RF1000 2314/2316/2318/2320/2322, RF2000-family 1997/1999/2001/2003/2005, X44 2256/2258/2260/2262/2264. Formula: 4031 - (lower + 2*Eown + 5*(1+2+2) + targetPrefix) - D0(5-u) - entry. The existing per-class complete/blocked own caps do not reduce these charges; the arbitrary fragment is the active cap. Need new *class-constrained* partial/entry/return curves or genuinely correlated E arrival and actual blocked-path evidence, not a scalar subtraction from D1.

Code entry points: tools/task0034/irq-mask-cfg.py inventory (cumulative_vector) and tools/task0034/timer1_path_budget.py landmarks/analyze. Existing path tags overapproximate complete paths. For a restricted cumulative curve, at minimum exclude all states carrying forbidden linked landmarks and preserve every feasible partial path (including any prefix/suffix), not merely remove entire classes from a final scalar. Independently validate graph/paths and exact source semantics; do not constrain an invocation from a landmark not necessarily visited. Keep unrestricted D1 intact. Physical E group causal ordering and cooldown may alternatively reduce two-callback overlap with T1 but have not yet been proved. No production modification; S3.153 hosted qualification still required.