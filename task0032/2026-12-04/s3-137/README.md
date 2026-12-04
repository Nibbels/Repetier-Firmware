# RF2000 short-segment and wire qualification

The stock simulated RF2000 uses 280 E steps/mm. The operator supplied 35 ms Advance and E/XY/Z jerk settings 12/17.7/0.28. Input identity, firmware initialization, positive and zero-Advance controls, full-frame ACK rules and the original two excerpts are in [S3.136](../s3-136). The private source stays with the operator.

## Software ring counterexample

The linked RF2000 image for `28caee14df690d09f87afebafa87893c3a98e1d6` processes the excerpt starting at source line 102255. The sender uses complete numbered Binary V2 G1 frames without padding. After 30 completed acknowledgements it offers the following bytes 800 CPU clocks apart (20,000 B/s). At first software-ring overflow all 24 motion slots are occupied. Byte 788 is byte 40 since the switch, in command 36. The USART was read 788 times and the foreground had released 660 bytes. The resulting 128-byte requirement exceeds the 127 usable ring slots. No hardware DOR occurred before this event. The firmware generated 40 X steps and 251 Y steps and ran the powered heating fixture. An unrestricted start from the first command instead overflowed at byte 194 during movement preparation.

This falsifies sustained uncredited admission for this initial state and arrival schedule. A sender that waits for sufficient complete-frame credit sees different service. The isolated five-frame burst from source lines 40980–40984 (110 bytes, 800 clocks between starts) fits. With its ten predecessor commands, the 15 commands were acknowledged, emitted a net 12 E steps, and ended with zero pending E.

## Named predecessors

`0e1a03652da9dbe7bb32b25b1279633965450bc7` introduces shared binary frame sizing on the integration branch. Its local four-board links save 186 application bytes each. Qualification of that revision and of subsequent pressure-planner changes must be recorded on their actual images. Measurements above belong to the named predecessor.

## Pressure and continuously offered wire load

`fractional-deposition/first-direction.tar.xz` reproduces a rejected cold-singleton optimization. A tool change resets the logical direction while the GPIO pin retains its earlier polarity. Opening the gate for a lone step would admit a real reversal. `fractional-deposition/rolling.tar.xz` repeats the 32-command analysis after 11 genuine predecessor moves. The pending positive singleton follows a known physical reversal in that run.

`rf2000-transport/transport-witness.tar.xz` includes full-file timed density, finite 110-byte bursts, receiver overflow, credit-paced motion, simulation checks and the 96-command subdivided example. In that example, retaining one original line's feed, signed extrusion and endpoint permits sustained 20,000 B/s on geometric grounds. The running firmware accepts 5,645 B/s through the final ACK with full command credit. In the central window all 48 ACKs complete without waiting on a full queue. The trace contains three net E steps and zero residual debt. These are simulator measurements.

`qualification/0e1a0365` contains the complete qualified receiver predecessor in restorable form. `qualification/d259b080` records the actual failed planner build and its separate pair diagnostic.

`releaseProof=false`.
