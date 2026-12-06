# M3912 local machine-axis mask — owner-requested candidate

## Current handover

1. **Goal / acceptance:** remove the global coordinate sentinel and unused public Printer API, keep one existing queue transaction and preserve prime motion and lifecycle. The owner requests this prepared change for the sole Task0032/0039 integrator. No independent integration or flash.
2. **Reference:** ai-firmware-review `ed81e5e73e9a77fd65aa1a2dd0cd6014b5689959`. Prior qualified #143 M3912 handover: coordination/audits/start-line-motion-20261205/REPORT.md. The staging research used this exact source and actual MoveTarget header; no linked timing transfer.
3. **Candidate:** local `queuePrimeCoordinates` with uint8_t mask (XYZ=7, XYE=11, Y=2), explicit feedrate mm/s. Wait/skip before draft, retain omitted mm/remainder/jog/work offsets and XY correction, same prepareQueueMove arguments, result/activity behavior. All three call sites changed; global sentinel and public Printer method removed. Real planner/executor remains untouched. Shared lifecycle fixture observes masks; full motion overlay now routes into the unmodified local helper via common extraction; no production test hook. Additional 16 masks x 2 results per tool build assert post-wait target state, bitwise coordinates, remainders, jog flags and XY clear mask. Updated only Printer.cpp source pin for nominal arrival lemma; unrelated source pins must be reconciled with current main and active #150/#151.
4. **Next:** integrator selects serialized qualification lane; rerun canonical/native/CMake/pair/supplemental on actual merged candidate and exact main push, preserve full #143 cases and all existing checks. Measure linked four-image Flash/SRAM/stack, actual prime preparation cost and service/IRQ latency; no release or hardware authorization. Candidate is not qualified merely by staging tests.

## Deliberate collision disposition

The owner approves removing sentinel semantics. Previously an actual 99999.0f silently meant "omit". Current Y geometry representation permits a hypothetical 200000 mm travel at 160 steps/mm (32 million steps <= 2^29, acceleration range products 16000 and 960000); M3912 Y99999 can therefore reach the staging helper. The local mask now forwards explicitly supplied Y99999 just like either adjacent coordinate. This is a deliberate correction of an accidental reserved coordinate, not a new mechanical range, clamp relaxation or removal of a safety guard. Keep existing geometry, planner, endstop and admission checks. No hardware run on this case. F is explicit at all callers and home XY rates <=150 mm/s.

## Prior isolated research, scope

At reference ed81e5e73e9a77fd65aa1a2dd0cd6014b5689959, standalone host comparison: 196608 transactions + 960 producer sequences + 606240 planner-input records per 1/2 extruder configuration; all sampled noncollision traces matched, collision reproduced. This used simulated planner/admission, not real timer/queue execution. Clang 17 ATmega2560 compile-only -Os comparison of producer plus wrapper: 1372->1278 B (1 tool), 1412->1318 B (2 tools). Five soft-float comparison relocations removed. Template variant larger. These are isolated object-size diagnostics, not canonical linked GCC-LTO or runtime results. The new maintained staging scenario and existing real M3912 motion/FIFO replays are the candidate acceptance tests.

## Scope of source-pin transfer

Only the retired prime-only helper and comment disappear from Printer.cpp. Every ordinary G1, relative and destination conversion body in that file is byte-identical to reference. The existing delayed-refill arrival lemma is conditional on fixed admitted integer geometry and vMax; a distinct Y99999 input can change that manifest, not the bound for any fixed admitted manifest. Printer.cpp old SHA256 4a9a1662e2586ab43e314d8206a6fe77e1ce959e8f5e80cf47ed411d9a7f29d5; new 4db3d3f061f950667fd93da2a51652e506db46cbd424b72aa117e85c3f779c81. Linked timing cannot be reused.
