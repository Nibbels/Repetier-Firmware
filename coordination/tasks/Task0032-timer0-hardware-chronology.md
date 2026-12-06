# Correct Timer0 flag chronology and top-level RETI continuation

Hardware review of the prepared `25c223b` candidate found two model
errors; no firmware timing setting is changed by this correction.
[ATmega2560 datasheet DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf),
sections 16.5/16.8, figure 16-10 (pp.117/124), sets normal-mode OCF0x
one **timer clock** after TCNT0 equals OCR0x. At /64 that is 64 CPU
cycles. The four live linked E replay adapters had scheduled at equality.
They now share separate equality and flag instants. Their existing
sample/OCR/W1C transaction still must finish strictly before equality.
Timer1 CTC already uses TOP+1 and resets to BOTTOM at that release;
there is no additional Timer1 tick to add.

The standalone E supply and completion bounds also paid only the
equality wait. They now allow interval+2 ticks per chunk (one phase
guard and one flag delay), and 42 ticks after a 40-tick direction wait.
The previous 36-tick example allowed 2368 cycles; the realizable
phase-zero flag wait is 2432. Existing joint-window visibility costs
remain as additional conservative allowances. The older shorter-gap
arrival upper bounds remain conservative, deliberately not tightened.

Datasheet section 7.8 (p.18) requires a resumed instruction after
RETI, even with an interrupt pending. The nested T1/E adapter already
modeled the in-T1 case, but all four top-level serial/nested adapters
could select the next vector at the same cycle as RETI completed.
They now explicitly model an otherwise empty one-cycle NOP foreground.
The NOP is outside ISR own/wall costs. This is a declared workload,
not the real parser/thermal/scan foreground or a worst-case resume bound.

New host regression advances an independent 8-bit edge-state oracle
over every counter, legal offset and /64 phase, including OCR=255
and absolute-clock wrap seams. It checks the standalone supply and
completion curves against actual phase-zero wait witnesses. The
source-extracted PhysicalEClock replay also schedules service at OCF.
Old phase-localized maxima and E-debt/age measurements must be rerun;
a delayed flag can change nesting order, not merely add a constant
to the final elapsed time. Prior artifacts remain historical evidence.

Candidate CI #1818 built all four AVR images but failed two host wait
fixtures that still executed the new AVR CMP asm on the host. Native
#254 built all four images and CMake but correctly rejected that failed
canonical pair; Supplemental #774 passed. `77925eba` translates both
exact asm fragments to host admission hooks and checks the new hook's
closed-I, self-mask, temporary TOP and completed-CMP boundary. Both
host wait tests pass locally (320000 nominal events, 61670 long-wait
vectors). Later #1821/#1822 also pass both hosted fixtures. No assertion waived.

On `8f3ee29a`, #1820 passed all host cases and built all four images,
then correctly rejected checkout changes caused by the new Python test's
import cache. `39ca0549` disables bytecode writes in that test; the clean
checkout gate is unchanged. The native pair failure inherits the failed
canonical summary; it does not identify a binary mismatch.

The PWM diagnostic now names its time origin explicitly: OCR0B+=64
requires the next write within strictly 4032 cycles after the current
flag becomes visible. Its previous 64+work<=4095 inequality already
paid this delay and is equivalent to work<=4031. The updated report
removes that duplicate origin offset only for PWM, preserves the larger
4096-cycle count envelope and tests the equivalence. First-enable stale
flags remain an explicit separate startup premise.

The [exact four-image candidate qualification](Task0032-evidence-1821-1822.md)
passed #1821/#257/#777 and #1822/#258/#778. The independent Timer0
edge oracle covers 4,161,536 counter/offset/phase cases. Actual linked
T1/E/RX execution additionally establishes the specified finite byte
sequences; general UART loss-freedom, full foreground completion,
physical mechanical tracking and a production rate/group remain open.
FLASH FORBIDDEN.
