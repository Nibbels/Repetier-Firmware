# Baseline hardware-model comparison

Firmware: f132031fb7721a3e4e367095e3a0248ebffcb981, exact Canonical #1817.
The archive manifest binds all original uploads and retained images.
No hardware experiment was performed.

[Diagnostic ZIP](baseline-model-diagnostics.zip), SHA256
aaa884a807e73d95cc772106421f05d2804fc1c5dc40d03aad77203a6c574c84,
contains the corrected full T1/E baseline report, six finite actual-RX
cases per board and two detailed RF2000 loss traces. [Model manifest](baseline-model-manifest.json)
records exact model sources and member digests. The additional RX guards
were independently checked on the RF1000 case and do not change timing.

The Timer0 model now schedules OCF one timer clock after equality,
and every top-level RETI is followed by one declared idle NOP. Comparing
old and corrected adapters on unchanged RF1000 code raises the selected
phase-zero E pending maximum from 21 to 26, delivered request age from
53905 to 70247 cycles, and compare response from 678 to 737 cycles.
Physical counts remain 576 primary / 812 E / 32 CMP. This is a model
correction, not a firmware speed improvement.

The actual RX extension has two FIFO entries, a completed shift register
and byte-specific DOR. Six finite 96-character cases retain every byte
on RF1000, RF2000v2 and X44. RF2000 phases 0 and 32 lose byte ID74 under
both equal-cycle event orders. All movement assertions still pass;
95 UDR reads / 74 ring bytes / firmware loss flag8 correctly expose
the physical-model loss and subsequent software quarantine.

Phase0: closed CMP Timer1 95805..96879, E 96880..97120, RX begins97121.
Bytes72/73/74 complete at95847/96487/97127. Start75 at97151 discards74;
the UDR FIFO pop follows at97154. Phase32 misses its critical start
by34 cycles. The records retain these failures without converting them
to successful no-loss tests.

Receive starts and completions are declared events (640-cycle period,
completion at start+616). NOP foreground, no PWM/OVF/TX, no receiver
sampling/oscillator or general workload guarantee. These are diagnostic
counterexamples, not hardware acceptance or production admission.
