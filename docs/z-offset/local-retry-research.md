# Same-XY HBS recovery after lost apparent contact (2026-12-03)

Continuation of [full caller retry](caller-retry-research.md). Host-only actual caller/pressure/probe source extraction; simulated ADC and instantaneous motion/homing, no firmware change.

## Candidate

[scan-local-retry.py](../../tools/scan-local-retry.py) reuses the full caller fixture. Only the early fine-floor veto can select this recovery. Capture the old admitted pre-approach Z, executed XY and local reference. Require axes homed, no queued/direct move, identical executed XY, and no movement towards the bed to restore the position. Move away via the existing guarded motion interface to the old Z. Verify a complete settled DMS average against the old reference (within configured release delta); check the existing absolute and an explicit old-reference relative overload on individual observations. No unloaded-baseline acquisition fault recovery during this verification. Consume exactly one existing retry on success; retain the preceding validated point guard, the original one-second wait and full new local zero. Ordinary errors stay on their original path; stable shifted pressure or an unavailable coordinate premise falls back to original lift/homing rather than accepting a new zero. This is a conservative conditional same-position experiment, not physical proof of unloading. A move failure is injected with an explicit terminal protection fault; the actual guarded-motion failure contract must be checked before production use.

[Research run #20](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47080277093) at exact `bba888356ca7ef6a4fef6a2f0a641081699f655c`: all stages and previous sweeps passed. Eighteen actual HBS caller cases, including 100-point grid with two additional deferred/noisy cells, thermal, persistent false-contact and recovery-specific faults. Existing mesh assertions retained; the research fixture adjusts first-cell visit counts for the extra full-homing retry, accounts for mock XY homing and records completed explicit move distances (not physical homing travel).

| Scenario | Original no fine veto ticks / ADC | Fine veto + full homing | Fine veto + same XY |
|---|---:|---:|---:|
| Quiet 9 points | 4181 / 311 | 4181 / 311 | 4181 / 311 |
| One-shot 9 points | 4753 / 356 | 4816 / 357 | 4881 / 362 |
| One-shot 100 points | 38190 / 2827 | 38253 / 2828 | 38318 / 2833 |
| Thermal one-shot PLA | 128203 / 9834 | 128266 / 9835 | 130851 / 10020 |
| Persistent false stops (terminal) | not used | 4191 / 306 | 4516 / 331 |

One tick = 10 simulated ms. Ordinary same-XY recovery eliminates one Y+Z homing, at +650 ms and +5 ADC starts versus the early-veto full-homing candidate. For the 100-point run all cells including the two original noisy/revisited cells still pass exact mesh and publication assertions. Explicit mock Z travel 7759 -> 7721 steps; XY travel 12200 -> 12100 steps (fixture 100 steps/mm, not actual motion timing). Whether real homing removal outweighs the extra 650 ms depends on actual motion and location. The thermal local return is particularly costly: +25850 ms, +185 ADC starts and 1762 extra explicit Z steps vs full homing (100 steps/mm mock), despite 10000 fewer explicit XY steps; thermal initial clearance is far from the surface. Do not select this local strategy universally. Quiet behavior identical across all three variants.

Persistent disturbance uses five local retries and terminates on sixth veto with StepDeltaOutOfRange, no prepared/saved mesh, only initial and abort homing (2 Y/2 Z versus 7/7 full recovery). Stable +40-digit shifted old reference at restored position triggers exactly one original homing fallback and then correct mesh. Failed partial local lift (EndstopProtection), sensor loss (DmsUnavailable), and -8000 relative overload with absolute corrected value below 10000 (DmsOverload) each abort with no prepared/saved mesh, no extra XY enqueue or homing; only existing fault retreat, original initial 1 Y/1 Z. No fault retried as baseline instability.

## Decision and next

Not a shipping selection. The result supports separating a known lost-contact recovery from actual sensor/motion faults, but does not show universal time gain. Reusing the verified average for a new zero or avoiding the post-homing delay would require an explicit equivalence/settling argument and actual physical data; do not silently shorten these waits. Returning to the original high clearance for thermal scans is inefficient. A closer same-XY recovery anchor needs independently justified mechanical unload bounds; a stable DMS reading or previously estimated surface alone is not that proof. Focus next on capping coarse requests near a previous validated mesh height, retaining existing clearances and full caller guards. Compare complete 100-point yields, errors, time, load and path coverage. No physical hardware, release or production merge.
