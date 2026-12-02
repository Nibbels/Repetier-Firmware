# BedMesh follow-up — research only (2026-12-02)

Baseline: [a3d97e92](https://github.com/Nibbels/Repetier-Firmware/commit/a3d97e9288bb135379e21138494a646b9f0ca816). Handover: [0c7ca28](https://github.com/Nibbels/Repetier-Firmware/blob/0c7ca28/research/bedmesh-linker-handover.md). At startup the research ref is exactly one Markdown commit ahead and zero behind integration. BedMesh already integrated; do not reapply. Sole production owner remains combined Task0032/0039; Task0038 is waiting. This ref is independent research, not a second production stream or merge authorization. FLASH FORBIDDEN.

## A — linker partitioning

Existing tools/task0034/verified-build.py tries default, 8, 16 partition inventories only following a qualifying link failure, selects the first feasible layout, then verifies the final recovery image. Both Arduino and native build_target implementations already accept the recovery-specific partition override. Do not fork the linker script or shipping build recipe.

Historical object-source measurements (bytes, same source and toolchain):

| Board | Standard total | 16 total | Standard program | 16 program | Standard padding | 16 padding |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 248378 | 244476 | 244246 | 244220 | 4132 | 256 |
| RF2000 | 252354 | 250878 | 250648 | 250622 | 1706 | 256 |
| RF2000v2 | 252354 | 250882 | 250652 | 250626 | 1702 | 256 |
| RF2000-X44 | 250072 | 246820 | 246592 | 246564 | 3480 | 256 |

This is primarily a padding opportunity, not 1.5–4 KiB of code deletion. No current-image conclusion. For each board compare standard verified output and forced 8/16 on identical current source with pinned tools; record requested and observed partitions, actual final image, program bytes, padding, boot margin, SRAM and provenance. Reuse select_probe_layout and build_verified; a failed exact candidate must not silently fall back to another configuration. Require both 256 B margins, existing vector/watchdog/recovery checks, final-image IRQ/stack/linked motion and native/CMake comparison before any production selection. No hardware experiments.

## B — compensation enable ownership

Independent from linker experiment. Live Printer.cpp owns volatile char doHeatBedZCompensation and writes it during initialization and enableCMPnow. Printer.h disableCMPnow writes zero before entering InterruptProtectedBlock and clearing zMotion's target. StepExecutor.cpp passes the enable flag into ZMotion::correctionDelaysQueue. ZMotion already owns target, applied steps, limits and physical execution; BedMesh owns measurements and slots. Candidate: private volatile flag in ZMotion; explicit enable/disable and read accessor; keep enable admission in Printer (homed, mesh available, no scan). Preserve exact disable publication order, no new interrupt mask and no change to physical unwind or pending target semantics. Queue delay should consult its own state; retain zero-target, small pending and blocked-direction cases. Do not independently change ECMP, thermal scanning, DMS, homing or mesh storage. Audit every caller and source-extraction fixture before any candidate; test enable rejection, disable while correction outstanding, both residual directions, clipped unwind and queue progress. Current linked source and test coverage still to be inventoried.

## Status

Canonical #1706 and native #142 in progress at inspection; supplemental #662 executed archived-linked-costs and current-compare-phase-clock successfully. No new builds or runtime changes yet. No production merge. Keep A and B in distinct commits and do not submit any integration until exact-SHA qualification and sole worker coordination.
