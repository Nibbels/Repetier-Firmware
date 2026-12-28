"""Generate a temporary X44 image with a lower unscaled queue target near runout."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_group_build as base

original=base.generate


def edit(text,policy='drain'):
    assert policy in ('drain','window','flow','latch')
    if policy=='latch':
        text=edit(text,'flow')
        old='        const uint16_t slower=maximum-(maximum>>8)*32U;'
        assert text.count(old)==1
        return text.replace(old,"""        // Split the 5-bit shift so AVR -Os need not loop.
        const uint8_t quantum=maximum>>8;
        const uint16_t reduction=uint8_t(quantum<<5)|(uint16_t(uint8_t(quantum/8U))<<8);
        const uint16_t slower=maximum-reduction;""")
    if policy=='flow':
        old='        queuedExitEnergy=reserveQueuedExit(move);'
        assert text.count(old)==1
        assert text.count('    clock.epochs=0;')==1
        assert text.count('    if (!clock.epochs) clock.epochs=2;')==1
        text=text.replace('    clock.epochs=0;',"""    // Queued active values 3..43 carry expected next depth + 3.
    // 0 is active without history. 2 still means suspended.
    const uint8_t previous=clock.epochs;
    clock.epochs=0;""").replace('    if (!clock.epochs) clock.epochs=2;', '    clock.epochs=2;')
        return text.replace(old,old+"""
        const uint8_t slots=PrintLine::queue.count();
        const uint16_t slower=maximum-(maximum>>8)*32U;
        if ((move.joinFlags & FLAG_JOIN_GRID) && move.primaryAxis<=Y_AXIS &&
            maximum>=2048 && uint32_t(move.stepsRemaining)<=64 &&
            maximum<=uint16_t(move.stepsRemaining)*256U && entry && slots &&
            (slots>=MoveQueue::capacity-8 || slots+3==previous) &&
            (slots<MOVE_CACHE_LOW ? queuedCadencePeriod==slower :
             (entry==maximum && queuedCadencePeriod==maximum))) {
            const bool repeat=(move.flags & (FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT;
            clock.epochs=slots+3-!repeat;
            if (slots<=MOVE_CACHE_LOW) {
                queuedCadenceScale=0;
                queuedCadencePeriod=slower;
            }
        }""")
    old='        queuedExitEnergy=reserveQueuedExit(move);'
    assert text.count(old)==1
    if policy=='drain':
        return text.replace(old,old+"""
        if ((move.joinFlags & FLAG_JOIN_GRID) && move.primaryAxis<=Y_AXIS &&
            maximum>=2048 && uint32_t(move.stepsRemaining)<=64 &&
            PrintLine::queue.count()<=MOVE_CACHE_LOW) {
            queuedCadenceScale=0;
            queuedCadencePeriod=maximum-maximum/8;
        }""")
    assert policy=='window'
    for marker,new in (('static bool queuedOnRamp;', 'static uint8_t queuedOnRamp;'),
                       ('    queuedOnRamp=false;', """    const uint8_t slots=PrintLine::queue.count();
    const bool falling=slots>=MoveQueue::capacity-8 ||
        (entry && slots && slots==(queuedOnRamp>>1));
    queuedOnRamp=0;"""),
                       ('        queuedOnRamp=true;', '        queuedOnRamp|=1;'),
                       ('    if (queuedOnRamp) {', '    if (queuedOnRamp&1) {')):
        assert text.count(marker)==1
        text=text.replace(marker,new)
    return text.replace(old,old+"""
        if ((move.joinFlags & FLAG_JOIN_GRID) && move.primaryAxis<=Y_AXIS &&
            maximum>=2048 && uint32_t(move.stepsRemaining)<=64 &&
            falling && maximum<=uint16_t(move.stepsRemaining)*256U) {
            const bool repeat=(move.flags & (FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT;
            queuedOnRamp=uint8_t((slots-!repeat)<<1);
            if (slots<=MOVE_CACHE_LOW) {
                queuedCadenceScale=0;
                queuedCadencePeriod=maximum-(maximum>>8)*32U;
            }
        }""")


def generate(src,tree,group,policy):
    assert group==1 and policy in ('drain','window','flow','latch')
    original(src,tree,group,'plain')
    path=tree/'Repetier/StepExecutor.cpp'
    path.write_text(edit(path.read_text(),policy))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit('Supply clean-source-at-1b16d032 arduino-cli new-dir drain|window|flow|latch')
    with patch.object(base,'generate',generate):
        base.build(*(Path(x).resolve() for x in sys.argv[1:4]),1,sys.argv[4])
