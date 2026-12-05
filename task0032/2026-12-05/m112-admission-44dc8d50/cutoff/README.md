# Manual reset output cut

Production source 54f96171dee572792060b9da4ae5a99065f9aa22, parent 44dc8d50902e4fa9a407a44ef7a8fd157806455e. These results cover the isolated output cut. Serial priority has its own qualification.

The linked replay enters the actual Commands::emergencyStop with the watchdog enabled, STEP and driver enables active, the heater pins high, the board accessories set, and the dedicated X44 cooler inactive. It executes through the watchdog park and checks GPIO polarity, rising STEP edges, timer masks and reset-time heater targets. The reference left four or five motor enables active. All four corrected images had heater, STEP and driver outputs low at the park. The X44 heatsink cooler was high. The elapsed instruction counts begin at entry to the accepted stop. They exclude byte transmission, foreground admission, reset timing and physical hardware.

Reproduce with baseline and candidate native evidence directories built using the pinned build driver and bootloader. Each board directory must contain disassembly.txt, symbols.txt and build/Repetier.ino.hex.

```sh
python3 replay-output-cut.py "$source" "$baseline_build" "$candidate_build"
```

gpio-replay.json contains the per-pin-group results and terminal-result.json the linked path cycles and section sizes including recovery padding. local-images.json identifies the local native and canonical image members. cfg.json and timebase.json cover terminal masking and the direct Timer0 writers. The production proofs live in tools/task0034/terminal_reset_proof.py and tools/task0039-overflow-readiness.py. No hardware run was made.
