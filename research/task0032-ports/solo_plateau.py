"""Wait for a full queue worth of measurement windows at the consumer's ceiling."""
from solo_rise_host import solo


def edit(text):
    replace=solo.study.replace
    text=replace(text,'uint8_t axis, count;', 'uint8_t axis, count, limited;')
    text=replace(text,'        supply.count=0;\n        return;', '''        supply.count=0;
        supply.limited=0;
        return;''')
    text=replace(text,'        supply.axis=motor;', '''        supply.axis=motor;
        supply.limited=0;''')
    return replace(text,'        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);','''        uint16_t next=supply.nextRate(sample,queued,move.stepProfile.vMax);
        // Repeated matches are a heuristic. A slow sender can coincide.
        // Match a full window up to the quantization of its two timestamps.
        bool atLimit=false;
        if (intervals==8 && queued==MoveQueue::capacity-1 && supply.rate<64
            && next==supply.rate && sample>next) {
            const uint16_t cap=next+next/8;
            const uint32_t reported=uint32_t(steps)*1000;
            const uint32_t expected=uint32_t(cap)*elapsed;
            atLimit=move.stepProfile.vMax==cap && expected<=reported+cap && reported<=expected+cap;
        }
        if (!atLimit) supply.limited=0;
        else if (++supply.limited*8>=MoveQueue::capacity) {
            ++next;
            supply.limited=0;
        }
        supply.rate=next;''')
