# Conditional thermal completion and outer-work interface on #1953

Exact production acbca7e8a2a9438274995afefa1d8274ec37ad54, Repetier subtree 7512d86748562234ac07e8eb643c5f322fee8bad. Same four green #1953 AVR images. No production modification; sole production writer Task0032. Inherit [regular thermal path proof](THERMAL-PASS-BOUND.md), [stationary/re-entry](REENTRY.md), [numerical fit](../fit-domain-bound-s3151/README.md), [generic line](M360-CHECKPOINT.md) and [preview](PREVIEW-BOUND.md). No new service checkpoint implemented.

## Sparse interrupt accounting

[thermal-compose-1953.py.xz](thermal-compose-1953.py.xz) SHA256 compressed 1e053bbbe0a7387f8a8abf8c6c079b50306d63d609c418249931670267d6b018, expanded 0b491ac5ca4837ba330226307e72937fecda19b5ea6a55aff192370e5084d898. Local raw report SHA256 793b2310f133ba479ed83719a619f5838ae850b812328c1de1861564599866a8 (46959 bytes). Exact previous thermal/steady reports pinned. Reconstruct admitted thermal graph and verify all reachable instruction owners including tail transfers (no linked serial owners and no direct UDR/UCSR0B store); valid ABI/object-address premise remains. Host/source checks bind the reviewed PWM recurrence to exact prepared HAL and canonical event inventory. With n consecutive intersecting PWM jobs, charge base+entry n times and at most ceil(n/128) heater frames, ceil(n/62) compensation, ceil(n/32) ADC batch publications. Key scans follow two on/two off (post-increment bit4, step2); max count 2 floor(n/4)+min(2,n mod4), not an incorrect minimum two-job separation. Use minimum of this conservative sum and n times established phase-restricted peak. All costs nonnegative. 73245 finite exhaustive phase/interval-count controls, n=0..256, arbitrary valid phase/counter and 62/63 compensation alternation; the general formulas follow from periodic pattern and minimum event distances. ADC skipped conversions can only reduce publication count. Existing valid stationary flag-spacing and nonnested IRQ-entry premises; charge ceil(H/min spacing)+3 timer jobs for carry/endpoints. No production IRQ work added.

During regular thermal pass no ordinary RX consumption or new TX publication, so inherit healthy RX<=129 and UDRE<=66 total jobs, including carry and empty. Use coarse body+15 cost for every TX job; all unsuccessful/fault/resync epochs excluded. Compute strict finite-window response fixed point H>own+demand(H). New bounds:

| Board | Last reserve wall clocks | Complete pass wall clocks | Latest accepted service entry from tick equality | Sufficient entry delay after actual tick post |
|---|---:|---:|---:|---:|
| RF1000 | 100009 | 160064 | 1206764 | 1202818 |
| RF2000 | 191560 | 267671 | 827965 | 823491 |
| RF2000v2 | 191560 | 267671 | 827965 | 823491 |
| RF2000-X44 | 114895 | 188630 | 1052445 | 1048330 |

## Conditional induction contract

At a healthy steady-epoch temperature tick equality t_i, P=391*4096; assume predecessor pass complete and no old unaccounted pending tick, valid continuous clock/grant state, no other temperature owner. Source: only serviceTemperatureTick takes flag, sole Timer0 publisher. Tick post occurs no later than its COMPB return bound J=3946/4474/4474/4115. Let R=P-G-1 be established reservation deadline, A=6250*256-batch_age-256 consume allowance, L=1597183 progress deadline <P. Require the actual accepted serviceTemperatureTick entry at most min(R-Breserve,L-Bfull) after equality, sufficient if entry after actual post <= this limit minus J. Bfull<=A, so each actual reservation-to-consumption duration fits conservatively within the complete invocation bound. R<P and L<P imply tick clearance and complete regular pass return before next nominal release, preserving no old pass carry as an induction hypothesis. For the lease arithmetic use previous [thermal contract](../thermal-service-f92f669b/README.md), including valid fresh publication, continuously live powered-channel clock witness where required, no other reservation owner, matching sample consumption and positive grant/progress prerequisites. A normal return may in fact refuse authorization or duty; do NOT infer successful grants solely from runtime bounds. All-off wrap/rail/fault/first-demand authorization separate. The above is a sufficient entry requirement (RF2000/v2 51.4681875ms after post), not an established maximum delay in current caller.

## Joint residual work sensitivity including the actual thermal prefixes

Same-image conditional fixed deadline windows: assume at most one ordinary receive visit consuming <=127, healthy RX<=256 incl carry; at most 64 additional foreground TX bytes (explicit unproved scenario), plus one complete generic M360 line of <=53 bytes when present. TX count deliberately overcharges both data and empty jobs by N+65 each for N newly published bytes. Existing single-producer poll lemma <=664*N+2*total IRQ jobs. Charge fit 282624 if present, each preview 142246, report nonpoll <=32994 dual /32979 single. Charge the corresponding actual thermal prefix or full pass own bound in the same full-window ledger, never sum independently chosen wall margins. Remaining other own-work / non-IRQ wait requirement is min across reserve and completed progress horizons; strict -1 inequality. Consume duration is already covered by separate pass-only bound. These classes are illustrative, not proven reachable or complete.

| Board | fit only | fit+1 preview | no fit+2 previews+1 line | fit+1 line (no preview) | no fit+1 preview+1 line | fit+2 previews+1 line |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 381791 | 239545 | 301470 | 303338 | 443716 | 18846 |
| RF2000 | 146272 | 4026 | 65936 | 67804 | 208182 | -216688 |
| RF2000v2 | 146272 | 4026 | 65936 | 67804 | 208182 | -216688 |
| X44 | 281739 | 139493 | 201418 | 203286 | 343664 | -81206 |

All in clocks. Even a single full preview adjacent to the worst fit leaves only 4026 clocks (0.251625ms) on RF2000/v2 in this conservative example, before ordinary parser/UI/DMS/features/caller work. Separating fit and receive preview is a much stronger candidate than trying to optimize numerical fit again. Two previews and one line without fit leave 65936 clocks (4.121ms), still not a proven caller bound. Need Task0032's ordinary parser/admission proof and explicit actual service boundaries / reachability / ordering. Do not remove/reorder emergency processing, add generic reentrant callbacks, or expand hardware deadlines based on these requirements. No deadline miss inferred from a failed sufficient inequality.

Local composition and independent [hosted reproduction 47572868472](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47572868472) passed (job 145839476387, exact archive commit 2fa354027191c71500bc9187f56025eb00e14545). Raw local and hosted report SHA256 match. Full [compressed result](thermal-composition-1953.json.xz), 2084 bytes SHA256 f7485bdc98e62ddd60ec65dfb657dce179f86a3f147881ec6f2b4c7379e1856a. releaseProof=false.
