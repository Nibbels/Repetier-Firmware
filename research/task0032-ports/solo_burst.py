"""Look for paired arrivals for a queue's worth of intervals before a low-rate increase."""
from solo_rise_host import solo


def edit(text):
    replace=solo.study.replace
    text=replace(text,'    uint16_t rate, steps;','''    uint16_t rate;
    uint8_t steps, fast;
    uint16_t lastAge;
    uint8_t windows;''')
    text=replace(text,'        supply.count=0;\n        return;', '''        supply.count=0;
        supply.windows=0;
        return;''')
    text=replace(text,'        supply.axis=motor;', '''        supply.axis=motor;
        supply.windows=0;''')
    text=replace(text,'        const uint16_t elapsed=uint16_t(age);','''        const uint16_t elapsed=uint16_t(age);
        if (queued!=MoveQueue::capacity-1) supply.windows=0;
        if (elapsed-supply.lastAge<=4) ++supply.fast;
        supply.lastAge=elapsed;''')
    text=replace(text,'                supply.steps=steps;','                supply.steps=uint8_t(steps); // steps <= 192')
    text=replace(text,'        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);','''        uint16_t next=supply.nextRate(sample,queued,move.stepProfile.vMax);
        if (intervals==8 && queued==MoveQueue::capacity-1 && supply.rate<64
            && next==supply.rate && sample>next && supply.fast>=4) {
            if (++supply.windows*8>=MoveQueue::capacity) {
                ++next;
                supply.windows=0;
            }
        } else supply.windows=0;
        supply.rate=next;''')
    return replace(text,'    supply.steps=0;', '''    supply.steps=0;
    supply.fast=0;
    supply.lastAge=0;''')
