"""X44 c48c392c. Include the real periodic callback between two M400 polls."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json
import sys
from .drain import AGAIN, M400, PUMP, compare, poll, prepare, resume
from .images import drain_entry, load

CHECK, TAIL = 0x70ea, 0x9f8c
# Terminal transport branches cannot return to a healthy poll.
EMERGENCY = {0x9e0c, 0x9f02}


def mandatory(img):
    """Intersection of all normal paths. Calls that return cost zero here."""
    rejected = set()

    @lru_cache(None)
    def walk(pc):
        assert 0x9df2 <= pc <= TAIL
        n, op, args, _ = img.code[pc]
        target = pc+n
        if pc == TAIL:
            assert (op, args) == ('jmp', ('0x70ea',))
            return {pc}
        dest = [target]
        if op in ('rjmp', 'breq', 'brne', 'brcs'):
            dest = ([target] if op != 'rjmp' else []) + [target+int(args[-1][1:])]
        elif op == 'cpse':
            dest.append(target+img.code[target][0])
        else:
            assert op in ('push', 'pop', 'movw', 'call', 'and', 'lds', 'subi', 'cpi',
                          'ldi', 'add', 'sbiw', 'mov', 'in', 'cli', 'or', 'out',
                          'sub', 'sbc', 'sbci', 'cpc', 'cp', 'sts')
        rejected.update((pc, p) for p in dest if p in EMERGENCY)
        after = [walk(p) for p in dest if p not in EMERGENCY]
        if not after:
            # This unconditional jump runs only on a terminal branch.
            assert op == 'rjmp' and dest[0] in EMERGENCY
            return None
        normal = [path for path in after if path is not None]
        assert normal
        checks = {pc} if op == 'call' and args == ('0x70ea',) else set()
        return checks | set.intersection(*normal)

    calls = walk(0x9df2)
    assert calls == {0x9e04, 0x9e54, 0x9ecc, 0x9f46, 0x9f56, 0x9f6e, TAIL}
    assert {pc for pc, _ in rejected} == {
        0x9e0a, 0x9e5a, 0x9ec6, 0x9ed2, 0x9ee4, 0x9efa, 0x9f4c, 0x9f5c, 0x9f74}
    return calls


def clean_pump(img, calls):
    """Trace the healthy helper path. No credit for the bodies of its callees."""
    c = prepare(img, 1, -1, 36, 0, False, 2)
    poll(c, 0, M400)
    resume(c, PUMP, AGAIN)
    path = [pc for pc, _, _ in c.trace]
    assert calls <= set(path) and path.count(CHECK) == len(calls)
    one = [pc for pc in path if CHECK <= pc <= 0x712e]
    # No terminal status (0xaa2), no transport failure. Branches after
    # these tests are then fixed for each occurrence of this helper.
    normal = [0x70ea, 0x70ec, 0x70f0, 0x70f4, 0x70f6, 0x7106, 0x710a,
              0x710c, 0x710e, 0x7110, 0x7114, 0x7116, 0x711e, 0x7122,
              0x7124, 0x7126, 0x7128, 0x712a, 0x712c, 0x712e]
    assert one == normal*len(calls)
    cost = sum({'push': 2, 'pop': 2, 'ret': 5, 'call': 5, 'lds': 2}.get(img.code[p][1], 1)
               for p in normal)
    assert cost == 37
    # Deliberately omit the outer call sites and both taken-branch surcharges.
    return cost*len(calls), c.cy


def admission(img):
    assert img.code[AGAIN][1:3] == ('rjmp', ('.-114',))
    assert img.code[0x9fcc][1:3] == ('lds', ('r24', '0x0AA2'))
    assert img.code[0x9fd0][1] == 'cpse'
    assert [img.code[p][1] for p in range(0xe7a0, 0xe7aa, 2)] == [
        'sei', 'nop', 'nop', 'nop', 'cli']
    # Target delta 0/1 is retained, all others replaced by 2 ticks
    # when OFF with no wait word. The counter can wrap.
    stats = Counter()
    for sign, delta, old in product((-1, 1), (0, 1, 2, 255), (0, 1)):
        c = prepare(img, sign, -sign if old else 0, 36, 0, False, delta)
        c.put(0x46, 255)
        c.put(0x47, (255+delta) % 256)
        poll(c, 0, M400)
        assert [pc for pc, _, _ in c.trace].count(drain_entry(c.img)) == 1
        assert (c.mem[0x47]-255) % 256 == min(delta, 2)
        assert c.samples and c.cy > c.samples[0]
        # Functional probe only: insert the mandatory service, then cancel.
        compare(c, 'dir', stats)
        poll(c, 1)
        compare(c, 'step', stats)
    assert stats == {'dir': 16, 'step': 16}
    return max(64*d+phase for d in (0, 1, 2) for phase in range(1, 65))


def bounds(img):
    calls = mandatory(img)
    minimum, witness = clean_pump(img, calls)
    flag = admission(img)
    assert flag == 192 < minimum == 259 <= witness
    response = 3963+262+9
    block = 42*64+response
    fresh = 323+flag+response+1
    old = 323+block+1
    first = old+2*64+response
    assert (block, fresh, old, first) == (6922, 4750, 7246, 11608)
    # First service with no wait either selects DIR or switches COMPA
    # off. In the latter case the next grant has OFF and zero wait.
    def interrupted(limit):
        return dict(untilStepPlusGap=limit+fresh+block,
                    openGrants=1+limit//minimum+1+1+block//minimum)
    return dict(checks=len(calls), minimum=minimum, witness=witness, flag=flag,
                general=interrupted(first), zeroWait=interrupted(old),
                fresh=dict(untilStep=fresh+block, openGrants=1+1+block//minimum))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Use -m parallel.b.drain_gate 3000.zip 1436.zip with assertions')
    a, b = [bounds(load(path, n)) for n, path in zip((3000, 1436), sys.argv[1:])]
    assert a == b
    print(json.dumps(dict(perImage=a, conditional=True, releaseProof=False), sort_keys=True))
