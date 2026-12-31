# Moving packet windows at constant rate after N238, X44 build 2995

Run with assertions enabled in the ports environment.

```sh
python -B -m joint.wait_rxforkmovezero source 2995.zip Csrc snapfg30c \
  mot30-forkmove.out mot28-forkx.out cal28-forkgrid.out > mot30-forkmovezero.out
python -B -m unittest joint.wait_rxforkmovezero_test
```

The observation directory is the output of FORKFGBOOT. The expected
WAIT_RXFORKMOVEZERO digest is
`2ba5d7e270d768c3170d6c1938bbf652c713aaa1cd9432c5412f77ef34bf3203`.

| Pause | Packets | Potential Timer1 steps | Joins | Positive bookings | Smallest margin to the next excluded Timer1 flag |
|---|---|---:|---:|---:|---:|
| 0 ms | N239–273 | 179 | 25 | 22 | 273 clocks at N272 |
| 200 ms | N244–257 | 73 | 3 | 8 | 1144 clocks at N249 |

## What is bounded

The cut is the last foreground observation before the first byte end.
Each window includes the last byte end plus 1919 clocks. The timer may
be selected before the first byte ends. The 6080 rate gives a 2632-clock
period and the earliest anchor gives a minimum flag separation of 3200.
The per-step interval check also tests the TOP update, admission and
completion limits under the FORKMOVETIME service assumptions. A positive
booking raises the lower bound. The output supplies `times`, `excluded`,
`margin` and the optional `booking` including the earliest sample, the
six service bounds and the earliest subsequent OFF flag.

The occupied descriptors, remaining steps and Bresenham remainders
determine the line and the pulse decision at every X. A normal handoff
requires the successor of the new line as well. The ring wrap at X6888
admits both index wrap branches. X7711 uses the first pass of slot 221.
The repeat bit is set and the done bit clear, the line is exhausted,
X motion is nonempty and the machine fault latch is clear. The achieved
rate at 0x078c remains 6080 through path initialization. The repeat branch
sets the done bit, restores the full length and initializes the second
line without retiring the slot. Its Timer1 cost is 2988–3781 clocks.
The following X7712 starts at zero phase and books the first E pulse.

Each booking window starts with A disabled and has one possible booking.
The previous A has returned more than 2470 clocks before the earliest
sample. The positive pulse is selected before the rounding CLI. The two
gains round to 14 with no residual. The six other windows with a live
prior OFF (0 ms N240, N244, N255, N261 and 200 ms N245, N246) have no
new booking. The prior ON cost and the OFF date are checked separately.
The AVR probes run 12 variants per step, 3024 checks in total, including
the two OCR0A distance classes. Timer0 B and overflow can already be
pending, as at 200 ms N257. Their joint accounting belongs to the caller.

## Delayed height requests

| Pause | First X at new mesh height | B tick | First X with new physical Z | Consecutive post-RETI states checked |
|---|---:|---:|---:|---:|
| 0 ms | 7086 | 32812 | 7124 | 40 |
| 0 ms | 7467 | 33125 | 7497 | 32 |
| 0 ms | 7848 | 33437 | 7886 | 40 |
| 200 ms | 7848 | 33437 | 7899 | 53 |

The comparison counter, request bit, next Timer1 flag, physical Z,
target and applied level are checked from one step before each threshold
through the correction. A pending B at the cut has yet to decrement the
counter. In the closest case the X7497 flag is at +25,561,956, after
the N261 limit of +25,558,794. The 200 ms N248 cut already has a request
outstanding. In both cases the later physical correction is tied to the
consecutive pinned states. This remains conditional on that foreground
history. The report makes no claim about arbitrary dispatcher reordering.

The earlier FORKX queue counts and 219 returned Timer1 instances are
cross-checked against the bounds. At the end of 0 ms N273 the last
X7896 flag is only 34 clocks before the horizon. The remaining interval
uses the graph bounds without assuming a recorded return. These checks
supply movement costs to the joint analysis. UART deadlines, firmware
release and physical acceptance remain separate.
