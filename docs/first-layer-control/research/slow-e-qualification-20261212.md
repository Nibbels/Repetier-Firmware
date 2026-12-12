# Task0043: Slow-E source review and original-image diagnostic

## Observed qualification and scope

Runtime head `2a40acc0221a3737e62698d74b36235c8340bffd` was tested at PR merge
`92092f612c5d9342e9d4b297dc97c110d118835a`, with actual Main parent
`7a97318226fc9f43a3331197f302a30305acb349`. Its firmware subtree is
`ea069b0f383e44286778c8fe8b70e463a2264099`.

[Canonical #2820](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48919854381)
failed only at the strict source-epoch fingerprint in
`tools/task0032/slow-e-overflow.py::source_identity`. All host replays, four AVR
builds, A73, the preceding IRQ/UART/Advance/E-demand/E-admission gates and the
other linked motion/transport steps passed. The final finite-window Advance
example in the same shell step was not run because the source check failed.
[Native/CMake/Pair #1256](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48919854380)
and [Supplemental #1776](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48919854501)
passed. The repair below does not change firmware or make the original failed
run green. A fresh complete qualification of the resulting candidate remains
required; [Task0043](../../../coordination/tasks/Task0043.md) owns that checkpoint.

Main subsequently advanced to `9f3c5423ca211d2cc5f78f8028928042228e3cdd` through
two documentation commits. The six changed coordination files do not change
firmware, test, tool or workflow inputs.

## Reviewed source changes

All 22 old pins match the exact Main reference `5ce2dcd4`. Task0043 changes
exactly five of them; the other 17 remain unchanged.

| Source | Reviewed current Git blob | Effect on the existing settled epoch |
| --- | --- | --- |
| StepExecutor.cpp | `448c9b93aed47050fd47aa33ce28b4815c4cb31d` | Added observation counter and revocations; activation/finish and exceptional transitions remain excluded. Count the new work in actual linked queue costs. |
| ExtrusionOutput.h | `b5c93a59e32d3b7b2f5e2fe6d986c02626c8c2c4` | Read-only widened pending-minus-lead getter; no physical E state or timer write. |
| Motion.h | `156bcc788b72051b5b1008f19622beddedda0b3a` | Minimum-owner friendship and observation revocation on direct reservation; no settled queue geometry change. |
| PrintJob.h | `c14f54d730f25b2dcacd74db82619c374083a2ad` | Selection-boundary completion argument; completion is outside the nonterminal epoch. This is separate from the retired constant display argument. |
| ZMotion.h | `6d5f0cd98c18780f5736e4b10227b33378f66c3b` | Read-only applied/target equality query. |

The repair retains every old pin and adds full pins for the new actual callees:
`SenseOffsetControl.h` = `c18f8cc445ba51b623c46ef73dc3a420155a5824` and
`SenseOffsetMinimum.h` = `31a5fd3b2b6836281340c49b6d6a278ad691a625`.
The positive-step hook saturates an observation byte; it does not change E
debt, pressure lead, cooldown, timer registers or service admission. Revocation
changes observation authority and its settlement barrier, without issuing a
physical movement. Minimum activation writes only minimum/reset state.

The original no-transition, settled-direction, zero-pending-correction and
other operating premises remain binding. A foreground SenseOffset correction
ends the zero-pending-correction premise. The conditional calculation is not
a general first-layer or arbitrary-print proof. The actual linked graph keeps
the observer work under the queue executor; no new cost pruning is added.

Every verifier AST node outside `PINS` is unchanged. This includes source-prefix
validation, the strict three-site OCR0B/PWM_OCR inventory, all arithmetic and
timing bounds, cost composition and epoch restrictions. The maintained
`task0032-source-spans.py` replay calls the actual archive verifier with an
Arduino-provenance adapter and an independent literal list of all 24 sources.
Nine new negative controls cover five semantic side effects, deletion of
either new callee pin, and additional raw/alias PWM register owners. All older
21 ACK / 24 queue / six E-arrival pins and their 11 / four / seven controls
remain. The complete replay and an independent source review pass.

## Original artifacts and regenerated dependencies

| Original | Artifact ID | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| Canonical #2820 | 16595815418 | 84028386 | `b5607e783b2c8b481ccaef4970e81aa5ac051b3cacb4a66fe89772c27f01ca18` |
| Native #1256 | 16595021121 | 30666283 | `72815c6d8874b57ab652c54f4ac8124c3f4e38a7d0426f4a247aafc523a83d3d` |

Both downloaded ZIPs pass all member CRCs. All eight ELF and map hashes,
24 canonical/native image hashes and four native input-audit hashes match
their summaries. Each board's 199 canonical production source files match
head2a40 after removing only the generated provenance line. The four-board
Flash/SRAM totals and both recovery margins match the
[composed resource table](qualification-repair-20261212.md#measured-resources-after-main-cleanup-digit-cmp-retained).

The successful native pair comparison binds the exact canonical outer ZIP
above. It resolves all 749 / 595 / 709 / 543 differing Arduino/native bytes
(RF1000 / RF2000 / v2 / X44), with 197 stubs and 14 jump tables on each board.
This is a successful explained comparison, not byte-identical images.

The original A73/IRQ/Advance reports bind CI's internal input ZIP
`1dfb590892e43f7d7e396e875769d0cf98b0e74d2fd6494328488e1a2a47db7f`, which is not
included in the uploaded artifact. The unchanged generators were rerun with
normal complete flags and NetworkX 3.4.2 against the verified outer ZIP.
Original reports were not rewritten. A73 and IRQ are deeply identical except
for the honestly regenerated archive binding. Advance has that same difference
plus ZIP-member-order-only ordering of its complete eight-entry register
inventory; the inventory multiset and every other finding are identical.

## Complete same-image result

The repaired Slow-E calculation passes on all four original images, using all
24 exact pins and the recomputed original-image dependencies. The previously
skipped finite-window Advance example also runs normally and passes its
existing consistency assertions. It remains an explicit synthetic count
envelope, not an independently proven workload admission.

| Board | Conditional wrap-to-ACK upper, one intersecting group | Two groups | Retained wrap limit |
| --- | ---: | ---: | ---: |
| RF1000 | 8948 cycles | 13125 cycles | 16384 cycles |
| RF2000 | 9751 cycles | 14252 cycles | 16384 cycles |
| RF2000v2 | 9751 cycles | 14252 cycles | 16384 cycles |
| RF2000-X44 | 9097 cycles | 13266 cycles | 16384 cycles |

These are conditional witnesses with the original period, operating-epoch and
service-count restrictions. They select no new firmware speed or grouping.
Both report families retain `releaseProof=false`; global Task0032/0036 and
physical acceptance obligations remain separate.

Diagnostic Slow-E report SHA-256:
`f2c48be41bfcfad235b0524c55f9099f20328999a74f645b5b839510e6129155`.
Diagnostic finite-window Advance report SHA-256:
`81b158bbf37bb0cd2db7591469e87194e3c6e6001de3c31fee60642432148337`.
Generated reports, downloaded artifacts and image/source copies stay outside
Git. This resolved source-pin failure is not selected for an additional raw
archive merely because its images differ; preserve the maintained regression
and exact source/diagnostic record and select the final qualified reference.
