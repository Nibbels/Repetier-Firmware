# Selected UI CI evidence

Qualified PR #131 UI Flash/SRAM acceptance on exact merge b9a8832d; matching baseline, reproducible final Native/CMake/pair inputs and distinct failed/local-diagnostic evidence. Not a complete Task0032 motion-trace archive or hardware/release qualification.

The final Canonical and Native candidates have completed successful exact-merge CI. The archive publication commit is recorded separately by the owner; this script does not publish.

| Role | Outcome | Original ZIP bytes | Retained tar.xz bytes | Members |
| --- | --- | ---: | ---: | ---: |
| baseline-canonical | success | 52756617 | 5056080 | 1160 |
| failed-canonical-rf1000 | failure | 33142406 | 1994752 | 393 |
| baseline-native-reports | success | 26924435 | 85004 | 58 |
| candidate-canonical | success | 57545545 | 5070988 | 1163 |
| candidate-native-pair | success | 26742554 | 11126488 | 718 |

The manifest separates original uploaded ZIP hashes from retained container and member hashes.
The selected canonical sets retain four-board UI resource/A73 inputs and all host text logs.
Large unrelated Task0032 motion traces are identified by hash but not duplicated here.
The failure set retains RF1000 linked inputs and both original job logs; it is not a four-board accepted candidate.
Native reports alone cannot rerun the object audit. A native-pair profile retains every audited object and dependency.
See reproduce/README.template.md for scope, restoration and the final handover checklist.
