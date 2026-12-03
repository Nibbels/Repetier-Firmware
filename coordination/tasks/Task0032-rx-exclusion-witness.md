# Witness search: UART hardware receive exclusion in actual Timer1 paths

The current Timer1 only offers nested admission at its selected gates.
A long actual path (not just the static WCET) can be incompatible with a
contiguous 250000 baud 8N1 RX burst, even with no foreground or PWM
interference. Microchip ATmega640/1280/1281/2560/2561 datasheet
DS40002211A, USART UCSRnA DOR definition: receive FIFO has two characters;
a third can wait in the shift register, and the next detected start
causes overrun if none were read. Reference:
https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf

At nominal 16 MHz, three consecutive complete frames occupy 1920
clocks. An observed single-vector gap strictly greater than 2048 clocks
is a deliberately sufficient candidate witness from initially empty
FIFO: start the first frame just inside the gap, then three complete
frames and a fourth start, with two bit-times of conservative margin
for detection and phase. A gap shorter than this is NOT proof of
safety, particularly with pre-existing FIFO contents. No host arrival
restriction is added. A 20k average does not prevent full-wire bursts.

Instrument existing exact nested E/Timer1 linked replay, without
executing or injecting UART, to record longest continuous no-selection
interval inside each Timer1 invocation. Count even hypothetical RX
admissions as gap breaks unless the known higher-priority E compare
takes the gate. Preserve both SREG-defer models and all existing
assertions. Check executed RX MMIO reads/writes are absent. An
observed candidate is a counterexample under the fixture's clock and
instruction/IRQ assumptions, not a measurement of DOR, hardware or
host behavior; prioritize the no-extra-SREG-delay model when drawing
conclusions. Does not bound actual longest service gap across vectors.
Use this evidence to decide whether to split long atomic motion work
or safely admit RX at a coherent boundary. Do not blindly enable
nested interrupts or change heater/STEP ownership. No production
change; exact hosted execution pending. FLASH FORBIDDEN.
