# Candidate: short shared CMP-continuation admission gate

[Exact archived phase evidence](https://github.com/Nibbels/Repetier-Firmware/blob/e6c27218c4b29d949e957fc824003dc492e7423d/task0032/2026-12-01/push-evidence-1805/phase-probe-findings.md):
32 phase probes on #1805, no extra SREG delay. RF1000 1086+232,
RF2000 1076+240, v2 1088+0, X44 1090+232 clocks. All longest
gaps are service-only CMP continuations from entry to RETI. The
first Advance gate can admit a nested E handler, then immediately
closes on its first resumed instruction. The RF2000 reaches 1316
clocks at phases 32/40; X44 is not a special slow implementation.

Candidate adds one deterministic four-instruction open/close gate
only after serviceCorrectionBetweenSlots() returns. At this boundary
Z STEP is low, applied correction and physical clock published,
no nominal slot consumed, no partially written TCNT/OCR/E state,
Timer1 compare remains masked and temporary TOP 61000 is committed.
Do not admit lower interrupts in the physical pulse/ledger transaction.
Two NOPs give a second eligible boundary after a nested RETI's
mandatory resumed instruction. Preserve the existing early pending
E gate (same machine sequence and prefix proof), terminal checks,
compare clamp, sticky flag and remainder, direction/step constraints,
one physical owner and heater lease fail-off. No hardware tuning.

All existing nested vector owners are nonnested. Their normal
effects are E debt, thermal/PWM/ADC, timer0 timebase, key flags or
UART ring/transport. Foreground cannot run in the new window.
The compare deadline is calculated after the new gate, under the
original closed transaction. This is a source review, not proof of
global alias/ownership or no timing loss: all exact linked audits,
P0, pulse/position/debt replays and resource/stack/pair gates remain.
New linked audit checks the exact two-NOP sequence and I topology;
nested replay checks mask, TOP and absence of unfinished STEP/E
publication at the new gate. Reuse identical phase fixtures to
compare against archived baseline. Test actual max gap reduction,
E latency, pulse count and speed, compare wrap/clamp and heater
response. A higher pending PWM or other vector can still win the
gate; no claim that UART is necessarily selected or FIFO guaranteed.

Exact four-board candidate qualification passed #1821/#257/#777 and
#1822/#258/#778. The paired actual-RX replay fixes the RF2000 loss
counterexample; all movement and safety assertions remain. Resource,
throughput and E-age tradeoffs are explicit in the
[qualified checkpoint](Task0032-evidence-1821-1822.md). Development
integration still requires the exact pushed-SHA checks. No global
workload or release proof. FLASH FORBIDDEN.
