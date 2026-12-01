# Binding owner direction, 2026-12-01 — Flash cleanup before print-core compromises

Applies to the combined Task0032/0039 production candidate (#117) and subsequent optimizations. Owner explicitly prioritizes safety, motion quality, sustainable CPU performance, SRAM/stack, then Flash optimization of the print core itself. Preserve both 256-byte recovery margins, physical microsteps and all functional/safety requirements. No artificial speed/acceleration restriction.

1. Audit and remove surviving previously retired implementations and their UI actions, formatters, menu, G-code, EEPROM and compatibility remnants. Qualified new execution paths replace the obsolete implementations completely. Distinguish required rejection of retired unsafe modes from a resurrected execution mode.
2. Eliminate nonfunctional menus, redundant diagnostics/implementations, unnecessary library dependencies. Consolidate cold semantically identical functions without measured hot-path loss.
3. Review BedMatrixCommands.h, ZScrewAdjustment.cpp (compact English, all quantities/units/directions/warnings), GCodeSystem.cpp/GCodeCommands.cpp (G20/M111/rejected-job messages, intact safety), GCodeThermal.cpp (filament and output status), Communication.cpp (real redundant output), common Direct/Queue arithmetic and validation. Unnecessary text/dead implementations/nonfunctional menus may be removed now; usable functionality not already retired needs owner decision with measured savings.
4. Distinguish actual linked unpadded Flash and recovery layout from source-only removal. Aim for several hundred bytes of usable headroom, not repeated single-byte rescue. Preserve exact old/new operator guidance in Task0040 or linked evidence.
5. Reevaluate wide quotient hint from S3.98/C25, including explicit 16x16 product avoiding compiler reassociation, representative ramps and fallback costs. Adjacent variant is not favored merely for its 26-byte saving. Preserve exact interval/count behavior and evaluate same-image CPU/IRQ/foreground effects before selection.

Last green #1662/#98/#618 remains reference. Failed #1663/#1664 layouts and measured quotient comparison in [C25](Task0032-quotient-hint-C25.md). No hardware experiments, compiler upgrade or premature merge. #121 frozen.

## First cleanup measurement #1667/#103/#623

Head 5575d244518d67e348a0917fd645c257beb2f7f7, tested merge 4da1d80c3b3f0a76e39baf3b0ba1fbaf645bce16. All four canonical/native recovery links passed. Canonical run46629801571 failed host/pause-sense-offset.cpp:2936 on old exact filament text, native run46629801227 failed only final comparison due canonical failures. Supplemental run46629801279 success. Independently downloaded SHA256/CRC: canonical artifact15479033168 2f5083df6a2db2d50eee93eff575404827e4ec87abd725915637af81f3736533; native artifact15479602994 acc58caba5106d63ee3ae3167e907465feb81d9e835aa75452b20fe8094024f1.

| Board | Raw #1664 sizing | Raw #1667 | Delta | Padded | Padding | SRAM |
|---|---:|---:|---:|---:|---:|---:|
|RF1000|247072|246590|-482|248732|2142|5779|
|RF2000|253474|253048|-426|253304|256|5743|
|RF2000v2|253478|253052|-426|253310|258|5861|
|X44|249170|248736|-434|249446|710|5758|

Raw savings include LTO/layout and output call changes. v2 raw ceiling253440 before partition granularity: 388 B arithmetic headroom, not guaranteed for every layout. e26936d factors rejected-job suffix and cold FET reporting; 590d698 removes seven already unlinked definitions and corrects exact filament text assertions without relaxing behavior. Guarded time-domain nextStepSpeed still serves actual endstop/calibration/scan pulses; not dead. Idle shutdown timeout remains actual menu/EEPROM/RF behavior despite removed M85. %op remains grouping display for upcoming automatic grouping. Preserve WobbleFix and useful outputs.
