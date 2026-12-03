# Task0032 — retained RX independence from TX status bits

The qualified RX25 handlers on all four canonical images discard TXC/UDRE
(`0x60`) before any dependent branch or publication. Their actual ELF
instructions restore identical register, SREG and memory state after
`ANDI r24,0x1c`. Receive errors and data remain observable. This closes the
specific C3 status-value ambiguity under the stated handler/ownership
premises. It does not determine a silicon sampling instant or general
peripheral event ordering.

## Reference and qualified transfer

The original proof and private chronological replays use qualified source
`7c4f5c6064f1130f30f4ba297d42db8ba93c0558`, canonical #1836, native #272
attempt 2 and supplemental #792. Its complete retained source is in the
[S3.125 archive](https://github.com/Nibbels/Repetier-Firmware/blob/10ba11b04485bff6089f9d6142f5b575414e5687/task0032/2026-12-03/linked-tx-s3-125/README.md).

Root separately checked target `2b028d46959d7bb91225b1bfb8d568a9c2476af3`:
canonical [#1841](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47224528650),
native/CMake/pair [#277](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47224528594),
supplemental [#797](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47224528626),
all successful on attempt 1. All four target ELF bytes were reread from
the actual new canonical artifact and match the proof's exact image hashes.
Firmware and the relevant instruction/peripheral owners are unchanged.
`root-qualified-transfer.json` records the source and image checks.
The local linked noninterference result therefore transfers to this target.
The two finite private C3 traces remain explicitly labeled with their
original 7c source/model; they are not relabeled as new target executions.

## Preserved evidence

- `proof/` contains the complete frozen analysis, certificate and scripts,
  131072 status/SREG cases, 6144 interpreter executions, 32 instruction
  mutants, both full C3 raw reports and the earlier strict endpoint rejection.
- Each full C3 continuation has 432 primary slots, 640 E rises and eleven
  certified status ties: ten at the last LDS access endpoint and one at the
  first. Both complete reports are type-strict equal except for the declared
  order label and eleven sampled TX-bit values. Actual TX/RX events remain.
- `independent/` contains the separate reviewer and full results. It reconstructs
  both 63-byte TX and 96-byte RX chronologies from actual event times, decodes
  the critical instructions independently, passes sixteen endpoint/error
  controls and rejects fourteen out-of-scope contexts. Both default strict
  endpoint rejections remain intact.
- Original manifests are preserved unchanged. The root manifest hashes every
  other retained member, including the complete target CI metadata.

The two proof scripts accept explicit retained-package and image paths.
The canonical image reference is the immutable
[#1825 selected ZIP](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip),
SHA256 `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.
The independent reviewer accepts the proof folder, retained S3.125 package
and that canonical reference. No expiring CI artifact is required for the
original proof's CPU reproduction. The scripts require enabled assertions
and verify input identities before and after execution.

No production model exception was introduced. Physical TX progress,
receive-error handling and UDR ordering remain independent obligations.
All remaining Task0032 arrival, service, mechanical acceptance, phase,
stack, safety and rate/group closure conditions remain open.
**releaseProof=false; no hardware operation or flashing.**
