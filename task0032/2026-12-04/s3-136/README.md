# RF2000 Simplify3D sample and motion qualification

The operator supplied one Simplify3D 4.1.2 slice produced with an RF2000 profile. Its SHA-256 is 6b78cdcd48d4af3a3ea9d71225803a91c906d0b6210e2a3584748e5af95fa326. Commands, frames and toolpaths can be regenerated with the private source file. The receiver work uses repository 32208bbfc59bc8bbe969f8cae9f54385cf233ce6. All linked print measurements here use the RF2000 ELF from Canonical #1884. The complete canonical and native evidence and original ZIP digests are in the [qualified S3.135 archive](https://github.com/Nibbels/Repetier-Firmware/tree/57c0879b12e69b90c6328ab8a3c4ade0f0abbafb/task0032/2026-12-04/s3-135-qualified).

| Package | Scope |
|---|---|
| slice-demand.tar.xz | Entire private slice with 98,191 commands, including 92,011 G1. Rolling 100 ms / one second demand at programmed feed and explicit wire models. |
| slice-wire.tar.xz | Production-source native parser and queue. Both encodings accept all commands and 364,430 field values. Acknowledgements, line-number wrap and twelve single-bit corruptions checked. |
| slice-linked.tar.xz | Exact RF2000 32/60-command excerpts on checked ASCII and Binary V2, signed XY/E, complete wire ACKs, powered heat, live queue, 0/20 ms Advance and preceding-motion controls. Auditors accept the actual traces and reject sixteen corrupt controls. |
| x-compare-experiment.tar.xz | Private 256-clock queued plateau experiment on the RF2000v2 X/E benchmark. The plateau increased from 37.94 to 41.11 mm/s. Each board used 60 extra flash bytes. Both RF2000v2 recovery margins reached 256 bytes. The experiment requires new origin/ownership/interference, resource and P0 qualification before consideration for integration. |

The whole-file Binary V2 commanded-time demand reaches 7,761 B/s over 100 ms and 4,246 B/s over one second. The distinct 60-command linked RF2000 comparison reaches 1,544 B/s in Binary V2 through the final received byte. All 60 commands reach execution and the queue retains 24 entries when the last ACK finishes. On this trajectory, 34 boundaries between positive-material commands switch between zero and positive rounded E steps. With 20 ms Advance every such boundary has a planned zero exit. At 0 ms all 34 have positive exits. Both cases end at 57 net E steps and zero debt.

The private source represents this one example. Full-file demand follows commanded feed; two excerpts use the real application on a simulated RF2000. Whole-job mechanical execution, installed machine calibration and representative 20,000 RX B/s release qualification remain open.
