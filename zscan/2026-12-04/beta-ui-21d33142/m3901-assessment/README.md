# RF2000v2 M3901 retirement comparison

The control contains zScan with UI PR #131, removal of the M3902 R/E editing modes, and removal of M3941. Hosted source head 21d331423a92ba1138f5a78c5c8dad93dafda684 and the local control use production tree 566e8f9714ceae988e14a0b263d9fb6211dae2eb.

Both the original control and an independent clean repeat require 256574 raw Flash bytes and 6142 global SRAM bytes. Removing the M3901 dispatch and the conditional scan-start mode gate while preserving the existing report text increases raw Flash by 112 bytes. Updating all four dedicated report prefixes as well yields a net increase of 88 bytes. The full M3900 configuration, echo, and scan behavior is present in both private comparisons. The shared 6142-byte global SRAM figure is identical in every case. All four full links reach and fail the existing RF2000v2 size guard.

The package preserves both complete patches relative to the original source tree. Apply each independently in a diagnostic checkout of the source head. The comparison uses the standard repository native build driver, avr-gcc 7.3.0-atmel3.6.1-arduino7, RF2000v2, UTC, compiler epoch 1796340100 and the pinned Arduino AVR 1.8.6 STK500v2 bootloader replay input. Each case includes its original full raw map, section sizes, linker script, driver summary and normalized-argument provenance. The sizes reproduced on a clean repeat. Embedded checkout and temporary directory names can change the original map hashes between rebuilds.

The production branches retain M3901. These private measurements measure the Flash tradeoff. They provide no hardware qualification.
