# CU-027 independent narrow Q30 candidate qualified; exact CU-065 Main baseline

## Identities and mandatory gates

Independent PR #243 head 2154405b1eaeb6f5a61969290add7a30fd62994e, tested merge 6b0df2533e51040a0522879955466c220a330df2: Canonical [#2653](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48185393612), Native [#1089](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48185393670), Supplemental [#1609](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48185393476) all SUCCESS. Complete canonical host and four AVR, A73, IRQ/CPU, queue/direct-energy, motion/transport; native recovery, CMake and exact canonical pairing. Main CU-065 integration 9054ad9b8410ab3686f28a266ba2d02e60108ffd also exact push qualified: [#2654](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48185486983), [#1090](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48185487012), [#1610](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48185487030) SUCCESS. Latest Main 152ed1e5392585632c2510929e0b450bf770f6dc differs from this integration only in coordination/CLEANUP_TASKS.md and coordination/tasks/Task0032.md. The combined candidate must qualify independently; do not transfer these results to a different linked image.

Downloaded actual archive bytes, independently recomputed SHA256 and all ZIP CRCs (unzip -tq). Verified all 104 ELF/map/exported-image file hashes across five summaries; eight Native/CMake reports and both exact canonical digest pair reports. Supplemental checkout identity verified for both narrow archives.

| Artifact ID | Identity | SHA256 |
|---:|---|---|
| 16231483404 | CU027 narrow canonical | 793604ddc75cae0b0b50edf23f0a13cf9e2094f36927406d8d1eb6fc6cbd139f |
| 16231373644 | CU027 narrow native | b843b1557c23f95bb00ba63ffe1868a264a279522ffa8f20b4b5c8d991c7e007 |
| 16229495803 | CU027 phase clock | 243c461048fc010905809f9481fb0ba9a2c43ee67c3dfbd0b33be601fc896d2a |
| 16228377654 | CU027 linked-cost model | bb69b8e23ce3e8801944e1dd7569b224dc446562c4ddf9edf61eef9accdf3201 |
| 16229938427 | CU065 Main canonical | 927e754e42726ba1c30a70bb646ef7c6d84b2c29584415c96245c3bd99f16a51 |
| 16230862468 | CU065 Main native | 151f5d2546b295df749a7b7c38520a43d82796e1c5e1946e8b219b3913ed58ea |
| 16210325444 | f8c3d981 baseline canonical retry | 795a6d9ccbd818ef63d863bdce1f274cb5e211c66812c85942e0ef3d3c09e101 |

Both exact native pair reports allDifferencesResolved on all four boards (CU027 changed bytes 613/384/505/380; CU065 Main 463/558/583/417). The pair's native input archive digest describes the CI intermediate, not the final uploaded Native ZIP. Independent hashes verify final bytes separately. All 8 narrow canonical/native symbol inventories lack __divdi3, __moddi3, __fixsfdi, __fixunssfdi. All seven ECMP reviewed helper blocks retain normalized hash, byte size and instruction count on all four narrow canonical boards relative to f8c3d981. No audit adaptation.

Exact narrow host reports: four configurations each 124950 pointwise windows, 57344 fractional windows, 704 quotient/rest cases and 2004 binary32 conversions, three directed old false-window/inward-rounding counterexamples, all four mutation controls rejected. UI 2397/3062/3062/2397 fixtures pass; full ZOS replay passes including S50. SHA256: host/cu027-z-screw-window.txt 76f2e28b5149ebbe73930ce3027225db8f19603847386966142e6aa0b38ebc37; host/ui-formatter-fields.txt 621207ac75b64c815f403054f97ac1851072da9d46a746f92bf4aa264a2731b9; host/z-offset-scan.txt da09884f24d6959aa9f8c84d079b2544d9358aff33dc139450b8e4a45e02e083.

## Actual linked resources

| Board | narrow Flash | vs f8c3d981 | vs first candidate | vs failed wide Q30 | narrow SRAM | SRAM delta | recovery entry padding | CU065 Main Flash |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 232068 | +3024 | +2156 | +128 | 4178 | +3 | 258 | 229446 |
| RF2000 | 238874 | +2960 | +2156 | +128 | 4320 | +3 | 258 | 236314 |
| RF2000v2 | 238836 | +2918 | +2154 | +126 | 4340 | +3 | 256 | 236318 |
| X44 | 234344 | +2958 | +2154 | +126 | 4187 | +3 | 256 | 231786 |

Narrowing eliminated the problematic helper families and restored full audit/pair qualification, **not a Flash saving**. The first floating candidate failed the discrete-window oracle; wide Q30 failed the linked audits. The selected narrow Q30 remains exact within the stated numerical domain. Do not select a numerically wrong candidate to claim savings. Actual combined-image cost must be measured, not obtained by summing isolated deltas.

## Exact-linked diagnostic comparison

Verified A73 ELF/map/disassembly and advance/transport ELF identities for the three canonical archives; CU027 and Main tested SHA and native pair identity as above. Independently compared 336 top-level scalar fields in 28 IRQ vector rows on f8c3d981 versus narrow and versus CU065 Main: zero differences for both. Address-bearing inventories are not asserted identical.

| Board | baseline → narrow foreground diagnostic bytes | interrupt envelope B | baseline → narrow conditional free B | largest closed local mask cycles | lease response cycles | Advance own / flag-to-rearm upper cycles | RX / UDRE max cycles | known conditional sum, 10ms cycles |
|---|---|---:|---|---:|---:|---|---|---:|
| RF1000 | 1687 → 1734 | 136 | 2194 → 2144 | 919 | 22868 | 265 / 3858 | 83 / 84 | 85146 |
| RF2000 | 1660 → 1707 | 137 | 2078 → 2028 | 1192 | 23725 | 283 / 4435 | 83 / 84 | 86488 |
| RF2000v2 | 1660 → 1707 | 137 | 2058 → 2008 | 1192 | 23725 | 283 / 4435 | 83 / 84 | 86488 |
| X44 | 1644 → 1691 | 137 | 2227 → 2177 | 993 | 23112 | 262 / 4015 | 83 / 84 | 86226 |

The foreground diagnostic envelope increases 47 B and conditional free drops 50 B (47+3) on each board. These are linked diagnostic bounds under their existing model, not measured physical peak stack use. All other listed conditional timing quantities unchanged; CU065 Main equals baseline on these listed metrics. RF1000 progressGrantDiagnostic remains false (inherited), all releaseProof false. Full physical thermal/geometry and release obligations remain. No independent linked wall-time measurement of the new cold-path screw advisory or its serial transcript yet; do not claim unchanged total service latency. Measure/derive the cold path and UART impact on the final combined image separately, respecting actual load cases and source ownership.

## Next candidate

CU065-combined local witness: [combined-cu065-preflight.md](combined-cu065-preflight.md), 24 actual-source seam cases PASS with targeted S50 negative control, complete compressed witness retained. Parents preserve exact independent green head and the fully qualified Main ancestry. Push the prepared reconciled combination to the assigned worker branch only, run fresh mandatory combined CI, then verify resources, linked cold-path service implications and exact pair before handover. 0032 alone integrates Main. No flash, hardware test or change to protections, motion, EEPROM, HBS, thermal or audit gates.
