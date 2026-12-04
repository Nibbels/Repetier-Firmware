# Task0032 diagnostic for main-branch Canonical #1882

On the exact `ai-firmware-review` push `b168c1a5604b3b05fe3c98d2b9ed087341d03975`, Canonical #1882 aborts in the linked motion and transport step. The synchronized Z-scan test merge has its own green qualification. [Main-branch job](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47390188188/job/145241142713) · [Canonical #1883](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602581)

The failing case is RF2000v2 numbered G21 Binary V2. The other seven board/protocol cases pass. At clock 1,962,944 the UART model moves an ACK carriage return from the buffer to the shifter and sets UDRE. The RX ISR reads UCSR0A at the same clock, so the model's strict MMIO assertion aborts. The exact linked ISR reads at byte address `0x3b0c6` and masks with `andi r24,0x1C` at `0x3b0d2`. UDRE falls outside that mask.

The two local sensitivity controls give that exact read the pre-event and post-event status, keeping all other UART MMIO checks strict. All twelve ACKs appear in both controls. The complete result JSON is byte-identical across the two orders, SHA-256 `4b66bb90881a01abfcf690151682b0b49f21d067061ca533176a927c52056055`. [Reproduction driver](both-orders.py)

Fetch [artifact 15871366892](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47390188188/artifacts/15871366892) as `canonical.zip`, SHA-256 `4b699e78d6396391b9af2d83507c46ca32c2907da279e9f8fb2f950232f5218f`. Extract `summary.json`, the RF2000v2 ELF, `task0032/irq-cpu.json` and `task0032/linked-transport.json` to `inputs/`. In a checkout at `b168c1a5`, run `python3 both-orders.py /path/to/checkout/tools/task0032 canonical.zip inputs`. The script alters the replay in memory and leaves the firmware and repository files untouched.
