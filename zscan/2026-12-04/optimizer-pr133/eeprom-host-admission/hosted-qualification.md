# Hosted qualification after synchronization

[PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133) head `92a7f27b950fd33267fcb5d73cc102ef342c95ab` includes main `277378fc0842b8cdf4c87a0a0bf229dce986809b` by merge `91cf3cc131990a20fc9277302942f482a30cc557`. GitHub test merge `8d6ecf712b2216840a16bc096a6c12e8b3972545`.

| Workflow | Exact PR run | Result |
| --- | --- | --- |
| Canonical | [#1902](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47427694225) | Success |
| Native/CMake/pair | [#338](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47427694130) | Success |
| Supplemental | [#858](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47427694185) | Success |

The strict host replay now checks the pre-rounding extrusion field. The ZScan branch adopts the integration version, with 200,000 successful exact demand checks and a rejection sentinel. Those tests pass locally with Canonical compiler flags.

In [Canonical #1895](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47422999795) for main `d0110003`, the linked Advance replay completed on all four boards. The subsequent joint-window checker stopped on the changed comment above the checked multiplication in `StepExecutor::updateAdvanceSteps`. The ZScan qualification script binds the original and the reviewed comment variants. The executable block and its guards match. The maximum lead remains 16,383 steps, since the admitted integer/direct pair is 16,384 by 65,535 and the admitted host pair is 32,768 by 31,250.

The whole checker passed against the original four-board artifact 15891117459 after the reviewed fingerprint was accepted. No condition or linked arithmetic assertion needed changing. ZIP SHA-256 `46368bad3514aabbd92edc1f06a2ea069c047f9d23bc8b91944d6af662cbd81f`. Recomputed joint-window report SHA-256 `69bb460664963e5b18e947760587ddd8284a28381e825bbb5b151af4c3d99468`. The result retains its conditional scope.

The local RF2000v2 timing evidence and four-board Native Recovery evidence in the parent report use identical firmware source to this revision. The additional changes since that snapshot affect the qualification scripts and the coordination note.
## Exact test-merge native confirmation

The RF2000v2 warm witness was rerun on an independently built image from exact GitHub test merge `8d6ecf712b2216840a16bc096a6c12e8b3972545`, with the workflow compiler epoch and UTC. Four fixed heater timer phase offsets gave the same 1,616,546-cycle bed grant interval and the same retained M114. The corresponding successful bed grant age at fit entry was 1,530,590 cycles, with a 45,397-cycle increment from fit return to the next grant. The other ADC, Timer1 and wire phases remain as declared. [Exact linked traces](host-loop-8d6ecf71.json) · [Local native resources on all four profiles](native-resources-8d6ecf71.json)
## Hosted artifact confirmation

- Canonical artifact 15892764833, ZIP SHA-256 `78b789fb167f873d3808148e5a1aff375442ee4772dca203c36e7d3f659f0dd4`.
- Native artifact 15892799881, ZIP SHA-256 `659fbeafd01115e0e02cb0edf31528065e62fb6d242a4c27c73f976075993faf`.

The hosted [pair report](build-comparison-8d6ecf71.json) names the exact test merge and resolves all executable differences across the four Canonical and Native images. The independently built Native HEX files used by the local evidence match the corresponding hosted Native files byte for byte on all four boards.

The original development integration of [PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128) is `25b5247a677c3649e54c19c59614cefd7b705c80`. Its actual integration push passed [Canonical #1875](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47370362981), [Native/CMake/pair #311](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47370363017), and [Supplemental #831](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47370363050).
