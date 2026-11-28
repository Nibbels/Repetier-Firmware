"""Explicit, fail-closed merge resolution of the two reviewed slot hunks."""
import re


def resolve_slots(text):
    rx=re.compile(r'^<<<<<<<[^\n]*\n(.*?)^=======\n(.*?)^>>>>>>>[^\n]*\n', re.M|re.S)
    matches=list(rx.finditer(text))
    assert len(matches)==2, 'unexpected conflict count'
    first, second=matches
    p0, candidate=first.groups()
    assert p0.strip()=='''for (fast8_t loop = 0; loop < max_loops; loop++) {
        HAL::forbidInterrupts();'''
    assert 'fast8_t completed = 0;' in candidate and 'for (; completed < max_loops;) {' in candidate
    assert 'return retry; // preserve the armed profile and all slot state' in candidate
    assert 'break; // account only the completed prefix, never the rejected slot' in candidate
    a=candidate.replace('    for (; completed < max_loops;) {\n', '    for (; completed < max_loops;) {\n        HAL::forbidInterrupts();\n')
    p0, candidate=second.groups()
    assert p0.count('HAL::allowInterrupts();')==1 and p0.count('asm volatile("nop" ::: "memory");')==1
    assert 'All base STEP outputs and their position accounting are settled.' in p0
    assert candidate.startswith('        ++completed;\n    }')
    assert 'if (energyDirect) directAnchor=primaryAnchor?primaryAnchor:TCNT1;' in candidate
    # Count exactly the settled transaction before admitting IRQs; retain
    # P0's real between-slot opportunity, then close only for the shared
    # temporary-high-byte latch read before opening for profile math.
    b='        ++completed;\n'+p0+candidate[candidate.index('\n    // TCNT1 uses'):]
    b=b.replace('    if (energyDirect) directAnchor=primaryAnchor?primaryAnchor:TCNT1;',
        '    if (energyDirect) {\n        HAL::forbidInterrupts();\n        directAnchor=primaryAnchor?primaryAnchor:TCNT1;\n    }')
    result=text[:first.start()]+a+text[first.end():second.start()]+b+text[second.end():]
    assert not rx.search(result)
    return result
