# Conditional M360 formatting line bound on #1953

Current exact integration acbca7e8a2a9438274995afefa1d8274ec37ad54, Repetier subtree 7512d86748562234ac07e8eb643c5f322fee8bad. Canonical #1953, Native #389, Supplemental #909 green. Artifact 15947925526 SHA256 154ba731836ef4c5657755a7e6d6132e0a51df6b22771b9d882f703083da0cc0. No production modification; sole production writer Task0032. Prior stationary and phase re-entry proof already rebound in 8ed5e55f. This analysis closes the specific formatting subsection's conservative own-work requirement, not the full caller/thermal path or a production patch.

## Method and scope

[m360_static_1953.py.xz](m360_static_1953.py.xz), compressed SHA256 2ca7c38fed2373e3e033e7303e30126a6b7bb50095dd9e5787106873641515ab, expanded SHA256 91d3eff9f211315f853b6efe31eeda99e9840178a219759aab60d56f3fa53e2b. Local four-board report SHA256 6ae21ce9f23a13eee01c216365aee60a0e847e951b699e84b3d1de3d085cbeff (168624 bytes). Dependencies as pinned in earlier M360/fit/joint-reserve proofs. Uses networkx 3.6.1. Independent [hosted reproduction 47559104120](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47559104120) passed (job 145795976934, exact archive commit 807d29074455bd4119c108016bebe8786a084cdc). Original local and hosted report SHA256 match. Full [compressed result](m360-static-1953.json.xz), 5072 bytes SHA256 dbf3eaee9cdb3a2fdba726fe4584b8a507776953e6a4dc6bf476415bce0eef84.

- Exact image/summary/source SHA checks; formatting/dispatch/serial prepared sources unchanged since #1951, plus DecimalDigits.h pinned. Inherited finite nonnegative report numerical domain (rounded integer part representable) and previously reviewed generic AVR finite-operand library loop contracts. No newly established bound over all configuration writers.
- Discover actual report block and direct call sequence with isolated healthy M360 execution. All direct calls in the discovered report are fixed literal flash-string arguments (checked actual LDI pair and bytes), or serial char output. Single-extruder report block straight-line, 44 complete lines. Dual-extruder block 48 lines, only two executed branch instructions in interior: fixed tool-index compare and jump back, with initial index 1, reinitialization to 2, no writes to index within body, AVR ABI preservation in callees. No report-content-dependent dispatch branch. Com::config float overload passes two decimal places; actual tool printFLN calls set 2; source default 2. Source/linked call boundaries reviewed. Covers from initial report string setup to last line call return, excludes surrounding dispatch prologue/epilogue.
- Exact machine instruction widths/bytes and direct control targets checked. Enumerate all reachable direct formatting helper paths and tail jumps. Treat calls by recursive upper bound; reject unreviewed cycles/indirect control. SCC bound partitions by reviewed loop latch, counts at most n+1 acyclic fragments; nested decimal loop bounds reset for each of ten places. DecimalDigits subtraction <=9 per digit since remaining value <10 times divisor, initial uint32 place9 or uint16 place4; RAM string <=10 digits. Every report flash label/prefix plus NaN/Inf/Newline strings is fixed and <=27 source chars; 27 backedges charged conservatively. Rounding and decimal loops <=2 backedges each. Generic finite AVR library caps inherited, actual edges checked. No arbitrary data-dependent pruning. Serial waiting loop contributes zero nonpoll clocks only at the nine exact reviewed poll instructions; other instructions and call/return are charged, poll work separately charged using prior conditional lemma. Includes error branches in formatting own bound; health and no TX failure remain required by outer ledger.
- Local discovery on all four images passed; previous first attempt used dispatchMachine as all-board root, failed RF1000 due inlining; corrected RF1000 actual Commands::executeGCode root and reran all checks. This is a tooling fix, not production change.

## Results and choice of candidate

| Board | Report lines | Max single-line nonpoll own upper | Total formatting body upper | Measured nonpoll direct fixture incl outside dispatch |
|---|---:|---:|---:|---:|
| RF1000 | 44 | 30495 | 691076 | 127929 |
| RF2000 | 48 | 30510 | 793859 | 145693 |
| RF2000v2 | 48 | 30510 | 793859 | 145693 |
| RF2000-X44 | 44 | 30495 | 691076 | 128016 |

These bounds are deliberately coarse, not cycle measurements. No hypothetical future checkpoint code linked or executed. Reuse #1953 conditional stationary reserve budget and exact IRQ/transport costs. One worst fit remainder 282624 own clocks, at most one readFrame consuming 127 bytes -> healthy RX cap 256 with endpoint carry. Initial 63 TX bytes + carry, one report group plus **explicit assumed** 64 other foreground TX bytes (not a proven cap), separate empty IRQ count. Charge prior conservative poll own cap 664 per possible publication plus two clocks per intersecting IRQ job, then the static nonpoll format cost. Remaining requirement for all other work (parser/preview/caller/thermal-to-reserve and non-IRQ waits) in clocks:

| Board | One complete line | <=96 bytes | <=128 bytes | <=192 bytes | <=256 bytes |
|---|---:|---:|---:|---:|---:|
| RF1000 | 363479 | 270356 | 215593 | 109617 | 36998 |
| RF2000 | 182555 | 89447 | 34684 | -71292 | -156289 |
| RF2000v2 | 182555 | 89447 | 34684 | -71292 | -156289 |
| RF2000-X44 | 272001 | 178878 | 124115 | 18139 | -54480 |

One complete line: max 39 bytes, max own 1.906875 ms, remaining required other-work cap on RF2000/v2 11.4096875 ms. 96 bytes -> 5.5904375 ms; 128 -> 2.16775 ms. A service opportunity at each complete line is simpler and has a substantially larger proof budget than a new grouping counter. Keep thermal-only service outside byte writer and avoid nested command/menu/scan dispatch. Existing M205 pattern relevant. This does not yet prove the actual complete service gap, reentrancy, new binary or resources; do not extend safety deadlines. A wider panel-scan host-dispatch policy change is a user-visible choice, not silently selected.

Next: finish proof of remaining healthy caller/thermal path or hand off a precise minimal checkpoint candidate to Task0032. Preserve host-started scan ownership and no changes to shared production code. releaseProof=false.
