"""X44 c48c392c. Active COMPA vs a Z-target change during an M400 pump."""
from collections import Counter
from heapq import heappop, heappush
from itertools import product
import json
from struct import pack
import sys

from .balance import prepared, BOTTOM
from .drain import AGAIN, M400, PUMP, compare, poll, resume
from .drain_gate import CHECK, EMERGENCY, TAIL, admission, clean_pump, mandatory
from .images import hand, load


def shortest(img, start, end, prices, via=()):
    """Least cost among returning paths visiting the specified sites in order."""
    heap = [(0, start, 0)]
    seen = set()
    while heap:
        cost, pc, k = heappop(heap)
        if pc in EMERGENCY or (pc, k) in seen:
            continue
        seen.add((pc, k))
        assert start <= pc < end
        if k < len(via) and pc == via[k]:
            k += 1
        n, op, args, _ = img.code[pc]
        nxt = pc+n
        if op == 'ret' or pc == TAIL:
            if k == len(via):
                return cost+(5 if op == 'ret' else 3+prices[CHECK])
            continue
        if op in ('cpse', 'sbrc', 'sbrs', 'sbis', 'sbic'):
            m = img.code[nxt][0]
            paths = [(nxt, 1), (nxt+m, 1+m//2)]
        elif op.startswith('br'):
            paths = [(nxt, 1), (nxt+int(args[-1][1:]), 2)]
        elif op == 'rjmp':
            paths = [(nxt+int(args[0][1:]), 2)]
        elif op == 'call':
            paths = [(nxt, 5+prices.get(int(args[0], 0), 0))]
        else:
            assert op not in ('jmp', 'rcall', 'ijmp', 'eijmp', 'icall', 'eicall')
            slow = ('pop', 'push', 'ld', 'st', 'lds', 'sts', 'ldd', 'std', 'sbiw', 'adiw', 'mul')
            paths = [(nxt, 2 if op in slow else 1)]
        for node, extra in paths:
            heappush(heap, (cost+extra, node, k))
    raise AssertionError('No matching path')


def transport(img):
    """Fixed healthy path. Bound the TX callee separately for all three exits."""
    own, _ = clean_pump(img, mandatory(img))
    assert own == 7*37 and admission(img) == 192
    # In a healthy call blockingTxFailed_ is zero, no loss flag or failed
    # recovery is present, and no terminal status is set.
    c = hand.Cpu(img)
    c.execute(0xf152)
    assert c.r[24] == 0 and c.cy == 23
    assert [pc for pc, _, _ in c.trace[:-1]] == [
        0xf152, 0xf156, 0xf15a, 0xf15e, 0xf160, 0xf162, 0xf166,
        0xf168, 0xf16a, 0xf16e, 0xf170, 0xf172, 0xf180]
    tx = []
    for ack, used in ((0, 0), (0, 1), (1, 0)):
        c = hand.Cpu(img)
        c.put(0x4f0, ack)
        c.put(0x66a, used)
        # Through the return or the straight-line active TX prefix only.
        c.execute(0xf258, stop=(0xd3de,))
        assert c.pc == (0xd3de if ack or used else hand.RETURN)
        tx.append(c.cy)
    return own//7+23+min(tx)


def spans(img):
    """Position is first compared at 0x1e17c, after the coordinate conversion."""
    assert img.addr('Printer::axisStepsPerMM_') == 0x489
    first = []
    for axis, mm in product((0, 1), range(301)):
        c = hand.Cpu(img)
        c.mem[0x489:0x491] = pack('<ff', 152.38, 152.38)
        c.put(0xaa5 if axis else 0xabb, mm, 2)
        c.setpair(24, 0x1d00)
        c.r[22] = axis
        c.execute(0x1e102, stop=(0x1e178,))
        assert c.pc == 0x1e178
        first.append(c.cy)
    return min(first)+shortest(img, 0x1e178, 0x1e258, {})


def witness(img):
    # Start with a stale, settled Z target and pending compensation tick.
    # A prior compare may still require a wait. Insert both services as late
    # as the two foreground cuts permit. This is not a peripheral simulation.
    c = prepared(img, 1, 320)
    c.put(hand.E, -1, 2)
    c.put(hand.E+5, 40, 4)
    c.put(hand.E+9, 40, 4)
    c.put(0x6e, 7)
    c.put(0x47, c.mem[0x46]+1)
    c.put(0x4fc, 1)
    for i, pos in enumerate((BOTTOM, 4571, BOTTOM, 4571)):
        c.symput('Printer::xyMotion', pos, 4, offset=4*i)
    for a, v in ((0x673, 4), (0x26, 64), (0x100, 2)):
        c.put(a, v)
    poll(c, 0, M400)
    resume(c, PUMP, 0x9e08)
    stats = Counter()
    compare(c, 'wait', stats)
    resume(c, 0x9e08, AGAIN)
    assert {0x9ec8, 0x7692, 0x7900} <= {p for p, _, _ in c.trace}
    assert c.get(0x46a, 4, True) == -128 and not c.get(0x46e, 4)
    compare(c, 'dir', stats)
    poll(c, -128)
    compare(c, 'step', stats)
    assert not c.state()[0] and stats == {'wait': 1, 'dir': 1, 'step': 1}


def bounds(img):
    assert img.code[0x9ec8][1:3] == ('call', ('0x7442',))
    assert img.code[0x7692][1:3] == ('call', ('0x1ecac',))
    assert img.code[0x7900][1:3] == ('sts', ('0x046A', 'r12'))
    prices = {CHECK: transport(img), 0x1e102: spans(img)}
    prices[0x72ba] = shortest(img, 0x72ba, 0x7434, {})
    prices[0x1ecac] = shortest(img, 0x1ecac, 0x1ede6, prices)
    assert img.code[0x75c0][1:3] == ('call', ('0x1ecac',))
    prices[0x7442] = min(shortest(img, 0x7442, 0x7a36, prices, (p, 0x7900))
                         for p in (0x7692, 0x75c0))
    prices[0x9034] = shortest(img, 0x9034, 0x9df2, {})
    # A retained target with a positive wait is due in two ticks.
    # After the first healthy status call there is room to consume
    # that wait before the 0x9e0a branch reaches the regular path.
    assert [img.code[p][1] for p in range(0x9df2, 0x9e04, 2)] == ['push']*8+['movw']
    assert img.code[0x9e04][1:3] == ('call', ('0x70ea',))
    assert img.code[0x9e08][1] == 'and' and img.code[0x9e0a][1:3] == ('breq', ('.+20',))
    assert 8*2+1+5+prices[CHECK] > 2*64+9
    prices[0x9e20] = shortest(img, 0x9e20, 0x9f90, prices, (0x9ec8,))
    assert prices[0x9e20] > 42*64, prices
    witness(img)
    return {hex(k): v for k, v in prices.items()}


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Use -m parallel.b.drain_mesh 3000.zip 1436.zip with assertions')
    a, b = [bounds(load(path, n)) for n, path in zip((3000, 1436), sys.argv[1:])]
    assert a == b
    print(json.dumps(dict(perImage=a, conditional=True, releaseProof=False), sort_keys=True))
