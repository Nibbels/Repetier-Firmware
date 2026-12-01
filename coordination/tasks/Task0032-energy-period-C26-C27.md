# C26 first linked reciprocal candidate / C27 modular correction

First candidate source d1b8546b2f38d10848b42b32aa62a2aefff0a74f, tested merge 9c07c042586d631121ec996b5064f69dd70c9408. Canonical run46642402232 and native run46642402261 failed; supplemental run46642402220 passed. All four canonical recovery builds and native/CMake recovery builds actually succeeded; native comparison correctly refused the canonical host failures. Initial unpadded/placement attempts did exceed the maximum padded image; existing recovery layout solver found compliant final layouts without relaxing margins. Canonical final artifact15484813211 SHA256 00eb61d20546aefb1437bdd6571d9937c6cf6bccbf58f3dde59acd1a72f02d30, CRC and 24 manifest member hashes independently checked.

| Board | Raw B | Final B | Static SRAM B |
|---|---:|---:|---:|
| RF1000 | 243032 | 246504 | 5779 |
| RF2000 | 249500 | 251638 | 5743 |
| RF2000v2 | 249504 | 251634 | 5861 |
| X44 | 245430 | 246192 | 5758 |

Raw increase exactly 402 B on all four, not the differing padding. Host task0032-long-wait and task0034-guarded-drive extract actual StepExecutor source but did not include new ExactQueuedPeriod.h; task0027-timer-wait transitively invokes long-wait. Missing namespace compile error, not arithmetic discrepancy. f63ececa67ec356ad30082cb2f0b5a87c4d955cd adds the two includes, no change to assertions or firmware. Requalification runs46643256020/46643255907/46643255873; do not claim a green candidate until complete.

## Independently measured actual linked RF2000 period code

Restricted local instruction interpreter derived from linked_motion.py arithmetic/stack semantics, checked against the exact #1674 linked report: old wide accepted 656 cases 99/105/115 cycles and 8 B stack; rejected 2473 cases 37/296/641 cycles and 8 B stack, all numbers reproduced. New actual 788 high-denominator cases 111/111/119 cycles, 10 B stack; 18 low-denominator cases 44/264/648 cycles, 7 B stack. Exact result, zero register, callee-saved registers, I bit and stack balance checked each call. Finite diagnostic, isolated entry-to-RET; no nested IRQ/caller cost or WCET credit.

| Max steps/s | Accel steps/s² | Direction | Full mean | Wide mean | Table mean |
|---:|---:|---|---:|---:|---:|
| 31250 | 100000 | accel | 230.25 | 111.40 | 116.41 |
| 31250 | 100000 | decel | 230.25 | 109.16 | 116.41 |
| 31250 | 228570 | accel | 230.16 | 130.45 | 116.40 |
| 31250 | 228570 | decel | 230.16 | 119.82 | 116.40 |
| 31250 | 512000 | accel | 230.20 | 198.93 | 116.19 |
| 31250 | 512000 | decel | 230.20 | 142.46 | 116.19 |
| 31250 | 1500000 | accel | 230.10 | 292.18 | 116.64 |
| 31250 | 1500000 | decel | 230.10 | 211.11 | 116.64 |
| 11520 | 128000 | accel | 235.38 | 207.00 | 133.05 |
| 11520 | 128000 | decel | 235.38 | 183.02 | 133.05 |
| 7000 | 1680000 | both | 234.73 | 284.20 | 163.87 |
| 1000 | 10000 | both | 261.42 | 280.42 | 287.42 |

Synthetic exact energy recurrence, not a workload arrival certificate. The first table removes high-accel hint failures but has mild low-accel and low-D regressions and two extra high-path stack bytes. Do not select solely on raw flash. Actual RF2000 queuedEnergyPeriod at 0x105b4 computes the two LPM addresses independently and saves r12..r15 for the 32-bit residual comparison.

## C27 optimization candidate

Read three consecutive bytes via AVR LPM (first knot low/high and next knot low). Since monotone adjacent differences are <=119, low-byte subtraction modulo 256 equals the exact slope. No second address or fourth LPM. For t=ceil(N/D), q=t+k, |k|<=1, e=tD-N in [0,D-1], residual delta=e+kD is in [-D,2D-1] subset [-65535,131069]. Modulo 2^24 therefore preserves the sign in bit23 and the complete magnitude when nonnegative. Four unsigned 8x8 products compute low24(qD), followed by explicit subtraction of N modulo 2^24 (0xe84800). Negative -> q+1; nonnegative high byte !=0 or low16>=D -> q-1; else q. No full product, no libgcc call, restore r1. Same exact period and no SRAM/rate policy. The wrapper selects old full divider directly for D<8192. Host exhaustive oracle stays unchanged, and linked ABI/results and complete ramp measurements remain mandatory. Inspect generated assembly and all safety/IRQ/recovery analyses before selection. No assumed speed or stack credit yet.

Stage after C26 full qualification, not before. No competing production arithmetic path beyond exact low-D fallback. If C26 CI fails, resolve that first, rebase or discard C27 as appropriate.

Local independent four-partial-product modulo24 model passed all 65536 D inputs with UBSan/ASan, exact oracle, same seed counts. This does not execute AVR inline asm; actual linked qualification remains required. C26 subsequent # host step failed after the primary build/host and A73/IRQ passed; the new oracle's q+1 host integer promotion reproduces -Werror=sign-compare locally. f84d2bb7b14ee80848ae76b702301ff4130e0ae2 fixes the unsigned comparison and preemptively supplies the new arithmetic header to the actual-source direct replay. Do not waive strict warnings. Current linked run remains valuable and should finish before ref advance.
