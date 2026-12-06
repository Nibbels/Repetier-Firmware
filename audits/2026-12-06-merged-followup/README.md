# Follow-up on merged RFx000 audit findings

Integration target evaluated at 57af78624d651055fcd080155d4568ef74800a39. This entry preserves two reproducible follow-up findings.

## X45 automatic cooldown on the RF2000 family

The acceptance criterion used here is that when all hotend targets already lie below the case-fan threshold, repeating an unchanged cold setpoint preserves a pending automatic shutdown. A genuinely hot target cancels it. The model also checks an explicit M3121 shutdown with and without automatic restart inhibition. The specified 60 s delay and output ownership are documented in [board-connectors.md](https://github.com/Nibbels/Repetier-Firmware/blob/57af78624d651055fcd080155d4568ef74800a39/docs/board-connectors.md).

At 0 ms the last hot target drops to zero. At 59,000 ms another M104 sets an already cold tool to zero. X45 is still high at 60,001 ms and goes low by 119,001 ms. Repeating M104 on the second, already cold nozzle has the same effect. Five of eleven model cases miss the first deadline. A single shutdown, an inhibited shutdown with M3121 P1, and actual reheating followed by cooling pass. The GPIO result is an extended fan run.

[Regression](x45-cooldown.py) and [output](x45-cooldown.log). Run the Python file with the path to the firmware checkout as its sole argument. It compiles the production M104/M3121 handlers, hotend setter and case-fan logic with a host C++ compiler. Time, target storage and the GPIO are simulated. Exit 1 reproduces the failure at the above commit. A local experiment guarding only the automatic call to requestOff(false) when offPending is already set passed all eleven cases. Any firmware change still needs to preserve explicit delay updates, manual control and latched thermal faults.

## Host configuration replay when combining the Jerk and M360 candidates

The unchanged host-messages replay from aa5f80081f74a9450d2f1593ee21e1051f3268c2 passes all five profiles against its own source. Its pre-fix mode also passes against 57af7862, reproducing the inaccurate configured LCD, lighting and maximum bed target fields and the extra endstop report after a cancelled M119 wait.

A clean two-tip Git merge-tree of 154a80e434e675b5c426266750a89d8f0075f725 (Jerk) and aa5f80081f74a9450d2f1593ee21e1051f3268c2 (M360) produced tree 134ac81f0df033fa21735b26a371a50e99dc6640. Running its unmodified tests/host-messages.py fails during fixture generation. Line 88 indexes the removed text `float accel;` in Printer::updateDerivedParameter and raises `ValueError: substring not found`. The output oracle at line 289 also hardcodes JerkZ 0.40, while the new factory setting is 0.30. This was an isolated source combination. The integrator should retain the full host protocol comparison, including the effective live Jerk, when updating the fixture. The unrelated whole-file pin in task0032-refill-arrival.py is documented in [PR 142](https://github.com/Nibbels/Repetier-Firmware/pull/142).
