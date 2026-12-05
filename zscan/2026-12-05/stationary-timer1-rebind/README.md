# Stationary fit: current qualification checkpoint

Current exact image `2d3b164321a34e41ec2d3a1ee325ec5fda55a82e`: Canonical #1920, Native #356, Supplemental #876 successful.
Existing production implementation unchanged; Task0032 owns ai-firmware-review.

Completed on this image: [run 47465973450](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47465973450), stationary Timer1 729 own body clocks on all boards (108 healthy Timer3 patterns each), old conservative COMPB response 3714/3969/3969/3809, numerical fit reachable 2290 instructions per board relocation-equivalent to 44dc8d50. Inherits numerical 373424 own-cycle bound under existing valid numerical contracts. Full raw reports archived in reports-2d3b1643; verify manifest decoded hashes. Prior 44dc8d50 result in result-44dc8d50.md.

Pending this checkpoint: separate exact-image transition and both LCD/thermal warm
replays, using existing archived test inputs and new task-private diagnostic job
without a duplicate build. ADC refinement is conditional on a continuous stationary
state and foreground mask constraint **through the entire publication window**.
Do not promote the tighter reservation budget to an entire scan or safety proof
without closing that condition. UART, M112, global stack and hardware obligations
remain. No production changes or merges. The current workflow only reads
existing canonical output; remove it from active archive workflow path after work.
