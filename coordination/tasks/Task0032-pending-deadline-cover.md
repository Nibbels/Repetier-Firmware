# Pending-specific strict PWM, overflow and UART deadlines

For a target vector that is continuously visible and enabled, the
existing full T1 own-cost response cover charges ramp math even when
the target can actually preempt it. The exact T1 self-mask and
admission-blocked class costs allow a separate sufficient cover.
Only admission-blocked T1 own work, one instruction per competing
RETI, one initially in-flight instruction, higher nonnested
handlers and one equal/lower carry-in need be charged. Keep the
existing conservative maximum foreground blackout at every possible
return, including nested returns. No unexplained foreground slack
or assumed observed wait. Require independent arrival counts including
carry-in, and target enable/mask/clock ownership.

Use exact fixed-profile counts for the longer 1280/4096/16384-cycle
windows to cover the respective strict 1279/4095/16383-cycle bounds.
Endpoints: actual UDR read prefix (entry included by the linked
transport walker); exact OCR0B write prefix plus entry; auto TOV0
acknowledgment at vector admission plus conservative entry. PWM rearm
does not depend on counting new PWM invocations; previous PWM can
be a single carry-in. OVF/RX periodic-work envelopes remain
conditional on independently closing PWM rearm; RX also requires
overflow readiness. Do not equate any positive arithmetic margin
with complete workload admission.

For UART, a next-IRQ response by itself is insufficient: a byte may
not be the oldest. Under strict per-byte response <1280 and wire
spacing >=640, induction from an empty FIFO ensures at most one
older unread byte at the tagged arrival. Charge one additional
complete RX service (even if it overlaps the carry-in). The tagged
byte remains eligible behind that older byte. If the bound holds
for every arrival, two older unread bytes cannot accumulate.
This is a sufficient conditional hardware FIFO proof, not a proof
of foreground ring capacity, parser throughput, actual oscillator
margins or host backpressure. No assumption of uniform 20k arrival.

Keep the old full-own overflow diagnostic as an independent comparison.
Add the 1280-cycle window to exact linked checks, not inferred
observed counts. Full hosted qualification pending. No firmware
changes; no production rate/group choice or release proof. FLASH FORBIDDEN.
