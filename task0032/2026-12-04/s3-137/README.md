# RF2000 short-segment and wire qualification

The stock simulated RF2000 uses 280 E steps/mm. The operator supplied 35 ms Advance and E/XY/Z jerk settings 12/17.7/0.28. Input identity, firmware initialization, positive and zero-Advance controls, full-frame ACK rules and the original two excerpts are in [S3.136](../s3-136). The private source stays with the operator.

## Software ring counterexample

The linked RF2000 image for `28caee14df690d09f87afebafa87893c3a98e1d6` processes the excerpt starting at source line 102255. The sender uses complete numbered Binary V2 G1 frames without padding. After 30 completed acknowledgements it offers the following bytes 800 CPU clocks apart (20,000 B/s). At first software-ring overflow all 24 motion slots are occupied. Byte 788 is byte 40 since the switch, in command 36. The USART was read 788 times and the foreground had released 660 bytes. The resulting 128-byte requirement exceeds the 127 usable ring slots. No hardware DOR occurred before this event. The firmware generated 40 X steps and 251 Y steps and ran the powered heating fixture. An unrestricted start from the first command instead overflowed at byte 194 during movement preparation.

This falsifies sustained uncredited admission for this initial state and arrival schedule. A sender that waits for sufficient complete-frame credit sees different service. The isolated five-frame burst from source lines 40980–40984 (110 bytes, 800 clocks between starts) fits. With its ten predecessor commands, the 15 commands were acknowledged, emitted a net 12 E steps, and ended with zero pending E.

## Named predecessors

`0e1a03652da9dbe7bb32b25b1279633965450bc7` introduces shared binary frame sizing on the integration branch. Its local four-board links save 186 application bytes each. Qualification of that revision and of subsequent pressure-planner changes must be recorded on their actual images. Measurements above belong to the named predecessor.

`releaseProof=false`.
