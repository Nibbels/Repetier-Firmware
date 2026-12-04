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


def serial_e_deadline(cpu, vector, entry, prior_mask, prior_ocr, prior_due):
    """Reconstruct the absolute next flag from a complete serial vector trace.

    Only a masked start can keep the old target. The preclear, sample and
    enable must occur in that order. All freshly written targets retain
    the sample/write/W1C qualification used by the physical output tests.
    """
    writes = [(t, v) for t, a, v in cpu.timer_writes if a == 0x47]
    clears = [t for t, a, v in cpu.timer_writes if a == 0x35 and v & 2]
    assert all(v == 2 for _, a, v in cpu.timer_writes if a == 0x35 and v & 2)
    if not writes and not clears:
        if cpu.mem[0x6e] & 2:
            assert vector == 17 and prior_mask & 2 and prior_due is not None
            return prior_due
        return None

    (sample, counter), = cpu.timer0_counter_samples
    assert counter == ((entry + sample) // PRESCALE) & 255
    assert cpu.mem[0x6e] & 2
    if vector == 17:
        assert not prior_mask & 2 and prior_due is None
        (enable, mask), = [(t, v) for t, a, v in cpu.timer_writes if a == 0x6e and v & 2]
        assert mask == (prior_mask | 2)
        assert clears[0] < sample < enable
        distance = (prior_ocr - counter) & 255
        if distance <= 1:
            assert not writes and len(clears) == 1 and cpu.mem[0x47] == prior_ocr
            return ((entry + sample) // PRESCALE + distance + 1) * PRESCALE
        assert len(clears) == 2 and clears[-1] < enable
    else:
        assert vector == 21 and prior_mask & 2 and len(clears) == 1

    (written, target), = writes
    assert sample < written < clears[-1] and clears[-1] - sample < 65
    equality, flag = compare_times(entry + sample, (target - counter) & 255)
    assert entry + clears[-1] < equality
    return flag
