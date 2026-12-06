# #138 — TCNT3 zero-duty lease observer and targeted recheck (2026-12-06)

Original exact test merge b4bb7f0e9149d5e1ca56dc92e85f212a9b5bdffa, PR head 58fa0efd2c215d625dc9e3f53e3a616926abf51d, base 57af78624d651055fcd080155d4568ef74800a39. Canonical [#2002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47586830826) failed in peripheral_fixture.py:232. Native #438 and supplemental #958 passed. Original artifact 15961887495, SHA256 8a552c61339495edbe8f65cdf723f0a6d60ab5801a0572dc1bb0c9bc451082c9. The failed assumption was that any TCNT3 latch ambiguity in this context must publish an ADC batch stamp. Actual linked read was the zero-duty heater lease guard.

## Repair and observations

Test-only commit [9332cf80](https://github.com/Nibbels/Repetier-Firmware/commit/9332cf80ac9a1795d3e5c43d849a2d156bb64d77); production subtree unchanged. Verify exact linked owner, ready/not failed, masked state, r1=0, actual zero duty, taken branches and return without time-dependent output. Preserve full CPU/SRAM equality, with no stamp normalization for this case. Negative shape/owner/state controls remain. No powered lease claim.

| Board | Read PC | First/last clock | Before/after TCNT3 | ISR entry/return | ADC reads before | batch stamp |
|---|---|---|---|---|---:|---:|
| RF2000v2 | 0x1197c | 528639/528640 | 2064/2065 | 528495/528872 | 128 | 2049 |
| RF2000-X44 | 0x28590 | 1577409/1577410 | 5137/5138 | 1577265/1577628 | 384 | 5121 |

Each new observation includes both uniform read orders with both relevant ADC orders. Same complete state at ISR return. No ADC batch stamp write at these reads. The other existing peripheral checks are preserved.

Local exact-image replay: RF1000/RF2000/RF2000v2/X44 peripheral cases 6/6/8/8; 8 foreground, 5 DMS, 2 TX, 2 command, 2 planner, 4 planner-extrusion cases per board. All 120 selected cases pass; additionally 4 v2 reset-start cases pass. Peripheral minimum FIFO pair slack 604/600/91/353 clocks, not a global margin or universal service proof.

| Board | ELF SHA256 | SHA256 of full local peripheral JSON (indent=2) |
|---|---|---|
| RF1000 | e2627029bed74a2e93d13dbbd0f1084ead16ec9efa8351d6941f145301f644e2 | 1a7e2253fc9c01f257c8a223107cdd8348120e7ccc4e267a69be0deb5941e0be |
| RF2000 | 13985ea3aa4201d4be8d0f1595403b95cc4541746efe65b4927c28ebf7062082 | ad314680340ca48b76e0d5bda8fa14a09b90944feb9e7b83825dde2f6f00bd53 |
| RF2000v2 | cf4fc787026dbd1dc03857f0ea434cb17df3f4972b1920ae60ee8b1765d52592 | 56ca6b9f03a55b9299ec9c26b7ef9fb62d49bbf53a8917939276b1d9a7a2fa49 |
| RF2000-X44 | d42d2beec81167321edaf7ca26fa1887d52d296bd686d7469d029bc2e28f7752 | fa2b1a4895b14a922d72f0ee6ef04f6251be90e7504755e043d695cef41fab4c |

Reproduction: obtain original ZIP, verify its SHA256 and extract. Check out 9332cf80. Run the board-local calls in replay.py from tools/task0032. All reports use the original canonical IRQ/transport reports and actual ELF, not rebuilt images. Verify source members against checkout (only Arduino-generated first #line prefix may differ). Complete bulky local JSON reports are identified by hashes rather than copied here; replay regenerates them. This is diagnostic evidence, not canonical qualification. New test merge 75be7485757164daac51b625eab739c9ec79b3a6: #2003/#439 pending, #959 green when recorded. No merge or release authorization.
