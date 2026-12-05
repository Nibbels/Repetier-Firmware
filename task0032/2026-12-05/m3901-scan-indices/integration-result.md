# Final integration qualification

The production branch `ai-firmware-review` passed [Canonical #1920](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47463169630), [Native AVR and CMake #356](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47463169689), and [Task0032 simulations #876](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47463169690) at `2d3b164321a34e41ec2d3a1ee325ec5fda55a82e`. The firmware subtree is `918fa8665b7bd427e337e50b137876e3c4256142`.

[Coordinate replay traces and their baseline comparisons](hosted-final-coordinate-replays.tgz) record the typed EEPROM arguments on each board.

The firmware contains the M112 stop and receive priority changes, the M3900/M3901 coordinate validation, the four signed 5 mm withdrawal fixes, and the merged PRs #133 and #134. The foreground M112 timing measurements start with bytes already received. The heater and step traces are simulated linked AVR outputs. Qualification included no printer run.

The earlier Canonical runs #1918 and #1919 failed their linked serial replay. Its byte-consumption observer counted looks ahead in the receive ring. The corrected observer records tail advancement and counts each byte consumed once. The frame witness also follows the ownership transitions in the linked code when the compiler inlines the framing routine. [Replay on the four #1918 images](../m112-admission-44dc8d50/priority/hosted-corrected-observer.json).

Both published AVR build profiles were compared between `e355df5f772712557c35a8432f3751737b275d6d` and `2d3b164321a34e41ec2d3a1ee325ec5fda55a82e`. All 40 board firmware and recovery files checked were byte-identical. [Per-file results](unchanged-images.json). [Exact final CI and artifact record](hosted-final.json). [Paired build comparison](hosted-final-pair.json).
