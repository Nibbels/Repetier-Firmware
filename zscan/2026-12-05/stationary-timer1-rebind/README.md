# Stationary Timer1 rebind — active Z-scan checkpoint

Read-only continuation of [1259ebc](../integrated-service-44dc8d50/README.md).
Task0032 remains sole integration owner. No production writes, merge or flashing.

The actual healthy stationary fit has ZMotion::scanInProgress() false: Motion.cpp
sets it true only for the guarded move and clears it once directMoveActive()
is false. The previous conditional CFG walker did not specialize that byte
(it allowed either branch); its important premises are cleared target/applied
correction, empty queue, direct idle, cleared E lead and disarmed compare.
Do not replace these with an assumption that all scan time is inside the
guarded-motion flag. Rebind the actual idle graph and layout on the exact
last fully green canonical image, 44dc8d50, before transferring any cap.

The task-private workflow consumes the existing canonical ZIP, does not build
a duplicate firmware pipeline, checks original SHA256, linked ELF/HEX/A73
hashes, DWARF field layout, and specializes the older archived CFG walker
with actual stationary false and healthy disjoint Timer3 flags/enables.
The analysis assumes a steady, already admitted idle schedule; it does not
prove the transition from motion, chronological COMPB over foreground,
fresh ADC, UART admission, stack or release. A failure is an analysis result,
not authorization to weaken the heater or motion gates.

Pending: inspect exact workflow output, archive complete results and apply
the updated conditional bound. If current target advances, repeat the exact
image binding on a fully green tuple, then close entry/foreground composition.
Hardware acceptance remains separately authorized.
