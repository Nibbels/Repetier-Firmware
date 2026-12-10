# Overlapping ADC publication and numerical commit — Task0043 (2026-12-10)

## Question and measured scope

Can a fresh published sample update the numerical SenseOffset window exactly once while the gauge starts its next conversion, including a late invalidation before the old Z increment is committed? Reuse the actual driver event-return comparison and the old controller/offset preparation/publication as an arithmetic comparator. No new shipping law, state size or timing selection.

Use the actual StrainGauge.cpp/.h, PressureFeatures.cpp, SenseOffsetControl.h and ZOffset.h in a private extraction, existing ADC fixture and one-byte aperture Fence. A separate sticky window-invalid flag survives periods with no open ADC conversion and is checked at the final locked increment publication. The actual driver effects supply start/publication/failure identities; independent fixture trigger chronology, interruption serial and expected first committed publication check admission. Close the old aperture before recording a simultaneous new trigger, then perform numerical work outside the aperture publication lock. A late break revokes both the new aperture and the old numerical window. Reset the numerical window before reuse; no repeated cached poll is fed to observe().

Source pins from CRC/SHA-clean original #2719 canonical 16385664140 (same source bytes as #2717): PressureFeatures.cpp 2e1a0ab9e314f224fbab51ed6f47ec416dd81137, StrainGauge.cpp 74945b8841736179a3ae230373711f8ff57ca84b, StrainGauge.h bac2f7b9eedc87e5085f299b9f2e35a3e3d9646e, SenseOffsetControl.h 53c9e366f242649b7b1499a6c8e415a3bde703d5, ZOffset.h af4c71bcfff0aee20eb7c569dccf244453dd9e7b, TwiTransfer.h 3cfd86c4f1acc14d1bec029834b208d0294b6c83, all verified against prepared branch. Exact local fixture blobs strain-gauge-device.h 98408af6e2d0ea2b7919b974d9a92d887ef1d04b, task0043-observation-fence.inc cd7b8f00b5ffa5c4b0726cd49d5cb57a52e696c3; local event helper uses fetched relevant candidate/instrument function bodies. New runner b80c434cbc6534c4bcbdc0fa91573d1f68136021 and C++ 68be021843fc049b69ed37f145ea4934e44edd5b. Local full new runner C++11/O2/Wall/Wextra/Werror/UBSan/no-recover PASS; full hosted execution pending.

## Result

96 actual-driver cases: 6 contexts x 2 trigger modes x 2 clock origins (including uint32 wrap) x 2 sequence starts (including uint16 wrap) x 2 retained-history capacities (8 and 1, each plus spare). All corresponding result rows equal across capacity/sequence variants. Independent expected first committed publication:

| Case | Free (combined publication/start) | Ready (separate start) |
| --- | ---: | ---: |
| Healthy | 10 | 10 |
| Hidden interruption inside tenth aperture | 20 | 20 |
| Late ABA before tenth-sample commit | 21 | 20 |
| Late endpoint ineligible before commit | 21 | 20 |
| Driver fault after ninth publication | 19 | 19 |
| Break immediately after ninth publication | 20 | 19 |

Each first successful increment is 25um/32 steps at supplied 3000 digits, P=1000, cap=180um, 1280 steps/mm. Four individually compiled local negative variants fail assertions: missing final window check, missing aperture revoke, missing sticky window invalidation, missing window reset. Separate-start case demonstrates that losing continuity between conversions cannot be detected just by an open-aperture guard. Combined case demonstrates old numeric rejection must not lose the next conversion identity or accept a now-interrupted aperture.

## Limits and next step

Context, pause, CMP, layer height, IRQ chronology and physical motion supplied; bus modeled using maintained fixture, real driver phase/effect code used. Old 10-observation arithmetic is retained only to make the numerical and physical publication oracle concrete; it is not evidence that event-driven 10 samples is the desired time-domain controller. Current experiment assumes coherent driver return/event dispatch and does not inject asynchronous breaks during driver service itself. A trigger may already be submitted before Started is delivered to foreground: test that interleaving explicitly and prove conservative publication/trigger bracketing before selecting actual hooks. Bind actual executed path/rate/Z/thermal/owner evidence and selection/reset ownership, not supplied endpoints alone. No DMS history retirement inferred from capacity equivalence here; retain independent scan/history obligations. No automatic EEPROM writes, production edits, hardware tests or generated evidence commits.
