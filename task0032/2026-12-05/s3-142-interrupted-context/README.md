# S3.142 prepared interrupted-context E response refinement

Not qualified or integrated. Base d9424b515673128d2348cba3c93a5c1f74cc2044; current analysis preimages match the older response.patch.xz exactly. Reuse its general context bound without the PWM phase refinement. Keep old sum as unrestrictedSumUpperCycles. Archive files are the complete postimages for:
- tools/task0032/advance_service.py: preimage 074f0301e3e611ea56edae4542291467400b3017
- tools/task0034/irq-mask-cfg.py: preimage afb6ca0ae95e1cf1a574efe4119ba375046fb477
- tools/task0034/test-timer1-exclusion.py: preimage 4a992547600bcd9c835515e0459436623f49664f

Separate Timer1 paths to next admission from those returning first; validate incoming edges at the E-only CLI resume site. Include every I-enabled resume PC (delayed admission included), except this E-only site for lower-priority carry-in. Retain all previous normal-motion, sticky enabled flag, nonnesting and ownership premises. No phase-dependent PWM assumption and no firmware changes. Run all three exact-SHA workflows after S3.141 green. Check live HEAD and original blob hashes before applying. Previous old-image general bounds 3639/4121/4121/3722 cycles are reference only, not current-image results. No rate selection or releaseProof claim.

Separate numerical opportunity, not in prepared patch: from S3.140 exact IRQ ledger the first compatible normal Timer1 cover h with demand(h)<h is 15979/18875/18875/17679 cycles (RF1000/RF2000/RF2000v2/X44), compared with current diagnostic lower search limit 20000. Recheck source induction and actual certificates before modifying horizon search.
