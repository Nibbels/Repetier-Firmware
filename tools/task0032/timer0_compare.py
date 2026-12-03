"""ATmega2560 normal-mode Timer0 compare chronology at CPU /64.

DS40002211A sections 16.5 and 16.8, figure 16-10: TCNT0 equality
precedes OCF0x by one TIMER clock, including OCR0x=255 across wrap.
https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf

No TCNT/clock write or another OCR owner is admitted between sampling
and the event. Timer1 CTC instead already releases at TOP+1/BOTTOM;
its scheduler must not add another tick to that existing chronology.
"""

PRESCALE = 64


def compare_times(sample_cycle, offset_ticks):
    """Absolute (counter equality, visible sticky flag) CPU-cycle stamps.

    The E owner uses offsets 2..255 and clears OCF before equality.
    Keep the two instants distinct: testing W1C against the later flag
    would weaken the existing sample/OCR/W1C transaction guard.
    """
    assert type(sample_cycle) is int and sample_cycle >= 0
    assert type(offset_ticks) is int and 2 <= offset_ticks <= 255
    equality = (sample_cycle // PRESCALE + offset_ticks) * PRESCALE
    return equality, equality + PRESCALE
