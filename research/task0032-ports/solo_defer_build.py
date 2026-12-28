"""Isolated TX scheduling experiments. Never edits the input checkout."""
from pathlib import Path
import sys
import solo_guard_build as tail
from unittest.mock import patch


def generate(src, tree, group, policy):
    assert group == 1 and policy in ('defer','front')
    tail.original(src, tree, group, 'plain')
    path = tree / 'Repetier/HAL.cpp'
    text = path.read_text()
    begin = '    // Timer1 is self-masked and the temporary TOP is committed.'
    end = '    sbi(TIMSK1, OCIE1A);\n} // ISR(TIMER1_COMPA_vect)'
    assert text.count(begin) == text.count(end) == 1
    if policy == 'front':
        anchor = 'ISR(TIMER1_COMPA_vect) {'
        begin = '    uint32_t delay = 3000U;'
        assert text.count(anchor) == text.count(begin) == 1
        text = text.replace(anchor, r'''inline __attribute__((always_inline)) uint8_t deferTransmit() {
    // Defer further empty-register interrupts after the initial service.
    const uint8_t control = UCSR0B;
    UCSR0B = control & ~_BV(UDRIE0);
    if (UCSR0A & _BV(RXC0)) {
        asm volatile("sei\n\tnop\n\tcli" ::: "memory");
        if (UCSR0A & _BV(RXC0))
            asm volatile("sei\n\tnop\n\tcli" ::: "memory");
    }
    return control;
}

'''+anchor)
        text = text.replace(begin, '    const uint8_t uartControl = deferTransmit();\n'+begin)
    else:
        text = text.replace(begin, '''    // Defer the empty-register interrupt only. RX is independent.
    const uint8_t uartControl = UCSR0B;
    UCSR0B = uartControl & ~_BV(UDRIE0);
'''+begin)
    text = text.replace(end, '    UCSR0B = uartControl;\n'+end)
    path.write_text(text)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir defer|front')
    with patch.object(tail.base, 'generate', generate):
        tail.base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
