# CU stack reconciliation preparation — 2026-12-07

**Not integrated; not CI-qualified.** Main input `241d57dd6f1a6451b18177be6c0f8dc85746a259`. Existing candidate CI is still useful for finding candidate-specific failures. Do not cancel or misattribute it. Prepared commit objects below are not on live refs and are not permanent archive anchors; reconstruct if necessary from the exact inputs and hunk rules. Check actual Main and PR heads before any ref update. No production modification to Main, no weakened gates or flash.

| PR | prior exact ancestor | current live PR head | prepared merge object | tree | candidate paths |
|---|---|---|---|---|---:|
| #160 | fa371c62f5a047437e2a2b2386c95b88a27557b6 | d0039582282a0def3edee5cf8db8c70c3c236e76 | 2f22e7f43c5f818388cb4488d892b8b261a8dad1 | 845be0bf8e2680b23ef59a5f77d063776cd50078 | 51 |
| #176 | 619a0b1782be3ea4eac41bccb94aaefd486d7a5a | 61e13398d2bb8de383e87d7f66f2a3971a52cb0f | 536dba494d6f276ef430252ec4b80207bf81d970 | 72a3ea98dd24ca689f3bf8bc0a89c23177af9e9f | 68 |

## Reproduce / verify

Use current Main tree as base for this exact preparation. Copy the candidate-only changed paths from each old candidate tree, including deletions. For every shared file, reconstruct the entire old candidate file using its unified diff against the prior ancestor, requiring exact original line positions, hunk lengths, and byte-for-byte reconstruction. Reapply the same hunks to the Main file with unique full-context match. The only necessary context adaptations are documented below. No other changes. Create a two-parent commit (old live head then Main). Both resulting commit comparisons against the pinned Main yielded exactly the original set of changed paths.

| PR | shared file | merged blob |
|---|---|---|
| #160 | Repetier/CaseFan.cpp | 61eced1c923cf4d606023cc5e38e245aaf86998e |
| #160 | Repetier/Extruder.cpp | 56ac44c3a82b6151a01d58862323b55068cd72cc |
| #160 | Repetier/TemperatureControl.cpp | fb2ffd838e0028219bebaccb5f8227fd8db9f5e7 |
| #160 | tests/temperature-control-replay.py | 89a9fb81a9e5bb59078a74fcec821967eaf33da6 |
| #160 | tests/ui-workflows.py | 5627228c0e81fade13c2a5a47a2b5c254248a541 |
| #176 | Repetier/UiSettings.cpp | be6c3e48656d6210cebc56b4c9083e38ed2350b8 |
| #176 | tests/preheat-profiles.py | 8496d8a778be811d7e5eecddfe8836acda2e6d19 |
| #176 | tests/ui-workflows.py | c819f5bec5bd001f83a2984c83060add8b34ff66 |

- FastIO CaseFan: adapt only unchanged context line `offPending = false;` in requestOn to the already integrated `offState = OffState::Idle;`; preserve all other CU-043 timer/handler/domain logic. Resulting entire file exactly matches the independently combined local test input recorded in CU-043.md. All other FastIO hunks applied with original context.
- Mesh preheat fixtures: adapt only unchanged extraction-start context in both old/new hunk lines from `namespace {` to `bool PreheatProfiles::readStored(` (CU-037 deleted the private helper). Keep actual Mesh extraction-end `void EEPROM::meshTransferFault(` and all CU-037 limit assertions. UiSettings and all remaining UI fixture hunks use original context. The new CU-037/041/043 test scripts are present from Main; no modified test conditions beyond the existing two candidate changes. These combined full replays have not run yet.
- #151 and #213: no intersecting changed paths in comparison with the same Main; retain current exact CI until useful results.
- New draft #220 is prework only; #221 old plan superseded by latest owner contract. Do not treat either as ready-to-merge.

**Next:** check exact pending CI for #160, #176, #151 and #213; actual new candidate-specific failures first, then sync against current Main (not blindly use these prepared snapshots if inputs have moved). Push verified branch update and qualify its exact new images, retaining old failure artifacts. No claim that these prepared trees build or pass. No branch or tag deletion.
