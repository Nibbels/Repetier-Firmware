"""Private source overlays. Read-only input from the checked-out planner."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIRMWARE = ROOT/'Repetier'
POLICIES = ('stock', 'fine', 'wide', 'fast', 'exact', 'floor', 'endpoints', 'backstop')


def sub(body, old, new):
    assert body.count(old) == 1, old
    return body.replace(old, new)


def planner(policy):
    assert policy in POLICIES
    body = (FIRMWARE/'MotionPlanner.cpp').read_text()
    if policy == 'fine':
        # Keep the full timestamp to detect long supply gaps. Subtract
        # unsigned before narrowing to Timer0 counts of four microseconds.
        assert body.count('HAL::timeInMilliseconds()') == 2
        body = body.replace('HAL::timeInMilliseconds()', 'micros()')
        body = sub(body, 'axis, count, elapsed;', 'axis, count;\n    uint16_t elapsed;')
        body = sub(body, 'uint32_t(now-last)<=8;', 'uint32_t(now-last)<=8000;')
        body = sub(body, 'uint8_t(now-supply.last)', 'uint16_t((now-supply.last)>>2)')
        body = sub(body, 'supply.elapsed>=4 ? uint32_t(supply.steps)*1000/',
                   'supply.elapsed>=1000 ? uint32_t(supply.steps)*250000UL/')
    if policy == 'wide':
        # 16 intervals, same average step budget, gap and minimum rate
        # denominator per interval. Max quotient 512000/8 fits uint16_t.
        body = sub(body, 'supply.steps>256', 'supply.steps>512')
        body = sub(body, '++supply.count==9', '++supply.count==17')
        body = sub(body, 'supply.elapsed>=4', 'supply.elapsed>=8')
    if policy == 'fast':
        # Bit-identical rate, including boundary 65/66 and 256 step windows.
        body = sub(body, 'uint32_t(supply.steps)*1000/supply.elapsed',
                   '''(supply.steps<=65
                ? uint16_t(supply.steps*1000u)/supply.elapsed
                : uint32_t(supply.steps)*1000/supply.elapsed)''')
    if policy == 'exact':
        body = sub(body, '    // Bridge isolated', (HERE/'exact.inc').read_text()+'\n    // Bridge isolated')
        body = sub(body, 'supply.elapsed>=4 ? uint32_t(supply.steps)*1000/supply.elapsed : 0',
                   'supply.sampleRate()')
    if policy == 'floor':
        # Least nondecreasing upper envelope of the existing time law.
        # Limit the change to ordinary host movements at occupancy 0 / 1.
        body = sub(body, 'paceShortMove(float(F_CPU) * lookahead.distance / feedrate, refill',
                  '''(ordinaryHost && queuedEntries<2
            ? RMath::max(float(F_CPU)*lookahead.distance/feedrate,750000.f/(queuedEntries+1))
            : paceShortMove(float(F_CPU) * lookahead.distance / feedrate, refill''')
        body = sub(body, 'MOVE_CACHE_LOW : queuedEntries);','MOVE_CACHE_LOW : queuedEntries));')
    if policy == 'endpoints':
        # Only the denominator changes. The coarse 4/8 ms gates remain.
        # A continuous window is <=64 ms by millis and spans < 2^16
        # Timer0 counts for the modeled single-pending-overflow clock.
        body = sub(body, 'uint16_t rate, steps;', 'uint16_t rate, steps, startTick;')
        body = sub(body, '        supply.axis=motor;',
                   '        supply.axis=motor;\n        supply.startTick=uint16_t(micros()>>2);')
        body = sub(body, 'uint16_t sample=supply.elapsed>=4 ? uint32_t(supply.steps)*1000/supply.elapsed : 0;',
                   '''const uint16_t nowTick=uint16_t(micros()>>2);
            const uint16_t ticks=uint16_t(nowTick-supply.startTick);
            supply.startTick=nowTick;
            const uint32_t value=supply.elapsed>=4 && ticks ? uint32_t(supply.steps)*250000UL/ticks : 0;
            uint16_t sample=value>31250 ? 31250 : uint16_t(value);''')
    if policy == "backstop":
        # Also apply the regular low-depth bound at 6..9 while tracking.
        body = sub(body, "refill && queuedEntries>5 ? MOVE_CACHE_LOW : queuedEntries",
                   "queuedEntries")
    return body
