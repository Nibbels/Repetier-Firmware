"""Private source overlays. Read-only input from the checked-out planner."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIRMWARE = ROOT/'Repetier'
POLICIES = ('stock', 'fine', 'wide', 'fast')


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
    return body
