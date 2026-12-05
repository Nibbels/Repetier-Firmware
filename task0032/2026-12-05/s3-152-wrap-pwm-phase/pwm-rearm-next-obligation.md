# Next obligation: PWM rearm cannot be inferred from the wrap-phase frontier

Exact input: #1940, 7fc490f840bffd36d34bd84129995745a38d63c8, canonical artifact 15937227064 (SHA256 c14f8a811f3b78b615eb83b3f156b00c4b7bf7ff275a88ab9b55d21ee803b343). Same images as #1939.

The independent fixed-profile diagnostics still have no passing target 22, 23 or 25 deadline rows (23 per board per target). Best conditional PWM cover with the existing all-arrival envelopes is 19545/21473/21473/19583 clocks vs 4031. This is failure of a sufficient proof inequality, NOT a measured physical deadline miss.

An unrestricted conditional PWM frontier probe with only one intersecting Timer1 and zero COMPA invocations: endpoint (through OCR0B write incl entry) + max equal/lower carry (includes previous PWM) + joint_open_charge(D0,D1,1,0,totalMask,fullOwn,endpoint curves) + 15 resumed clocks. Using exact #1940 counts this gives:

| Board | PWM endpoint | Old carry | Cover | Conditional coherent PWM carry | Cover using only refined carry |
|---|---:|---:|---:|---:|---:|
| RF1000 | 107 | 1528 | 4907 | 1223 | 4602 |
| RF2000 | 111 | 1809 | 5476 | 1385 | 5052 |
| RF2000v2 | 111 | 1809 | 5476 | 1385 | 5052 |
| RF2000-X44 | 102 | 1618 | 5036 | 1298 | 4716 |

Refined carry is sampleStateDiagnostic.sampleCoherentFullGraph.upperCostBodyCycles+10 with the attached unrestricted nonnested Timer3 prerequisite, valid object/ABI and private-scalar premises. Still no pass. With no T1 and no E, old covers 2568/3126/3126/2727, but no actual no-T1 envelope established. Using the existing regular X/XY plateau total masked/own caps does not reduce the one-T1 result because the unrestricted cumulative fragment already fits those caps. Thus simply tightening carry or using total class costs is not sufficient. A73 also has a separately scoped Timer3 snapshot refinement for longest continuous foreground, but it does not supply a refined cumulative D0 curve; do not subtract a scalar from that curve.

Actual linked PWM work on RF2000v2: base 392, ADC publication surcharge 865, key scan 262, heater frame 207 and compensation 73 clocks. The ADC publication calls the existing safety-critical heater clock/sample protocol; the panel key scan includes the physical jog-release stop, so moving either wholesale to foreground is not justified. No edits to those owners while the parallel ZScan ADC/Timer evidence uses this common image. The linked worst unrestricted Timer1 closed region remains 2060 clocks on this board (including mutually conditional path combinations), and foreground largest closed local remains 1192 (heater duty grant). Revisit context-specific interrupted paths (carry-in vs new T1 entry, actual path class/arrival constraints), or a measured safe total-work/mask reduction with unchanged electrical and heater/jog protections. Preserve all prior bounds; no release or hardware authorization. No additional production or analyzer change in this note.
