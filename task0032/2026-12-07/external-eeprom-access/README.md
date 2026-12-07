# External EEPROM access — staged candidate for Task0032

## Current checkpoint

1. Goal: eliminate per-byte sleeps and combine the two bytes of a word read, retaining all persistence, fail-closed and thermal/M112 behavior. This is a separate staged candidate, not an additional production integration owner.
2. Reference: PR #158 exact head `27a6a061ab9fbca440687218b2b77511add581f8`; observed main `cb4725eab7eb32640d306820200783e555c68e86`. Main was not fully qualified at inspection. Last qualified main in Task0032 checkpoint: 547d4696aea76f975b126102ed6ccdac79d2dd8b, push #2081/#517/#1037.
3. Candidate: bounded address-NACK-only ACK polling and sequential word reads with unchanged bytewise writes. Existing bed-mesh recovery assertions retained, simulated busy interval (including MCU-only reboot) and directed transaction tests added. Hosted qualification not yet established.
4. Next: integrate only via sole Task0032 owner, after #158 or explicit reconciliation. Run canonical four AVR/host/IRQ/safety/recovery, native/CMake/pair and supplemental gates; inspect exact linked resources and foreground service tails. No direct main push, no hardware experiment/flashing.

## Hardware evidence

- RF1000 Conrad schematic I851 CTC V2.1, sheet 1, U3 AT24C256C-SSHL-B, 0x50: https://asset.conrad.com/media10/add/160267/c1/-/en/001007508CD01/circuit-diagramm-1007508-renkforce-rf1000-3d-printer.pdf
- RF2000 I851 CTC V3.0, sheet 1, U3/U14 same part, two addresses: https://asset.conrad.com/media10/add/160267/c1/-/en/001395717CD01/schema-electrique-1395717-renkforce-rf2000-imprimante-3d-appareil-pret-a-lemploi-banc-dimpression-chauffant.pdf
- Microchip AT24C256C data sheet: 32768 bytes, 64-byte pages, tWR <=5 ms, ACK polling, random/sequential read. https://onlinedocs.microchip.com/oxy/GUID-FEEC2B39-7B05-43C4-AB92-C76A6F28FB70-en-US-2/GUID-0279849F-AA48-4E9F-B87B-E8E7BCDC7F97.html ; ACK polling https://onlinedocs.microchip.com/oxy/GUID-FEEC2B39-7B05-43C4-AB92-C76A6F28FB70-en-US-2/GUID-0A478C13-C4D9-4697-BE62-320471DCB1DE.html
- RF2000v2-specific physical BOM not independently verified. Keep the existing 10 ms ready retry budget, 100 kHz bus and 3 ms per-event driver timeout. These are not a global worst-case execution-time proof.

## Selected first step

The read pointer transaction is retried only for SLA+W NACK with completed STOP, including after an MCU-only reset while the EEPROM is programming. Read two sequential data bytes, NACK the last one, assign the result only after complete success. Byte programming retains high/low order; an address-only probe after accepted data and STOP confirms programming has completed before returning. ACK is readiness, not proof of correct storage (e.g. WP asserted); retain every existing readback check. Never retry a data NACK, arbitration loss or incomplete STOP. No permanent buffer growth, no bus-frequency change, no EEPROM layout or mesh owner change.

Ideal 100 kHz wire calculation (9 clocks/byte, excluding START/STOP, firmware/ISR costs and service): old readWord 10 ms twice + 10 wire bytes (0.90 ms); new readWord 6 wire bytes (0.54 ms), no healthy-read delay. Old verified word: 40 ms fixed + 18 wire bytes (1.62 ms). New verified word: two internal write cycles (up to 10 ms on documented part), 8 data-write wire bytes + 6 verification wire bytes (1.26 ms), plus ACK poll transactions and service. Polling has a finite 10 ms retry window per operation, with a final transaction potentially completing beyond that window; generic per-event TWI timeout still applies. These are derived nominal budgets, not measured firmware results.

## Deferred page writes

Do not widen generic TWI buffer to 66 bytes just to store pages (StrainGauge has a persistent TwiTransfer). A later candidate may use bounded caller-owned synchronous chunks and a page-boundary split, only for payload after verified marker invalidation. Do not coalesce selector, fold target/intent or format-marker writes, and do not assume power-loss atomicity of a whole word/page. Existing torn-byte replay explicitly enumerates arbitrary values of control bytes; page writes need a new physical-fault model including multiple torn bytes, cuts before/during/after STOP and programming, and verification failures. Respect 64-byte physical boundaries (rollover overwrites the same page), 28-byte payload offset and 1536-byte sectors. Preserve independent stage/commit order, service heaters/M112 between bounded chunks and verify every programmed byte. Evaluate gains against the now-faster simple driver; no premature production page implementation.
