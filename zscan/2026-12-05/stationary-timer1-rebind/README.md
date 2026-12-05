# Stationary fit: current qualification checkpoint

The integrated implementation is unchanged by this evidence work. Task0032
owns ai-firmware-review. Last fully qualified exact image used here:
2d3b164321a34e41ec2d3a1ee325ec5fda55a82e (Canonical #1920, Native #356,
Supplemental #876). The evidence is immutable/exact-image, not a release.

## Completed
- [Exact fit/idle rebind](reports-2d3b1643/manifest.json): 2290 reachable
  fit instructions per board relocation-equivalent to 44dc8d50; numerical
  own-cycle upper 373424. Healthy idle T1 body <=729 all four boards,
  108 disjoint lease-flag patterns each. Prior image detail:
  [44dc8d50](result-44dc8d50.md).
- [Transition and LCD/ADC witnesses](result-transition-adc-lcd-2d3b1643.md):
  5000 guarded integer rates per board; conditional postvalidation idle
  recovery <=4.638ms vs 115ms earliest eligible pressure conversion.
  Transition walker raw TIFR3=0 specialization remains explicit.
  Both real warm RF2000v2 scan owners: heater and watchdog grant intervals
  around 109ms under normal LCD redraw.
- [Contextual stack and host](result-stack-host-2d3b1643.md):
  887/1022/904/1010 bytes remaining in conditional exact fit contexts,
  574/709/591/697 for M112 preview. M117 and M360 finite warm frames
  received without modeled loss; grants ~110.636/143.273ms. The first
  diagnostic attempt's import error and obsolete dispatch/grant ordering
  assertion were repaired in the diagnostic only; see stack-host-first-attempt.md.
- [Aggregate foreground proof](result-pending-mask-2d3b1643.md):
  exact interprocedural linked SREG/delayed-enable graph. B_0..5,
  then B_0..20 with all witnesses archived in rearm-2d3b1643.
- [Stationary rearm and OVF induction](result-rearm-2d3b1643.md):
  temporary T1 TOP write <=152 own cycles incl. all 108 healthy flag
  combinations. Conditional ordered COMPB rearm 3189/3399/3399/3232 cycles,
  strict <4096, and OVF service 5732/7007/7007/5901 <16384. COMPB return
  may extend into the next compare; carry induction accounts for this.
  Four-channel recurrence slack 47 cycles uses the proven Timer3 wrap
  correlation; retain exact image binding. ADC general stationary
  2-comparisons/conversion bound now incorporates full COMPB carry.
  It does not prove complete scan caller deadlines.

- [Targeted UART phases](result-uart-phase-2d3b1643.md): four 21-byte
  contiguous M117 frames at 250000 baud in the observed first-fit IRQ
  clusters (maximum observed cluster 943 cycles); actual RX ISR consumed
  all bytes with zero modeled DOR/lossFlags. This is finite evidence,
  not a universal bound.

All task-private workflow definitions are preserved in workflows/ and removed
from the active archive workflow path after completion; do not activate them
unchanged for a different image. Full raw evidence remains in the linked
report folders. No integration branch changes.

## Next
1. Rebind on a newer fully green canonical image after checking current
   Task0032 branch. As of this checkpoint, integration HEAD 4059e4df
   is two commits ahead, with the 85-byte slot/guarded-ramp overlay and
   migrated period replay; #1922/#358 still running when inspected.
   Do not copy old 93-byte transition layout offsets. Use ELF DWARF and
   tools/task0032/printline_layout.py and re-run all relevant proofs.
2. Establish or bound re-acquisition of COMPB/OVF chronology after actual
   motion. Close distinct reservation/consumption/lease/progress deadlines
   across fit, actual scheduler, host and foreground. The four-channel
   stationary sample reservation budget is 34.256ms, still not discharged
   by the conservative fit wall bound. Need tighter linked path/window
   proof or a coordinated production change, not a pass from replays.
3. Full system/hardware release obligations remain open; no flashing.
