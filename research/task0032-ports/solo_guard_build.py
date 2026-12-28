"""Measure an optional Timer1 opening only for RX that is already pending.
Temporary X44 build. Never edits the input checkout.
"""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate
BEFORE='    const uint16_t actual = setTimer(first);'
GUARD=r'''    // Motion is committed and Timer1 is still self-masked. Give a byte
    // pending before a long compare commit an opportunity to be read.
    if (UCSR0A & _BV(RXC0))
        asm volatile("sei\n\tnop\n\tcli" ::: "memory");
'''


def generate(src,tree,group,policy):
    assert group==1 and policy in ('one','again','three','first','four')
    original(src,tree,group,'plain')
    path=tree/'Repetier/HAL.cpp'
    text=path.read_text()
    if policy in ('first','four'):
        anchor='    // Fast ordinary intervals already offer frequent CMP opportunities.'
        assert text.count(anchor)==1
        check,op=GUARD[GUARD.index('    if ('):].splitlines()
        def nested(count):
            if count==1:
                return check+'\n'+op+'\n'
            return (check+' {\n'+op+'\n'+
                    ''.join('    '+s for s in nested(count-1).splitlines(True))+'    }\n')
        extra='    HAL::forbidInterrupts();\n'+nested(4 if policy=='four' else 3)
        path.write_text(text.replace(anchor,extra+anchor))
        return
    if policy=='three':
        anchor='    setMotionTimer(delay, remaining != 0);'
        assert text.count(anchor)==1
        check=GUARD[GUARD.index('    if ('):]
        path.write_text(text.replace(anchor,'    HAL::forbidInterrupts();\n'+check*3+anchor))
        return
    assert text.count(BEFORE)==1
    extra=GUARD[GUARD.index('    if ('):] if policy=='again' else ''
    path.write_text(text.replace(BEFORE,GUARD+extra+BEFORE))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir one|again|three|first|four')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
