"""X44 c48c392c, Advance, E only. Compare commanded periods, pulses and retries."""
from math import isqrt
import json
import sys

from .density import AUTO, UNIT, ceil
from .images import load
from .planned import E, activate, command, perform, seed, start

ENTRY, CLI, BOOK, CUT, ANCHOR = 0x2d1f8, 0x2d216, 0x2d450, 0x2d94a, 0x2d972
OPEN, RET = 0xe7a4, 0x2d2a6
RATIO = 'Printer::extrusionCompensation'
PREFIX = 118  # separate graph check in density_linked.credit()


def pulse(c, sign):
    before = c.state()
    c.edges.clear()
    c.vector(21)
    assert c.edges == [('E0', 1, 117), ('E0', 0, 148)] and c.samples == [186]
    assert c.state()[0] == before[0]-sign and c.state()[3:5] == (0, sign)
    assert (c.mem[0x47]-c.mem[0x46]) % 256 == 37
    assert all(not enabled for pc, _, enabled in c.trace if pc != 0x3fffe)


def reservation(c, line, sign):
    """Inject debt at the last admissible value. Book once with and once without carry."""
    limit = 16384 if sign > 0 else 32767
    c.put(E, sign*(limit-2), 2)
    c.symput(RATIO, AUTO, 4)
    c.symput(RATIO, UNIT-1 if sign > 0 else 0, 4, 4)
    for count in (2, 1):
        left = c.get(line+60, 4)
        c.edges.clear()
        c.vector(17)
        assert not c.edges and c.get(line+60, 4) == left-1
        assert c.state()[0] == sign*(limit-2+count)
        assert {OPEN, BOOK, CUT, ANCHOR} <= {p for p, _, _ in c.trace}
        for remaining in reversed(range(1, count+1)):
            def state():
                return (c.state(), c.mem[line:line+65], c.mem[0x694:0x698],
                        c.symget('StepExecutor::queuedRate', 2), c.symget(RATIO, 4, 4))
            before = state()
            c.edges.clear()
            c.vector(17)
            t = {p: at for p, at, _ in c.trace}
            assert not c.edges and not ({BOOK, CUT, ANCHOR} & t.keys())
            assert c.get(0x88, 2) == 512 and before == state()
            assert t[ENTRY] > t[OPEN] >= PREFIX and t[CLI]-t[ENTRY] == 27
            assert t[RET]+5-t[CLI] == (112 if sign > 0 else 114)
            pulse(c, sign)
            assert c.state()[0] == sign*(limit-3+remaining)
    c.vector(17)
    assert c.get(line+60, 4) == left-2 and c.state()[0] == sign*(limit-1)


def opposite(img, mm):
    """Prepared cold start. Insert only one service per opening interval."""
    s = 1 if mm > 0 else -1
    c = start(img, (10, 10, .5), 0, 0, 1, -s)
    command(c, 50, None, 0, mm, 1500)
    c.put(E+9, 40, 4)
    c.put(0x46, 255)
    c.put(0x47, 0)
    assert activate(c, False) == 17458
    for j in range(1, 5):
        assert perform(c) > 42*64+4
        assert c.state()[0] == s*j and c.state()[-1] == (5 if j == 1 else 7)
        if j in (2, 3):
            assert c.state()[3] == (40 if j == 2 else 0)
            c.vector(21)
            assert not c.edges and c.state()[3:5] == (0, -s if j == 2 else s)
    pulse(c, s)
    assert c.state()[0] == 3*s


def profile(img, mm):
    sign, n = (1 if mm > 0 else -1), abs(mm)*280
    c = start(img, (10, 10, .5), 0, 0, 1, sign)
    line = command(c, 50, None, 0, mm, 1500)
    vmax = 6947 if abs(mm) == 10 else 6944
    assert bool(c.get(line+3) & 8) == (sign > 0) and c.get(E+5, 4) == 36
    assert [c.get(line+a, 4) for a in (4, 8, 12, 16, 48, 60)] == [0, 0, 0, n, 1680000, n]
    assert [c.get(line+a, 2) for a in (52, 54, 56, 58)] == [vmax, 0, 0, 0]
    v = [min(vmax, isqrt(3360000*min(j, n-j))) for j in range(n+1)]
    periods = [ceil(32000000, a+b) for a, b in zip(v, v[1:])]
    assert min(periods) >= 2304 and min(periods[:5]) > 42*64+4
    assert activate(c, False) == periods[0]
    for delay in periods[1:17]:
        assert perform(c) == delay and not c.edges and c.state()[0:2] == (sign, 0)
        t = {p: at for p, at, _ in c.trace}
        assert t[BOOK]-t[ENTRY] == (206 if sign > 0 else 208)
        assert t[ANCHOR]-t[CUT] == 32 and t[BOOK] < t[CUT]
        pulse(c, sign)
    if n == 28000:
        reservation(c, line, sign)
    nominal = sum(periods)
    return dict(n=n, nominal=nominal, pulseFloor=(n-1)*2560-63,
                completionFloor=nominal+(n-1)*(32+PREFIX+206-4),
                dueMinusPulses=n-1-(nominal+63)//2560,
                maxDebt=4+ceil(n*AUTO, UNIT))


def check(img, source):
    img = seed(img, source)
    assert img.code[ANCHOR][1:3] == ('lds', ('r16', '0x0084'))
    for now in range(256):
        assert ((now+37) % 256-now) % 256 == 37
    # After an OCR = sample + 37, the flag comes on tick 38; another
    # 186 clocks from selection to sample advance Timer0 at least twice.
    assert 37+1+186//64 == 40
    assert 32+2304+PREFIX-4 > 38*64+4
    # After k failed checks, no later than the next admission opening.
    def credit(k):
        return k*(112+5+PREFIX)+(k-1)*27
    assert credit(10) > 38*64+4 and credit(11) > 42*64+4
    a = [profile(img, mm) for mm in (10, 100)]
    assert a == [profile(img, mm) for mm in (-10, -100)]
    for mm in (10, -10):
        opposite(img, mm)
    return a


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Use -m parallel.b.capacity SOURCE 3000.zip 1436.zip with assertions')
    a, b = [check(load(path, n), sys.argv[1]) for n, path in zip((3000, 1436), sys.argv[2:])]
    assert a == b
    print(json.dumps(dict(perImage=a, conditional=True, releaseProof=False), sort_keys=True))
