# Task0032 S3.132 — physical E compare on restart

## Reproduced minimum-spacing violation

On the qualified S3.131 RF2000v2 image, a finite main/interrupt replay produced
two E rising edges at CPU cycles 48216 and 48477. Their 261-cycle separation
violates both the 320-cycle calibrated cooldown and the 313 whole cycles
required by the configured 1250 steps/mm at 41 mm/s. The linked settings
owner caps the effective feed at 40 mm/s, or 50000 steps/s. The run used the model that retains
a pending old equality when OCR0A is rewritten. With the other supported
ordering the first gap was 640 cycles. These are linked-image model results.
The ordering on physical ATmega2560 silicon has not been established here.

The [retained #1853 reproducer and trace](https://github.com/Nibbels/Repetier-Firmware/blob/8a68eacca6d544d4c1a1a2ea7889cc5c1bf17f6e/task0032/2026-12-04/e-restart-reproducer-1853/README.md) replays against the immutable predecessor sources and images.

The actual calibration owner changed the interval from 40 to 5 Timer0 ticks
while the queue was empty. The first nominal step and the ECMP carry then
published two real E steps. Timer1 and vector 21 ran in one chronology.
Inputs include the settled positive direction, the old OCR of 237, a Timer0
prescaler phase of 32, a prepared three-segment queue and an ECMP residue
of 31/32 of a step. This replay begins from those stated warm conditions.
It does not derive their whole history from power-up.

## Timer owner

A masked start first clears stale OCF0A and samples TCNT0 once under interrupt
exclusion. For an unsigned distance from the sample to the old target of
zero or one tick it leaves OCR0A and the full remaining cooldown alone.
The natural old match sets a sticky flag within 1–128 CPU cycles. If the flag
is already visible when OCIE0A is enabled, it can still be selected. A wake
with a nonzero remainder schedules the next chunk before a pulse can occur.

At any other distance both the old and newly programmed target are at least
two ticks ahead in the modulo-256 counter. Their earliest equality is
65 CPU cycles after the sample. A second W1C clears any preceding old flag
after the owner writes the new target. On the four linked AVR builds the
longest sample-through-clear path takes 47 cycles. The near path takes nine
cycles through enable. The three continuously armed reschedule paths take
at most seven cycles through clear. The analyzer checks those paths on
the actual image and rejects a changed register transaction.

The previous [continuous fresh-epoch argument](Task0032-refill-arrival.md#explicit-service-dependency)
still requires exclusive timer ownership, a running normal-mode Timer0
at CPU/64 and a valid board-specific interrupt admission bound. After an
old or new flag becomes visible, the next equality with the same target
is 255 timer ticks away. For the retained cold event, include the delay
to enable with the pending-to-selection and whole invocation bounds.
Their sum must be below 16320 CPU cycles. This induction excludes an
unaccounted old event at each ensuing armed reprogramming while those
premises hold. On the four local images the resulting totals are
5517, 6096, 6096 and 5651 cycles for RF1000, RF2000, RF2000v2 and
RF2000-X44 respectively.

## Qualification and outstanding work

The RF2000v2 regression runs in the canonical board driver. It compares the
two event-order hypotheses on the same warm conditions and checks physical
edges, cooldown and debt conservation in `resetStartCases`. In the local rebuilt candidate the
natural flag was due at cycle 47968 and selected at 48060. That service
preserved the pulse count. The four subsequent rises gave gaps of 864,
608 and 641 cycles in both models. The interval requirement is checked from
the calibration and applies to every observed pair.

The actual-source host test covers near and far targets, prescaler phases,
wrap, stale flags, and enable/flag ordering. The conditional service budget
includes a possible initial retained wake and the full calibrated wait.
It counts that extra prefix once per eligible cold burst. No additional
persistent state, busy wait or new interrupt source is introduced.

On RF2000v2 the ASCII G1 replay now crosses a sensor conversion during
the first data byte of a status poll. The AVR transfers that byte into
the input buffer, then overwrites the register. The observer checks every
instruction until that overwrite, and checks that the later result frame
replaces the buffer byte before the firmware reads it. All 256 status-frame
data values give the same execution under these conditions. Status bits and
the separate published result frame still require stable values. The original
sensor and command times are preserved.

Relative to S3.131, the local AVR builds add 12, 12, 16 and 12 bytes of
Flash in board order. Static SRAM and the conditional free space estimates
of 855, 817, 699 and 808 bytes carry through all four builds.
A reset can replace a direction wait with the current calibrated interval.
Transferring a direction timing bound across that lifecycle change requires
a separate proof about its caller. The restart guard here handles the
existing remaining time.

A global E service rate, a safe physical lag bound on arbitrary real prints,
general phase admission and completion of the remaining C–H obligations
remain open. `releaseProof=false`.
